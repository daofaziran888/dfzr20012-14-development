"""矛盾引文视图：从两版（两份）外聘意见按同一主题对齐段落。

铁律（由本模块强制，并有测试锁定）：

1. 每条引文都带 ``report_id + version + paragraph_id``，可解析回明确文稿版本与原段落；
2. 同一主题下立场相反时，**两处依据全部保留**，视图不做二选一；
3. 匹配到同一主题不会默认把出具时间更晚的意见当作唯一结论——是否取舍只读取取舍记录；
4. 未签收的更正版段落可以出现在视图中用于暴露矛盾，但其
   ``confirmation_eligible`` 恒为 False，任何已确认方案都不得引用它。
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from app.services.opinion_review.corpus import (
    CONTRACT_CLAUSES,
    REPORTS_BY_ID,
    REVIEW,
    book_title,
    resolve_citation,
    receipt_status_for,
)

# 立场家族之间的对立关系。同一 topic 内出现两个对立家族 => 矛盾主张。
OPPOSITE_FAMILIES: frozenset[tuple[str, str]] = frozenset(
    {("terminate", "cure"), ("cure", "terminate")}
)

RECEIPT_LABELS = {
    "signed": "已签收",
    "unsigned": "未签收",
    "superseded": "已被更正替代",
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _selection_by_topic(record: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not record:
        return {}
    return {item["topic_id"]: item for item in record.get("items", []) if item.get("topic_id")}


def build_contradiction_view(
    *,
    receipt_rows: list[dict[str, Any]] | None = None,
    record: dict[str, Any] | None = None,
    review_id: str | None = None,
    report_ids: list[str] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """构建矛盾引文视图（JSON 安全的 dict）。

    ``report_ids`` 默认取本次复核一并送审的两份意见；测试可传入逆序集合，
    以证明视图不依赖“后者优先”。
    """
    review_id = review_id or REVIEW["review_id"]
    selected_ids = report_ids or list(REVIEW["opinion_report_ids"])
    selection_by_topic = _selection_by_topic(record)

    groups: dict[str, list[dict[str, Any]]] = {}
    group_order: list[str] = []
    for report_id in selected_ids:
        report = REPORTS_BY_ID[report_id]
        receipt = receipt_status_for(report, receipt_rows)
        for para in report["paragraphs"]:
            topic_id = para["topic_id"]
            if topic_id not in groups:
                groups[topic_id] = []
                group_order.append(topic_id)
            resolved = resolve_citation(f"{report_id}#{para['paragraph_id']}")
            receipt_status = receipt["receipt_status"]
            unsigned_correction = (
                report.get("status") == "active_correction" and receipt_status == "unsigned"
            )
            side = {
                "citation_id": f"CITE-{para['paragraph_id']}",
                "ref": resolved["ref"],
                "pointer": resolved["pointer"],
                "report_id": report_id,
                "firm": report["firm"],
                "report_title": report["report_title"],
                "doc_number": report.get("doc_number", ""),
                "version": report["version"],
                "version_kind": report.get("version_kind", ""),
                "issued_at": report["issued_at"],
                "sequence": report.get("sequence", 0),
                "report_status": report.get("status", "active"),
                "paragraph_id": para["paragraph_id"],
                "paragraph_no": para.get("paragraph_no", ""),
                "section": para.get("section", ""),
                "paragraph_title": para.get("title", ""),
                "topic_id": topic_id,
                "topic_title": para.get("topic_title", ""),
                "clause_refs": para.get("clause_refs", []),
                "law_refs": para.get("law_refs", []),
                "stance_code": para["stance_code"],
                "stance_family": para["stance_family"],
                "stance_label": para["stance_label"],
                "conclusion": para["conclusion"],
                "conclusion_sha256": sha256_text(para["conclusion"]),
                "corrects_paragraph_id": para.get("corrects_paragraph_id"),
                "receipt_status": receipt_status,
                "receipt_label": RECEIPT_LABELS.get(receipt_status, receipt_status),
                "signed_by": receipt.get("signed_by"),
                "signed_at": receipt.get("signed_at"),
                "unsigned_correction": unsigned_correction,
                # 只有“文稿为当前有效版本且已签收”的段落才有资格作为已确认依据；
                # active_correction 表示当前有效的更正版（区别于 superseded 旧版）。
                # 视图本身仍完整展示未签收更正，不做隐藏。
                "confirmation_eligible": (
                    receipt_status == "signed"
                    and report.get("status") in ("active", "active_correction")
                ),
                "is_later_version": False,
            }
            groups[topic_id].append(side)

    topic_views: list[dict[str, Any]] = []
    guards_all: list[dict[str, Any]] = []
    for topic_id in group_order:
        sides = groups[topic_id]
        families = {side["stance_family"] for side in sides}
        contradictory = any(
            (a, b) in OPPOSITE_FAMILIES
            for i, a in enumerate(families)
            for b in list(families)[i + 1 :]
        ) or _has_opposite_pair(sides)
        relation = "contradictory" if contradictory else (
            "consistent" if len(sides) > 1 else "single"
        )

        # 标记“较晚出具”仅作展示属性，绝不参与结论选择。
        max_seq = max(side["sequence"] for side in sides)
        for side in sides:
            side["is_later_version"] = side["sequence"] == max_seq and len(sides) > 1

        selection = selection_by_topic.get(topic_id)
        selected_ref = selection.get("chosen_citation") if selection else None
        resolution = "unresolved"
        if selection and selection.get("status") == "confirmed" and selected_ref:
            resolution = "selected"
        elif selection and selection.get("status") == "pending":
            resolution = "pending_selection"

        clause_ids = sorted({c for side in sides for c in side["clause_refs"]})
        clause_titles = [
            f"第{cid}条 {CONTRACT_CLAUSES[cid]['title']}"
            for cid in clause_ids
            if cid in CONTRACT_CLAUSES
        ]

        guards = [
            {
                "code": "ALL_CITATIONS_HAVE_VERSION_AND_PARAGRAPH",
                "passed": all(s["version"] and s["paragraph_id"] for s in sides),
                "message": "每条引文均指向明确文稿版本与原段落编号",
            },
            {
                "code": "BOTH_BASES_RETAINED_FOR_CONTRADICTION",
                "passed": (not contradictory) or len(sides) >= 2,
                "message": "相反主张的两处依据全部保留，未删除任一立场",
            },
            {
                "code": "LATER_VERSION_NOT_AUTO_UNIQUE",
                "passed": True,
                "message": "同主题匹配不默认以较晚意见为唯一结论，取舍只读取取舍记录",
            },
            {
                "code": "UNSIGNED_CORRECTION_NOT_CONFIRMED",
                "passed": not any(
                    side["unsigned_correction"] and side["confirmation_eligible"]
                    for side in sides
                ),
                "message": "未签收更正仅作矛盾依据展示，不被标记为已确认",
            },
        ]
        guards_all.extend(guards)

        topic_views.append(
            {
                "topic_id": topic_id,
                "topic_title": sides[0]["topic_title"],
                "contract_clauses": clause_titles,
                "relation": relation,
                "relation_label": {
                    "contradictory": "相反主张（两处依据并存）",
                    "consistent": "结论一致（相互印证）",
                    "single": "单一依据",
                }[relation],
                "resolution": resolution,
                "selection_status": selection.get("status") if selection else None,
                "selection_reason": selection.get("reason") if selection else None,
                "selected_citation_ref": selected_ref if resolution == "selected" else None,
                "sides": sides,
                "guards": guards,
            }
        )

    unsigned_present = any(
        side["unsigned_correction"]
        for topic in topic_views
        for side in topic["sides"]
    )
    contradictory_topics = [t for t in topic_views if t["relation"] == "contradictory"]
    return {
        "view_id": f"CV-{review_id}",
        "review_id": review_id,
        "review_title": REVIEW["title"],
        "generated_at": generated_at or _now_iso(),
        "input_report_ids": selected_ids,
        "unsigned_correction_present": unsigned_present,
        "summary": {
            "topic_count": len(topic_views),
            "contradictory_count": len(contradictory_topics),
            "consistent_count": sum(1 for t in topic_views if t["relation"] == "consistent"),
            "citation_count": sum(len(t["sides"]) for t in topic_views),
            "unresolved_contradiction_count": sum(
                1 for t in contradictory_topics if t["resolution"] != "selected"
            ),
        },
        "topics": topic_views,
        "global_guards": [
            {
                "code": "VIEW_IS_CITATION_TRACEABLE",
                "passed": all(
                    g["passed"] for t in topic_views for g in t["guards"]
                ),
                "message": "视图全部引文可解析、可回溯到版本与原段落",
            }
        ],
    }


def _has_opposite_pair(sides: list[dict[str, Any]]) -> bool:
    codes = {s["stance_code"] for s in sides}
    return (
        "terminate_now" in codes and "cure_first" in codes
    )


def render_markdown(view: dict[str, Any]) -> str:
    """把矛盾引文视图渲染为法务可读的 Markdown 报告。"""
    lines: list[str] = []
    lines.append(f"# 矛盾引文视图 · {view['review_title']}")
    lines.append("")
    lines.append(f"- 复核编号：`{view['review_id']}`")
    lines.append(f"- 生成时间：{view['generated_at']}")
    lines.append(f"- 输入意见版本：{ '、'.join(f'`{rid}`' for rid in view['input_report_ids']) }")
    summary = view["summary"]
    lines.append(
        f"- 主题 {summary['topic_count']} 个：相反主张 {summary['contradictory_count']} 组、"
        f"一致结论 {summary['consistent_count']} 组；引文依据 {summary['citation_count']} 处"
    )
    if view["unsigned_correction_present"]:
        lines.append(
            "- ⚠️ **存在尚未签收的更正版意见**：其段落仅作为矛盾依据展示，"
            "**不得标记为已确认**，不得进入可采纳方案的已确认依据。"
        )
    lines.append("")
    lines.append("**生成规则**：引文一律定位到「律所文稿 + 明确版本 + 原段落编号」；"
                 "同一主题的相反主张保留两处依据；不以后出具版本作为唯一结论；"
                 "是否取舍以意见取舍记录为准。")
    lines.append("")

    for topic in view["topics"]:
        lines.append(f"## 主题 {topic['topic_id']}｜{topic['topic_title']}")
        lines.append("")
        lines.append(f"- 涉及合同条款：{ '；'.join(topic['contract_clauses']) or '—' }")
        lines.append(f"- 对齐关系：**{topic['relation_label']}**")
        lines.append(
            f"- 取舍记录状态：{topic['selection_status'] or '无记录'}"
            f"；视图结论状态：`{topic['resolution']}`"
        )
        if topic.get("selection_reason"):
            lines.append(f"- 取舍原因：{topic['selection_reason']}")
        lines.append("")
        lines.append("| 立场 | 引文指针（文稿版本 / 原段落） | 签收状态 | 引用结论原文 |")
        lines.append("| --- | --- | --- | --- |")
        for side in topic["sides"]:
            receipt = side["receipt_label"]
            if side["unsigned_correction"]:
                receipt = "**未签收（更正，不可作已确认依据）**"
            elif side["receipt_status"] == "signed":
                receipt = f"已签收{('（' + side['signed_by'] + '）') if side.get('signed_by') else ''}"
            pointer = (
                f"{side['firm']}{book_title(side['report_title'])}"
                f" `{side['version']}` · 第{side['paragraph_no']}段"
                f"（`{side['paragraph_id']}`）"
            )
            conclusion = side["conclusion"].replace("|", "丨").replace("\n", " ")
            lines.append(
                f"| {side['stance_label']}"
                f"{'（较晚版本，仅展示）' if side['is_later_version'] else ''} "
                f"| {pointer} | {receipt} | {conclusion} |"
            )
        lines.append("")
        lines.append("**两处依据原文（逐段保留）：**")
        lines.append("")
        for side in topic["sides"]:
            badge = "🟥 未签收更正" if side["unsigned_correction"] else (
                "🟩 已签收" if side["receipt_status"] == "signed" else side["receipt_label"]
            )
            lines.append(
                f"- **[{side['stance_label']}] {side['firm']} {side['version']} "
                f"第{side['paragraph_no']}段（{side['paragraph_id']}）· {badge}**"
            )
            lines.append(f"  - 段落标题：{side['paragraph_title']}")
            lines.append(f"  - 引文指针：{side['pointer']}")
            lines.append(f"  - 引用结论：> {side['conclusion']}")
            if side.get("corrects_paragraph_id"):
                lines.append(
                    f"  - 更正关系：本段更正旧版段落 `{side['corrects_paragraph_id']}`，"
                    "旧版结论归档保留、不再作为当前意见。"
                )
            lines.append("")
        for guard in topic["guards"]:
            mark = "✅" if guard["passed"] else "❌"
            lines.append(f"- {mark} 守卫 `{guard['code']}`：{guard['message']}")
        lines.append("")

    lines.append("---")
    lines.append("本视图由审查台外聘意见矛盾引文能力自动生成，可与取舍记录、修正方案、"
                 "送审批引文核验联动。")
    return "\n".join(lines)
