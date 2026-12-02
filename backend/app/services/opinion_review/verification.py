"""送审批引文核验：送审包中的每条引文都必须能解析回明确版本与原段落，

且已采纳方案只允许消费“已确认取舍 + 已签收有效文稿”的依据；
保留的引用结论必须与原段落结论逐字一致。
"""
from __future__ import annotations

from typing import Any

from app.services.opinion_review.corpus import (
    CitationError,
    resolve_citation,
)
from app.services.opinion_review.contradiction import sha256_text


def _check(code: str, label: str, passed: bool, detail: str = "") -> dict[str, Any]:
    return {"code": code, "label": label, "passed": bool(passed), "detail": detail}


def verify_submission(
    submission: dict[str, Any],
    *,
    record: dict[str, Any],
    receipt_rows: list[dict[str, Any]],
    verified_at: str,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    manifest = submission.get("citation_manifest", [])
    proposals = submission.get("proposals", [])

    # 1) 送审包至少包含一条可核验引文。
    checks.append(
        _check(
            "MANIFEST_NOT_EMPTY",
            "送审包包含引文清单",
            len(manifest) > 0,
            f"引文 {len(manifest)} 条",
        )
    )

    receipt_by_report = {row.get("report_id"): row for row in receipt_rows}
    resolved_cache: dict[str, dict[str, Any]] = {}

    # 2) 每条引文可解析、版本与段落编号显式且与语料一致。
    unresolved: list[str] = []
    version_missing: list[str] = []
    for item in manifest:
        ref = item.get("ref", "")
        try:
            resolved = resolve_citation(ref)
            resolved_cache[ref] = resolved
            if not resolved.get("version") or not resolved.get("paragraph_id"):
                version_missing.append(ref)
            # 若清单携带了结论哈希，核验结论未被篡改/错配。
            expected_hash = item.get("conclusion_sha256")
            if expected_hash and expected_hash != sha256_text(resolved["conclusion"]):
                unresolved.append(f"{ref}（结论哈希不一致）")
        except CitationError as exc:
            unresolved.append(f"{ref}（{exc}）")
    checks.append(
        _check(
            "CITATION_RESOLVES_TO_VERSION_AND_PARAGRAPH",
            "引文指向明确文稿版本和原段落",
            not unresolved and not version_missing,
            "；".join(unresolved + version_missing) or f"{len(manifest)} 条引文全部可解析",
        )
    )

    # 3) 保留的实际引用结论与原段落逐字一致。
    conclusion_mismatch: list[str] = []
    for proposal in proposals:
        retained = proposal.get("retained_conclusion", "")
        primary_ref = proposal.get("primary_citation")
        if not retained:
            conclusion_mismatch.append(f"{proposal.get('proposal_id')} 缺少保留结论")
            continue
        try:
            source = resolve_citation(primary_ref)
            if retained != source["conclusion"]:
                conclusion_mismatch.append(primary_ref)
            if proposal.get("conclusion_sha256") != sha256_text(retained):
                conclusion_mismatch.append(f"{primary_ref}（哈希不符）")
        except CitationError:
            conclusion_mismatch.append(f"{primary_ref}（主引文不可解析）")
    checks.append(
        _check(
            "RETAINED_CONCLUSION_MATCHES_SOURCE_PARAGRAPH",
            "已送审建议保留实际引用结论（与原段落逐字一致）",
            not conclusion_mismatch,
            "；".join(conclusion_mismatch) or "全部保留结论与原段落一致",
        )
    )

    # 4) 取舍记录门禁：方案对应论点必须是 confirmed，且主引文等于取舍选定依据。
    selection_problems: list[str] = []
    items_by_id = {item["argument_id"]: item for item in record.get("items", [])}
    for proposal in proposals:
        argument_id = proposal["argument_id"]
        item = items_by_id.get(argument_id)
        if item is None:
            selection_problems.append(f"{argument_id} 不在取舍记录中")
            continue
        if item.get("status") != "confirmed":
            selection_problems.append(f"{argument_id} 取舍状态为 {item.get('status')}")
        if item.get("chosen_citation") != proposal.get("primary_citation"):
            selection_problems.append(f"{argument_id} 主引文与取舍选定依据不一致")
    checks.append(
        _check(
            "PROPOSAL_CONSUMES_CONFIRMED_SELECTION",
            "修正建议只消费获确认的取舍论点",
            not selection_problems and len(proposals) >= 1,
            "；".join(selection_problems) or f"{len(proposals)} 个方案均来自已确认论点",
        )
    )

    # 5) 已采纳依据的签收门禁：报告类引文必须来自已签收且未被替代的文稿；
    #    未签收更正绝不能作为已确认依据进入送审包。
    gate_problems: list[str] = []
    unsigned_refs: list[str] = []
    for item in manifest:
        ref = item.get("ref", "")
        resolved = resolved_cache.get(ref)
        if resolved is None:
            continue
        if resolved["kind"] == "external_report_paragraph":
            ledger_row = receipt_by_report.get(resolved["report_id"])
            status = ledger_row.get("receipt_status") if ledger_row else None
            if status != "signed":
                gate_problems.append(f"{ref} 签收状态={status}")
                if status == "unsigned":
                    unsigned_refs.append(ref)
            if resolved.get("report_status") not in ("active", "active_correction"):
                gate_problems.append(f"{ref} 文稿状态={resolved.get('report_status')}")
    checks.append(
        _check(
            "ADOPTED_BASIS_SOURCE_SIGNED_AND_ACTIVE",
            "已采纳依据来自已签收的有效文稿",
            not gate_problems,
            "；".join(gate_problems) or "全部报告依据均已签收且为当前有效版本",
        )
    )
    checks.append(
        _check(
            "NO_UNSIGNED_CORRECTION_AS_CONFIRMED_BASIS",
            "未签收更正未被标作已确认依据",
            not unsigned_refs,
            "发现未签收更正引文：" + "、".join(unsigned_refs) if unsigned_refs else "送审包不含未签收更正引文",
        )
    )

    # 6) 改写文本落实了引用结论中的关键请求（金额/条款锚点）。
    anchor_problems: list[str] = []
    for proposal in proposals:
        rewrite = proposal.get("rewrite_text", "")
        for anchor in proposal.get("rewrite_anchors", []):
            if anchor not in rewrite:
                anchor_problems.append(f"{proposal['proposal_id']} 缺少锚点 {anchor}")
    checks.append(
        _check(
            "REWRITE_CARRIES_CITED_HOLDING",
            "赔偿改写落实引用结论的关键请求与条款",
            not anchor_problems,
            "；".join(anchor_problems) or "改写包含全部关键锚点",
        )
    )

    ok = all(check["passed"] for check in checks)
    return {
        "ok": ok,
        "verified_at": verified_at,
        "submission_id": submission.get("id"),
        "submission_code": submission.get("登记编号"),
        "passed_count": sum(1 for c in checks if c["passed"]),
        "failed_count": sum(1 for c in checks if not c["passed"]),
        "checks": checks,
    }
