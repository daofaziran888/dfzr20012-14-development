"""题设场景的两阶段复现编排（也是可执行验收规范）。

阶段 A（T0，2026-12-02 上午）：两份意见一并送复核，正源更正版尚未签收。
  从同一份取舍记录 SEL-RV-2026-1128-01 生成并尝试采纳建议：
  * 解除论点：相反主张 + 未签收更正 → 阻断，两处依据保留；
  * 赔偿论点：已核定 → 产出可送审赔偿改写，引文核验通过，
    采纳后进入既有“修正建议 → 审批 → 签章”链路。

阶段 B（T1，2026-12-02 下午）：签收更正版。
  * 新增 T1 快照，T0 旧快照仍可查取舍原因与当时资料；
  * 同一取舍记录再次生成赔偿方案，比对依据指纹，回答“依据有无生效变化”；
  * 签收不等于解除取舍，矛盾视图仍双依据保留。

``output_dir`` 给出时把视图、快照、方案、核验与比对结果落盘为 JSON/Markdown。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.services.opinion_review.contradiction import render_markdown
from app.services.opinion_review.corpus import resolve_citation
from app.services.opinion_review.service import OpinionReviewService

T0_AT = "2026-12-02T09:12:00+08:00"
T1_AT = "2026-12-02T15:00:00+08:00"
ACTOR = "周明"
RECORD_ID = "SEL-RV-2026-1128-01"
CORRECTION_REPORT_ID = "RPT-ZY-20261128-V2CORR"
MH_TERM_REF = "RPT-MH-20261120-V1#MH-P3-1"
ZY_TERM_REF = "RPT-ZY-20261128-V2CORR#ZY-C1-P3-2"
MH_COMP_REF = "RPT-MH-20261120-V1#MH-P4-1"


class Checklist:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def require(self, condition: bool, check_id: str, name: str, detail: Any = "") -> bool:
        self.checks.append(
            {
                "id": check_id,
                "name": name,
                "passed": bool(condition),
                "detail": detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False),
            }
        )
        return bool(condition)

    @property
    def all_passed(self) -> bool:
        return all(item["passed"] for item in self.checks)


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _write_report_md(path: Path, result: dict[str, Any]) -> None:
    lines = [
        "# 外聘意见矛盾引文复核 · 两阶段复现报告",
        "",
        f"- 复核编号：`{RECORD_ID}`（RV-2026-1128 星河产线设备采购合同）",
        f"- 复现结论：{'✅ 全部验收点通过' if result['all_passed'] else '❌ 存在未通过验收点'}",
        "",
        "## 核心问答",
        "",
        "1. **更正未签收时，本次是否给出可送审的赔偿改写？** "
        "是。赔偿论点 ARG-COMP 已核定，生成 `PROP-ARG-COMP-01` 赔偿改写，"
        "保留明衡 V1.0 第4.1段实际引用结论（按实际损失 386,000 元主张），"
        "引文六项核验全部通过；采纳后写入修正建议并自动创建审批节点，"
        "审批通过后自动生成签章记录。",
        "2. **解除主张如何处理？** 明衡 V1.0 第3.1段（立即解除）与正源更正版 "
        "V2.0-C1 第3.2段（先催告补救）对同一第8.1/8.2条给出相反建议；"
        "两处依据全部保留，更正未签收且取舍未决，解除方案被门禁阻断，不写入可采纳方案。",
        "3. **更正确认后，这笔赔偿办理的依据有无生效变化？** "
        f"无。签收前后赔偿依据指纹一致（`{result['effect']['compensation_basis_fingerprint_t0']}`），"
        "赔偿方案主依据始终是已签收的明衡 V1.0 第4.1段；签收只改变正源更正版的收文状态。"
        "解除论点在签收后仍为待取舍，矛盾视图继续保留两处依据；T0 旧快照仍可查取舍原因与当时资料。",
        "",
        "## 验收清单",
        "",
        "| 编号 | 验收点 | 结果 | 说明 |",
        "| --- | --- | --- | --- |",
    ]
    for check in result["checks"]:
        lines.append(
            f"| {check['id']} | {check['name']} | "
            f"{'✅ 通过' if check['passed'] else '❌ 失败'} | {check['detail'].replace('|', '丨')} |"
        )
    lines.extend(
        [
            "",
            "## 产物清单",
            "",
        ]
    )
    for artifact in result.get("artifacts", []):
        lines.append(f"- `{artifact}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_two_phase_reproduction(output_dir: str | Path | None = None) -> dict[str, Any]:
    out = Path(output_dir) if output_dir else None
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
    artifacts: list[str] = []

    svc = OpinionReviewService()
    chk = Checklist()

    # ==============================================================
    # 阶段 A：T0 更正尚未签收
    # ==============================================================
    record = svc.get_record(RECORD_ID)
    term_item = next(i for i in record["items"] if i["argument_id"] == "ARG-TERM")
    comp_item = next(i for i in record["items"] if i["argument_id"] == "ARG-COMP")

    chk.require(record["登记编号"] == RECORD_ID, "R01", "从同一个取舍记录开始复现")
    chk.require(
        comp_item["status"] == "confirmed"
        and comp_item["chosen_citation"] == MH_COMP_REF,
        "A01", "赔偿论点在 T0 已核定且选定明衡 V1.0 第4.1段",
        comp_item.get("source_artifact"),
    )
    chk.require(term_item["status"] == "pending", "A02", "解除论点 T0 处于待取舍")

    t0_snapshot = svc.get_snapshot("T0-unsigned", RECORD_ID)
    chk.require(
        t0_snapshot["receipt_states"][CORRECTION_REPORT_ID] == "unsigned",
        "A03", "T0 快照固化“更正未签收”状态",
        t0_snapshot["receipt_states"],
    )

    view_t0 = svc.get_view(generated_at=T0_AT)
    view_md_t0 = render_markdown(view_t0)
    term_topic_t0 = next(t for t in view_t0["topics"] if t["topic_id"] == "TERM-82")
    comp_topic_t0 = next(t for t in view_t0["topics"] if t["topic_id"] == "COMP-113")

    chk.require(
        term_topic_t0["relation"] == "contradictory",
        "A10", "矛盾视图把解除主题识别为相反主张",
        term_topic_t0["relation_label"],
    )
    t0_refs = {side["ref"] for side in term_topic_t0["sides"]}
    chk.require(
        {MH_TERM_REF, ZY_TERM_REF} <= t0_refs,
        "A11", "相反主张的两处依据同时保留",
        sorted(t0_refs),
    )
    zy_side_t0 = next(s for s in term_topic_t0["sides"] if s["report_id"] == CORRECTION_REPORT_ID)
    mh_side_t0 = next(s for s in term_topic_t0["sides"] if s["report_id"] == "RPT-MH-20261120-V1")
    chk.require(
        zy_side_t0["version"] == "V2.0-C1"
        and zy_side_t0["paragraph_id"] == "ZY-C1-P3-2"
        and zy_side_t0["receipt_status"] == "unsigned"
        and zy_side_t0["confirmation_eligible"] is False
        and zy_side_t0["unsigned_correction"] is True,
        "A12", "未签收更正引文指向 V2.0-C1 原段落且不被标作已确认",
        {k: zy_side_t0[k] for k in ("version", "paragraph_id", "receipt_status", "confirmation_eligible")},
    )
    chk.require(
        mh_side_t0["confirmation_eligible"] is True and mh_side_t0["receipt_status"] == "signed",
        "A13", "明衡已签收意见段落具备确认资格",
    )
    chk.require(
        all(
            side["version"] and side["paragraph_id"] and side["pointer"]
            for topic in view_t0["topics"] for side in topic["sides"]
        ),
        "A14", "自动引文全部指向明确文稿版本和原段落",
    )
    chk.require(
        comp_topic_t0["relation"] == "consistent" and len(comp_topic_t0["sides"]) == 2,
        "A15", "赔偿主题两家结论一致（已核定论点仍属整次复核）",
    )

    # 逆序输入也不得把较晚意见默认成唯一结论。
    view_reversed = svc.get_view(generated_at=T0_AT, report_ids=[CORRECTION_REPORT_ID, "RPT-MH-20261120-V1"])
    term_reversed = next(t for t in view_reversed["topics"] if t["topic_id"] == "TERM-82")
    chk.require(
        len(term_reversed["sides"]) == 2
        and term_reversed["resolution"] in ("unresolved", "pending_selection")
        and term_reversed["selected_citation_ref"] is None,
        "A16", "主题匹配不因版本顺序把后来意见当作唯一结论",
        term_reversed["resolution"],
    )

    # 生成方案（不落库）。
    proposal_set_t0 = svc.generate(RECORD_ID, generated_at=T0_AT)
    chk.require(
        len(proposal_set_t0["proposals"]) == 1
        and proposal_set_t0["proposals"][0]["argument_id"] == "ARG-COMP",
        "A20", "生成结果中只有获确认的赔偿论点进入可采纳方案",
        [p["argument_id"] for p in proposal_set_t0["proposals"]],
    )
    chk.require(
        len(proposal_set_t0["blocked"]) == 1
        and proposal_set_t0["blocked"][0]["argument_id"] == "ARG-TERM",
        "A21", "解除论点被阻断并保留两侧依据",
        proposal_set_t0["blocked"][0]["block_codes"],
    )
    blocked_term = proposal_set_t0["blocked"][0]
    chk.require(
        {
            "ARGUMENT_NOT_CONFIRMED",
            "OPPOSING_VIEWS_UNRESOLVED",
            "UNSIGNED_CORRECTION_NOT_CONFIRMED",
        }
        <= set(blocked_term["block_codes"]),
        "A22", "解除阻断同时记录未确认、矛盾未决、更正未签收三类原因",
        blocked_term["block_codes"],
    )
    comp_proposal = proposal_set_t0["proposals"][0]
    source_conclusion = resolve_citation(MH_COMP_REF)["conclusion"]
    chk.require(
        comp_proposal["retained_conclusion"] == source_conclusion
        and "386,000" in comp_proposal["rewrite_text"]
        and "第11.3条" in comp_proposal["rewrite_text"]
        and "第五百八十五条" in comp_proposal["rewrite_text"],
        "A23", "赔偿改写保留实际引用结论原文与金额/条款锚点",
        comp_proposal["proposal_id"],
    )

    # 法务立即尝试单独采纳解除建议 → 必须被拒绝。
    term_attempt = svc.adopt_argument("ARG-TERM", RECORD_ID, actor=ACTOR)
    chk.require(
        term_attempt["ok"] is False and term_attempt["code"] == "ARGUMENT_NOT_CONFIRMED",
        "A24", "立即采纳解除建议被取舍门禁拒绝（不落方案）",
        term_attempt.get("message", ""),
    )

    # 从同一个取舍记录采纳整组建议。
    adoption = svc.adopt(RECORD_ID, actor=ACTOR, adopted_at=T0_AT)
    chk.require(
        adoption["ok"] and len(adoption["adopted"]) == 1,
        "A30", "采纳执行：仅赔偿改写写入修正建议模块",
        [a["argument_id"] for a in adoption["adopted"]],
    )
    adopted_comp = adoption["adopted"][0]
    v0 = adopted_comp["verification"]
    chk.require(
        adopted_comp["argument_id"] == "ARG-COMP" and adopted_comp["verification_ok"] is True,
        "A31", "赔偿送审包引文核验全部通过",
        f"{v0['passed_count']}/{v0['passed_count'] + v0['failed_count']} 项核验通过",
    )
    submission_id = adopted_comp["submission_id"]

    # 复用既有“采纳建议 → 审批节点 → 审批通过 → 签章”链路。
    from app.services.approval import ApprovalService
    from app.store import store

    replacement_row = store.find("replacement", adopted_comp["replacement_id"])
    chk.require(
        replacement_row is not None and replacement_row["status"] == "已确认",
        "A32", "赔偿修正建议经既有采纳动作流转为已确认",
        replacement_row.get("status") if replacement_row else None,
    )
    approval_id = adopted_comp["approval_id"]
    approval_updated, approval_msg = ApprovalService().run_action(approval_id, "审批通过")
    chk.require(approval_updated is not None, "A33", "送审批后审批通过", approval_msg)
    stamps = [s for s in store.rows("stamp") if s.get("_approval_id") == approval_id]
    chk.require(len(stamps) >= 1, "A34", "审批通过自动生成签章记录", len(stamps))

    verification_t0 = svc.verify_submission(submission_id, verified_at=T0_AT)
    chk.require(
        verification_t0["ok"] and verification_t0["failed_count"] == 0,
        "A35", "送审批环节可独立核验对应引文且全部通过",
        [c["code"] for c in verification_t0["checks"] if not c["passed"]],
    )

    # 阶段 A 产物落盘。
    if out is not None:
        for name, payload in [
            ("contradiction_view_T0.json", view_t0),
            ("proposal_set_T0.json", proposal_set_t0),
            ("adoption_T0.json", adoption),
            ("verification_T0.json", verification_t0),
            ("selection_T0_snapshot.json", t0_snapshot),
        ]:
            _write_json(out / name, payload)
            artifacts.append(name)
        (out / "contradiction_view_T0.md").write_text(view_md_t0, encoding="utf-8")
        artifacts.append("contradiction_view_T0.md")

    # ==============================================================
    # 阶段 B：签收更正（同一个取舍记录继续演进）
    # ==============================================================
    sign_result = svc.sign_report(
        CORRECTION_REPORT_ID, signed_by=ACTOR, signed_at=T1_AT
    )
    chk.require(
        sign_result["sign_result"].get("after") == "signed",
        "B01", "正源更正版完成签收登记",
        sign_result["sign_result"],
    )

    view_t1 = svc.get_view(generated_at=T1_AT)
    view_md_t1 = render_markdown(view_t1)
    term_topic_t1 = next(t for t in view_t1["topics"] if t["topic_id"] == "TERM-82")
    zy_side_t1 = next(s for s in term_topic_t1["sides"] if s["report_id"] == CORRECTION_REPORT_ID)
    chk.require(
        zy_side_t1["receipt_status"] == "signed"
        and zy_side_t1["confirmation_eligible"] is True,
        "B02", "签收后更正段落收文状态变为已签收",
        {k: zy_side_t1[k] for k in ("receipt_status", "confirmation_eligible")},
    )
    chk.require(
        term_topic_t1["relation"] == "contradictory"
        and len(term_topic_t1["sides"]) == 2
        and term_topic_t1["resolution"] in ("pending_selection", "unresolved"),
        "B03", "签收不自动选择解除结论，相反主张仍双依据保留且未决",
        term_topic_t1["resolution"],
    )

    # 旧快照仍可查。
    t0_snapshot_after = svc.get_snapshot("T0-unsigned", RECORD_ID)
    t1_snapshot = svc.get_snapshot("T1-signed", RECORD_ID)
    live_record = svc.get_record(RECORD_ID)
    chk.require(
        t0_snapshot_after["receipt_states"][CORRECTION_REPORT_ID] == "unsigned",
        "B04", "T0 旧快照在签收后仍显示更正未签收（旧件可查）",
    )
    chk.require(
        t1_snapshot["receipt_states"][CORRECTION_REPORT_ID] == "signed",
        "B05", "T1 快照记录签收后状态",
    )
    chk.require(
        any(e.get("type") == "correction_signed" for e in live_record["events"]),
        "B06", "取舍记录事件流追加 correction_signed 留痕",
    )
    t0_term_snapshot_item = next(
        i for i in t0_snapshot_after["items"] if i["argument_id"] == "ARG-TERM"
    )
    chk.require(
        "尚未签收" in t0_term_snapshot_item["reason"]
        and any(m["ref"] == CORRECTION_REPORT_ID for m in t0_snapshot_after["materials"]),
        "B07", "复核旧件仍能查取舍原因和当时可用资料",
    )

    # 依据生效变化比对。
    effect = svc.compare_basis_effect(t0_submission_id=submission_id, signed_at=T1_AT)
    chk.require(
        effect["same_selection_record_id"] == RECORD_ID
        and effect["compensation_basis_changed"] is False
        and effect["compensation_basis_fingerprint_t0"]
        == effect["compensation_basis_fingerprint_t1"],
        "B10", "更正确认后赔偿办理依据指纹一致、无生效变化",
        effect["effective_effect"],
    )
    chk.require(
        effect["correction_receipt"]["before"] == "unsigned"
        and effect["correction_receipt"]["after"] == "signed"
        and effect["correction_receipt"]["content_changed_by_signing"] is False,
        "B11", "签收仅改变更正收文状态，段落内容哈希不变",
    )
    chk.require(
        effect["termination_after_sign"]["selection_status"] == "pending"
        and effect["termination_after_sign"]["both_bases_retained"] is True,
        "B12", "签收后解除论点仍待取舍且两处依据保留",
        effect["termination_after_sign"],
    )

    verification_after = svc.verify_submission(submission_id, verified_at=T1_AT)
    chk.require(
        verification_after["ok"],
        "B13", "签收后对 T0 赔偿送审包重新核验，引文依然全部通过",
        [c["code"] for c in verification_after["checks"] if not c["passed"]],
    )

    if out is not None:
        for name, payload in [
            ("contradiction_view_T1.json", view_t1),
            ("selection_T1_snapshot.json", t1_snapshot),
            ("basis_effect_T1.json", effect),
            ("verification_T1_after_sign.json", verification_after),
        ]:
            _write_json(out / name, payload)
            artifacts.append(name)
        (out / "contradiction_view_T1.md").write_text(view_md_t1, encoding="utf-8")
        artifacts.append("contradiction_view_T1.md")
        _write_report_md(out / "reproduction_report.md", {
            "all_passed": chk.all_passed,
            "checks": chk.checks,
            "artifacts": artifacts,
            "effect": effect,
        })
        artifacts.append("reproduction_report.md")

    return {
        "all_passed": chk.all_passed,
        "checks": chk.checks,
        "artifacts": artifacts,
        "t0": {
            "view": view_t0,
            "proposal_set": proposal_set_t0,
            "adoption_summary": {
                "adopted": adoption["adopted"],
                "rejected": adoption["rejected"],
            },
            "submission_id": submission_id,
            "verification": verification_t0,
        },
        "t1": {
            "view": view_t1,
            "sign_result": sign_result["sign_result"],
            "snapshot_rounds": [s["round"] for s in live_record.get("snapshots", [])],
            "verification_after_sign": verification_after,
        },
        "effect": effect,
    }
