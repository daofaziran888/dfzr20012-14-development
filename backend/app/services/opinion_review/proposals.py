"""修正方案生成：消费意见取舍记录。

只有取舍记录中 ``status == confirmed`` 且选定引文可解析、来源已签收的论点，
才会产出 ``adoptable=True`` 的修正方案；相反主张未决或更正未签收的论点
只产出 ``blocked`` 说明并保留两侧引文，绝不生成可采纳改写。
"""
from __future__ import annotations

import json
from typing import Any

from app.services.opinion_review.corpus import (
    TARGET_DRAFT,
    REVIEW,
    resolve_citation,
    receipt_status_for,
    REPORTS_BY_ID,
)
from app.services.opinion_review.contradiction import sha256_text

# 阻断码（测试与前端按码处理）。
CODE_NOT_CONFIRMED = "ARGUMENT_NOT_CONFIRMED"
CODE_CONFLICT_UNRESOLVED = "OPPOSING_VIEWS_UNRESOLVED"
CODE_UNSIGNED_CORRECTION = "UNSIGNED_CORRECTION_NOT_CONFIRMED"
CODE_CHOSEN_CITATION_INVALID = "CHOSEN_CITATION_INVALID"

COMP_REWRITE_ANCHORS = ["第11.3条", "386,000", "第五百八十五条"]


def basis_fingerprint(manifest: list[dict[str, Any]]) -> str:
    """对“实际依据集合 + 结论哈希”做规范化指纹，用于签收前后的依据生效比对。"""
    canonical = [
        {
            "ref": item["ref"],
            "kind": item.get("kind"),
            "version": item.get("version"),
            "paragraph_id": item.get("paragraph_id"),
            "conclusion_sha256": item.get("conclusion_sha256"),
        }
        for item in sorted(manifest, key=lambda x: x["ref"])
    ]
    return sha256_text(json.dumps(canonical, ensure_ascii=False, sort_keys=True))


def _build_compensation_rewrite(chosen: dict[str, Any], item: dict[str, Any]) -> str:
    """基于核定的明衡 V1.0 第4.1段结论生成赔偿改写（数字与结论均来自原段落）。"""
    report = REPORTS_BY_ID[chosen["report_id"]]
    para = next(p for p in report["paragraphs"] if p["paragraph_id"] == chosen["paragraph_id"])
    a = para["amounts"]
    return (
        "【《致星河设备制造有限公司索赔函》第二部分“赔偿请求”改写稿】\n"
        f"贵司未按《星河产线设备采购合同》（CT-XH-2026-017，v1.2）约定于2026年10月15日前"
        f"交付全部设备，截至2026年11月20日已逾期{a['delay_days']}日，"
        f"依合同第11.3条按合同总价人民币{a['contract_total']:,}元、每日0.5‰计算，"
        f"逾期违约金暂计人民币{a['liquidated_damages']:,}元。\n"
        f"因贵司逾期，我方为避免产线停产另行向第三方采购同型设备，"
        f"产生替代采购价差损失人民币{a['cover_price_diff']:,}元，"
        f"并发生额外仓储及人工费用人民币{a['storage_labor']:,}元，"
        f"实际损失合计人民币{a['actual_loss']:,}元；约定违约金低于实际损失，"
        f"依据《中华人民共和国民法典》第五百八十五条第二款及合同第11.3条，"
        f"我方请求将赔偿金额调整至实际损失人民币{a['claimed_amount']:,}元，"
        f"并随附替代采购合同、价差发票及仓储费用凭证。\n"
        f"（本改写保留外聘意见实际引用结论；引文指针：{chosen['pointer']}。）"
    )


def _build_manifest(item: dict[str, Any]) -> list[dict[str, Any]]:
    """构造方案引文清单：主依据 = 取舍选定引文，另附合同条款与核定单。"""
    primary_ref = item["chosen_citation"]
    primary = resolve_citation(primary_ref)
    primary_entry = dict(primary)
    primary_entry["role"] = "primary_chosen_conclusion"
    primary_entry["conclusion_sha256"] = sha256_text(primary["conclusion"])

    manifest: list[dict[str, Any]] = [primary_entry]

    # 主段落引用到的合同条款作为配套依据。
    for clause_id in primary.get("clause_refs", []):
        clause_ref = f"CT-XH-2026-017#{clause_id}"
        if clause_ref not in {m["ref"] for m in manifest}:
            entry = resolve_citation(clause_ref)
            entry["role"] = "contract_basis"
            entry["conclusion_sha256"] = sha256_text(entry["conclusion"])
            manifest.append(entry)

    # 取舍记录中登记的来源核定单（若有）。
    source_artifact = item.get("source_artifact")
    if source_artifact:
        entry = resolve_citation(source_artifact)
        entry["role"] = "selection_approval_artifact"
        entry["conclusion_sha256"] = sha256_text(entry["conclusion"])
        manifest.append(entry)

    # 主段落引用的法条。
    report = REPORTS_BY_ID.get(primary.get("report_id", ""))
    if report:
        para = next(
            (p for p in report["paragraphs"] if p["paragraph_id"] == primary["paragraph_id"]),
            None,
        )
        for law_ref in (para or {}).get("law_refs", []):
            entry = resolve_citation(law_ref)
            entry["role"] = "statute_basis"
            entry["conclusion_sha256"] = sha256_text(entry["conclusion"])
            manifest.append(entry)
    return manifest


