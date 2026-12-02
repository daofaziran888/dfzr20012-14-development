"""外聘意见矛盾引文复核服务：路由层与复现脚本共用的唯一业务入口。

编排顺序（对应题设复现流程）：

1. ``get_view`` 从两版意见生成矛盾引文视图（双依据保留、版本+段落指针）；
2. ``generate`` 从同一份取舍记录消费已确认论点，产出赔偿改写与解除阻断清单；
3. ``adopt`` 只把可采纳方案写入既有 ``replacement`` 模块，复用
   “采纳建议 → 审批节点 → 审批通过 → 签章”的既有链路，并生成送审包与引文核验；
4. ``sign_report`` 签收未签收更正、追加 T1 快照；
5. 签收后再次 ``generate`` 并比对依据指纹，回答“这笔赔偿办理的依据有无生效变化”。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.opinion_review import ledger
from app.services.opinion_review.contradiction import build_contradiction_view, sha256_text
from app.services.opinion_review.corpus import (
    CONTRACT_CLAUSES,
    INTERNAL_ARTIFACTS,
    PARAGRAPH_INDEX,
    REPORTS,
    REVIEW,
    TARGET_DRAFT,
)
from app.services.opinion_review.proposals import build_proposal_set
from app.services.opinion_review.verification import verify_submission


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class OpinionReviewService:
    # ------------------------------------------------------------------
    # 读模型
    # ------------------------------------------------------------------
    def scenario_overview(self) -> dict[str, Any]:
        record = ledger.get_record()
        receipts = ledger.get_receipt_rows()
        return {
            "review": REVIEW,
            "contract_clauses": dict(CONTRACT_CLAUSES),
            "reports": [
                {
                    key: report[key]
                    for key in (
                        "report_id",
                        "doc_number",
                        "firm",
                        "report_title",
                        "version",
                        "version_kind",
                        "issued_at",
                        "sequence",
                        "status",
                        "correction_of",
                        "superseded_by",
                        "correction_note",
                    )
                    if key in report
                }
                | {
                    "receipt": next(
                        (r for r in receipts if r.get("report_id") == report["report_id"]),
                        report["receipt"],
                    ),
                    "paragraphs": [
                        {
                            "paragraph_id": p["paragraph_id"],
                            "paragraph_no": p.get("paragraph_no", ""),
                            "section": p.get("section", ""),
                            "topic_id": p["topic_id"],
                            "stance_code": p["stance_code"],
                            "stance_label": p["stance_label"],
                            "title": p.get("title", ""),
                        }
                        for p in report["paragraphs"]
                    ],
                }
                for report in REPORTS
            ],
            "internal_artifacts": INTERNAL_ARTIFACTS,
            "target_draft": TARGET_DRAFT,
            "receipts": receipts,
            "record": record,
            "submissions": ledger.get_submissions(),
            "phase": record.get("phase", ledger.T0_ROUND),
        }

    def get_view(
        self,
        *,
        review_id: str | None = None,
        generated_at: str | None = None,
        report_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        record = ledger.get_record()
        return build_contradiction_view(
            receipt_rows=ledger.get_receipt_rows(),
            record=record,
            review_id=review_id,
            report_ids=report_ids,
            generated_at=generated_at or _now_iso(),
        )

    def get_record(self, record_id: str | None = None) -> dict[str, Any]:
        return ledger.get_record(record_id)

    def get_snapshot(self, round_: str, record_id: str | None = None) -> dict[str, Any]:
        return ledger.get_snapshot(record_id, round_)

    def list_submissions(self) -> list[dict[str, Any]]:
        return ledger.get_submissions()

    def get_submission(self, submission_id: int | str) -> dict[str, Any]:
        return ledger.get_submission(submission_id)

    # ------------------------------------------------------------------
    # 方案生成（不落库）
    # ------------------------------------------------------------------
    def generate(self, record_id: str | None = None, *, generated_at: str | None = None) -> dict[str, Any]:
        record = ledger.get_record(record_id)
        return build_proposal_set(
            record,
            ledger.get_receipt_rows(),
            generated_at=generated_at or _now_iso(),
        )

    # ------------------------------------------------------------------
    # 采纳：只把 confirmed 方案写入既有修正建议模块并形成送审包
    # ------------------------------------------------------------------
    def adopt(
        self,
        record_id: str | None = None,
        *,
        actor: str = REVIEW["operator"],
        adopted_at: str | None = None,
    ) -> dict[str, Any]:
        from app.services.approval import ApprovalService
        from app.services.replacement import ReplacementService
        from app.store import store

        record = ledger.get_record(record_id)
        adopted_at = adopted_at or _now_iso()
        proposal_set = build_proposal_set(
            record, ledger.get_receipt_rows(), generated_at=adopted_at
        )

        adopted_results: list[dict[str, Any]] = []
        for proposal in proposal_set["proposals"]:
            replacement_row = self._create_replacement_row(proposal, actor, adopted_at)
            replacement_svc = ReplacementService()
            updated, message = replacement_svc.run_action(replacement_row["id"], "采纳建议")
            if updated is None:
                raise RuntimeError(f"修正建议采纳失败：{message}")

            approval_row = self._latest_approval_for_replacement(replacement_row["id"])
            submission = self._build_submission(
                record=record,
                proposal=proposal,
                replacement_row=updated,
                approval_row=approval_row,
                actor=actor,
                adopted_at=adopted_at,
                phase=record.get("phase", ledger.T0_ROUND),
            )
            verification = verify_submission(
                submission,
                record=record,
                receipt_rows=ledger.get_receipt_rows(),
                verified_at=adopted_at,
            )
            submission["verification"] = verification
            submission["status"] = "核验通过待送审批" if verification["ok"] else "核验未通过"
            submission_id = self._append_submission(submission)
            submission["id"] = submission_id
            submission["登记编号"] = f"SUB-{REVIEW['review_id']}-{submission_id:02d}"

            with store.edit(ledger.SUBMISSION_MODULE):
                rows = store.rows(ledger.SUBMISSION_MODULE)
                target = next(r for r in rows if r["id"] == submission_id)
                target.update(submission)

            ledger.append_event(
                record,
                {
                    "at": adopted_at,
                    "type": "proposal_adopted",
                    "actor": actor,
                    "argument_id": proposal["argument_id"],
                    "detail": (
                        f"从取舍记录 {record['登记编号']} 生成并采纳 {proposal['proposal_id']}；"
                        f"写入修正建议 {replacement_row['登记编号']}（id={replacement_row['id']}），"
                        f"自动创建审批节点 {approval_row.get('登记编号') if approval_row else '—'}；"
                        f"送审包 {submission['登记编号']} 引文核验 "
                        f"{'通过' if verification['ok'] else '未通过'}。"
                    ),
                },
            )
            adopted_results.append(
                {
                    "proposal_id": proposal["proposal_id"],
                    "argument_id": proposal["argument_id"],
                    "replacement_id": replacement_row["id"],
                    "replacement_code": replacement_row["登记编号"],
                    "replacement_status": updated.get("status"),
                    "approval_id": approval_row.get("id") if approval_row else None,
                    "approval_code": approval_row.get("登记编号") if approval_row else None,
                    "submission_id": submission_id,
                    "submission_code": submission["登记编号"],
                    "verification_ok": verification["ok"],
                    "verification": verification,
                    "basis_fingerprint": proposal["basis_fingerprint"],
                }
            )

        return {
            "ok": True,
            "message": (
                f"已从取舍记录采纳 {len(adopted_results)} 个获确认论点的修正方案；"
                f"{len(proposal_set['blocked'])} 个论点因未确认/矛盾未决被阻断。"
            ),
            "record_id": record["登记编号"],
            "proposal_set": proposal_set,
            "adopted": adopted_results,
            "rejected": [
                {
                    "argument_id": b["argument_id"],
                    "title": b["title"],
                    "block_codes": b["block_codes"],
                    "block_messages": b["block_messages"],
                    "retained_bases": b.get("retained_bases", []),
                }
                for b in proposal_set["blocked"]
            ],
        }

    def adopt_argument(
        self,
        argument_id: str,
        record_id: str | None = None,
        *,
        actor: str = REVIEW["operator"],
    ) -> dict[str, Any]:
        """对单个论点的显式采纳尝试：未确认/矛盾未决一律拒绝且不落任何方案。"""
        record = ledger.get_record(record_id)
        proposal_set = build_proposal_set(
            record, ledger.get_receipt_rows(), generated_at=_now_iso()
        )
        blocked = next((b for b in proposal_set["blocked"] if b["argument_id"] == argument_id), None)
        if blocked is not None:
            return {
                "ok": False,
                "code": blocked["block_codes"][0],
                "message": f"论点 {argument_id} 不可采纳：" + "；".join(blocked["block_messages"]),
                "blocked": blocked,
                "actor": actor,
            }
        proposal = next(p for p in proposal_set["proposals"] if p["argument_id"] == argument_id)
        result = self.adopt(record["登记编号"], actor=actor)
        return {
            "ok": True,
            "message": f"论点 {argument_id} 已随整组采纳流程写入可采纳方案",
            "proposal": proposal,
            "adoption": result,
        }

    # ------------------------------------------------------------------
    # 更正签收（阶段二）
    # ------------------------------------------------------------------
    def sign_report(
        self,
        report_id: str = ledger.CORRECTION_REPORT_ID,
        *,
        signed_by: str = REVIEW["operator"],
        signed_at: str | None = None,
    ) -> dict[str, Any]:
        signed_at = signed_at or _now_iso()
        sign_result = ledger.sign_correction(
            signed_by=signed_by, signed_at=signed_at, report_id=report_id
        )
        view = self.get_view(generated_at=signed_at)
        return {
            "ok": True,
            "sign_result": sign_result,
            "view_summary": view["summary"],
            "unsigned_correction_present": view["unsigned_correction_present"],
            "record": ledger.get_record(),
        }

    # ------------------------------------------------------------------
    # 送审批引文复核
    # ------------------------------------------------------------------
    def verify_submission(self, submission_id: int | str, *, verified_at: str | None = None) -> dict[str, Any]:
        from app.store import store

        submission = ledger.get_submission(submission_id)
        record = ledger.get_record(submission.get("record_id"))
        verification = verify_submission(
            submission,
            record=record,
            receipt_rows=ledger.get_receipt_rows(),
            verified_at=verified_at or _now_iso(),
        )
        with store.edit(ledger.SUBMISSION_MODULE):
            rows = store.rows(ledger.SUBMISSION_MODULE)
            target = next(r for r in rows if str(r.get("id")) == str(submission_id))
            target["verification"] = verification
            target["status"] = "核验通过待送审批" if verification["ok"] else "核验未通过"
        return verification

    # ------------------------------------------------------------------
    # 依据生效变化比对（签收前后，同一个取舍记录）
    # ------------------------------------------------------------------
    def compare_basis_effect(
        self,
        *,
        t0_fingerprint: str | None = None,
        t0_submission_id: int | str | None = None,
        signed_at: str | None = None,
    ) -> dict[str, Any]:
        """比对签收更正前后赔偿办理依据是否发生生效变化。"""
        record = ledger.get_record()
        t1_set = self.generate(record["登记编号"], generated_at=signed_at or _now_iso())
        t1_comp = next(
            (p for p in t1_set["proposals"] if p["argument_id"] == "ARG-COMP"), None
        )

        t0_submission = None
        if t0_submission_id is not None:
            t0_submission = ledger.get_submission(t0_submission_id)
        elif ledger.get_submissions():
            t0_submission = ledger.get_submissions()[0]

        t0_fp = t0_fingerprint or (
            t0_submission["basis_fingerprint"] if t0_submission else None
        )
        t1_fp = t1_comp["basis_fingerprint"] if t1_comp else None

        t0_snapshot = next(
            (s for s in record["snapshots"] if s["round"] == ledger.T0_ROUND), None
        )
        t1_snapshot = next(
            (s for s in record["snapshots"] if s["round"] == ledger.T1_ROUND), None
        )
        correction_receipt_before = (
            (t0_snapshot or {}).get("receipt_states", {}).get(ledger.CORRECTION_REPORT_ID)
        )
        correction_receipt_after = (
            (t1_snapshot or {}).get("receipt_states", {}).get(ledger.CORRECTION_REPORT_ID)
        )

        # 更正文稿段落内容哈希在签收前后不变（签收只是收文状态变更）。
        correction_para = PARAGRAPH_INDEX[f"{ledger.CORRECTION_REPORT_ID}#ZY-C1-P3-2"]
        correction_content_hash = sha256_text(correction_para[1]["conclusion"])

        term_item = next(i for i in record["items"] if i["argument_id"] == "ARG-TERM")
        view_after = self.get_view(generated_at=signed_at or _now_iso())
        term_topic = next(
            t for t in view_after["topics"] if t["topic_id"] == "TERM-82"
        )

        changed = t0_fp is not None and t1_fp is not None and t0_fp != t1_fp
        return {
            "checked_at": signed_at or _now_iso(),
            "same_selection_record_id": record["登记编号"],
            "compensation_basis_fingerprint_t0": t0_fp,
            "compensation_basis_fingerprint_t1": t1_fp,
            "compensation_basis_changed": bool(changed),
            "effective_effect": (
                "赔偿办理依据发生生效变化"
                if changed
                else "赔偿改写所依据的选定结论、版本与段落均未变化；"
                "更正确认仅改变该更正文稿的签收状态，对本次赔偿办理无生效影响"
            ),
            "correction_receipt": {
                "report_id": ledger.CORRECTION_REPORT_ID,
                "before": correction_receipt_before,
                "after": correction_receipt_after,
                "paragraph_content_sha256": correction_content_hash,
                "content_changed_by_signing": False,
            },
            "termination_after_sign": {
                "selection_status": term_item["status"],
                "view_relation": term_topic["relation"],
                "resolution": term_topic["resolution"],
                "both_bases_retained": len(term_topic["sides"]) == 2,
                "note": "签收更正不等于取舍解除方案，相反主张仍双依据保留、仍待取舍",
            },
            "t0_snapshot_still_queryable": t0_snapshot is not None,
            "t0_snapshot_correction_state": correction_receipt_before,
        }

    # ------------------------------------------------------------------
    # 内部持久化辅助
    # ------------------------------------------------------------------
    def _create_replacement_row(self, proposal: dict[str, Any], actor: str, at: str) -> dict[str, Any]:
        from app.store import store

        with store.edit("replacement"):
            rows = store.rows("replacement")
            new_id = max((int(r.get("id", 0)) for r in rows), default=0) + 1
            section = proposal.get("target_section") or {}
            row = {
                "id": new_id,
                "status": "草稿",
                "pending": True,
                "abnormal": False,
                "原文摘录": (
                    f"{proposal['target_draft_title']} / {section.get('title', '')}\n"
                    f"原文：{proposal.get('original_text', '')}"
                ),
                "风险说明": proposal["risk_note"],
                "修正方案": proposal["rewrite_text"],
                "增补条款": "赔偿请求按实际损失386,000元主张，并保留第11.3条违约金调整路径",
                "登记编号": f"REPL-OP-{proposal['argument_id'].split('-')[1]}-{new_id:02d}",
                "负责人": actor,
                "生效版本": f"{REVIEW['review_id']}-opinion-v1",
                "备注说明": proposal["footnote"] + f"\n生成时间：{at}",
                "_opinion_record_id": proposal["selection_record_id"],
                "_opinion_argument_id": proposal["argument_id"],
                "_opinion_proposal_id": proposal["proposal_id"],
                "_opinion_primary_citation": proposal["primary_citation"],
                "_opinion_retained_conclusion": proposal["retained_conclusion"],
                "_opinion_conclusion_sha256": proposal["conclusion_sha256"],
                "_opinion_citation_manifest": proposal["citation_manifest"],
                "_opinion_basis_fingerprint": proposal["basis_fingerprint"],
            }
            rows.append(row)
            return row

    def _latest_approval_for_replacement(self, replacement_id: int) -> dict[str, Any] | None:
        from app.store import store

        rows = [
            r for r in store.rows("approval") if r.get("_replacement_id") == replacement_id
        ]
        return max(rows, key=lambda r: int(r.get("id", 0)), default=None)

    def _build_submission(
        self,
        *,
        record: dict[str, Any],
        proposal: dict[str, Any],
        replacement_row: dict[str, Any],
        approval_row: dict[str, Any] | None,
        actor: str,
        adopted_at: str,
        phase: str,
    ) -> dict[str, Any]:
        return {
            "id": None,
            "登记编号": None,
            "review_id": REVIEW["review_id"],
            "record_id": record["登记编号"],
            "phase": phase,
            "adopted_at": adopted_at,
            "adopted_by": actor,
            "status": "待核验",
            "replacement_id": replacement_row["id"],
            "replacement_code": replacement_row.get("登记编号"),
            "approval_id": approval_row.get("id") if approval_row else None,
            "approval_code": approval_row.get("登记编号") if approval_row else None,
            "proposals": [proposal],
            "citation_manifest": proposal["citation_manifest"],
            "basis_fingerprint": proposal["basis_fingerprint"],
            "verification": None,
        }

    def _append_submission(self, submission: dict[str, Any]) -> int:
        from app.store import store

        with store.edit(ledger.SUBMISSION_MODULE):
            rows = store.rows(ledger.SUBMISSION_MODULE)
            new_id = max((int(r.get("id", 0)) for r in rows), default=0) + 1
            submission["id"] = new_id
            rows.append(submission)
            return new_id


opinion_review_service = OpinionReviewService()