def build_proposal_set(
    record: dict[str, Any],
    receipt_rows: list[dict[str, Any]],
    *,
    generated_at: str,
) -> dict[str, Any]:
    """从同一份取舍记录生成整次复核的方案集（可采纳 + 阻断清单）。"""
    proposals: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []

    for item in record.get("items", []):
        argument_id = item["argument_id"]
        section = next(
            (s for s in TARGET_DRAFT["sections"] if s["argument_id"] == argument_id),
            None,
        )

        if item.get("status") != "confirmed" or not item.get("chosen_citation"):
            block_reasons = [CODE_NOT_CONFIRMED]
            messages = ["取舍记录中该论点尚未获确认，不能写入可采纳方案"]
            if item.get("opposition"):
                block_reasons.append(CODE_CONFLICT_UNRESOLVED)
                messages.append("同一主题存在相反主张，两处依据均保留但尚未完成取舍")
            # 检查候选依据中是否含未签收更正。
            unsigned_candidates = []
            for ref in item.get("candidate_citations", []):
                try:
                    resolved = resolve_citation(ref)
                except Exception:  # noqa: BLE001 - 语料外引用仅记录
                    continue
                if resolved["kind"] != "external_report_paragraph":
                    continue
                receipt = receipt_status_for(
                    REPORTS_BY_ID[resolved["report_id"]], receipt_rows
                )
                if receipt["receipt_status"] == "unsigned":
                    unsigned_candidates.append(ref)
            if unsigned_candidates:
                block_reasons.append(CODE_UNSIGNED_CORRECTION)
                messages.append(
                    "候选依据含尚未签收的更正版：" + "、".join(unsigned_candidates)
                    + "；未签收更正不能被标作已确认"
                )
            blocked.append(
                {
                    "argument_id": argument_id,
                    "title": item.get("title", argument_id),
                    "topic_id": item.get("topic_id"),
                    "adoptable": False,
                    "block_codes": block_reasons,
                    "block_messages": messages,
                    "selection_status": item.get("status"),
                    "reason": item.get("reason", ""),
                    "target_section": section,
                    "retained_bases": [
                        {
                            "ref": ref,
                            "pointer": _safe_pointer(ref),
                        }
                        for ref in item.get("candidate_citations", [])
                    ],
                }
            )
            continue

        # 已确认论点：解析主引文并做签收门禁。
        try:
            chosen = resolve_citation(item["chosen_citation"])
        except Exception as exc:  # noqa: BLE001
            blocked.append(
                {
                    "argument_id": argument_id,
                    "title": item.get("title", argument_id),
                    "adoptable": False,
                    "block_codes": [CODE_CHOSEN_CITATION_INVALID],
                    "block_messages": [f"选定引文无法解析：{exc}"],
                    "selection_status": item.get("status"),
                    "target_section": section,
                    "retained_bases": [],
                }
            )
            continue

        if chosen["kind"] == "external_report_paragraph":
            receipt = receipt_status_for(REPORTS_BY_ID[chosen["report_id"]], receipt_rows)
            if receipt["receipt_status"] != "signed" or chosen.get("report_status") != "active":
                blocked.append(
                    {
                        "argument_id": argument_id,
                        "title": item.get("title", argument_id),
                        "adoptable": False,
                        "block_codes": [CODE_UNSIGNED_CORRECTION],
                        "block_messages": [
                            f"选定依据 {item['chosen_citation']} 签收状态为 "
                            f"{receipt['receipt_status']}，不得写入可采纳方案"
                        ],
                        "selection_status": item.get("status"),
                        "target_section": section,
                        "retained_bases": [{"ref": item["chosen_citation"],
                                            "pointer": chosen["pointer"]}],
                    }
                )
                continue

        manifest = _build_manifest(item)
        rewrite = _build_compensation_rewrite(chosen, item)
        proposal = {
            "proposal_id": f"PROP-{argument_id}-01",
            "argument_id": argument_id,
            "argument_name": next(
                (a["name"] for a in REVIEW["arguments"] if a["argument_id"] == argument_id),
                argument_id,
            ),
            "topic_id": item.get("topic_id"),
            "adoptable": True,
            "selection_record_id": record.get("登记编号"),
            "confirmed_by": item.get("decided_by"),
            "confirmed_at": item.get("decided_at"),
            "source_artifact": item.get("source_artifact"),
            "target_draft_id": TARGET_DRAFT["draft_id"],
            "target_draft_title": TARGET_DRAFT["title"],
            "target_section": section,
            "original_text": section["original_text"] if section else "",
            "rewrite_text": rewrite,
            "rewrite_anchors": COMP_REWRITE_ANCHORS if argument_id == "ARG-COMP" else [],
            "primary_citation": item["chosen_citation"],
            "retained_conclusion": chosen["conclusion"],
            "conclusion_sha256": sha256_text(chosen["conclusion"]),
            "citation_manifest": manifest,
            "basis_fingerprint": basis_fingerprint(manifest),
            "generated_at": generated_at,
            "risk_note": (
                "送审稿赔偿段落仅主张暂计违约金54,000元，未覆盖已核定的实际损失386,000元，"
                "且未援引第11.3条损失差额调整规则，赔偿请求明显不足。"
            ),
            "footnote": (
                f"依据取舍记录 {record.get('登记编号')} 中已确认论点 {argument_id} 生成；"
                f"保留结论来自 {chosen['pointer']}"
            ),
        }
        proposals.append(proposal)

    return {
        "record_id": record.get("登记编号"),
        "generated_at": generated_at,
        "proposals": proposals,
        "blocked": blocked,
        "adoptable_count": len(proposals),
        "blocked_count": len(blocked),
        "basis_fingerprint": proposals[0]["basis_fingerprint"] if proposals else None,
    }


def _safe_pointer(ref: str) -> str:
    try:
        return resolve_citation(ref)["pointer"]
    except Exception:  # noqa: BLE001
        return ref
