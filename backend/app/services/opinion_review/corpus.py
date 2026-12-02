"""外聘意见矛盾引文复核 —— 权威场景语料（不可变文稿层）。

本模块只描述“文稿与段落”的客观内容：

* :data:`REVIEW` 一次外聘复核（解除 + 赔偿两个论点）；
* :data:`CONTRACT_CLAUSES` 被引用的合同条款原文；
* :data:`REPORTS` 两家律所的报告版本，其中正源所 V2.0-C1 是“更正版”，
  与明衡所 V1.0 一并送复核，T0 时刻尚未签收；
* :data:`INTERNAL_ARTIFACTS` 赔偿论点核定单与证据包；
* :data:`TARGET_DRAFT` 待修正的索赔函送审稿。

签收状态属于“运行台账”（store 的 ``opinion_receipt`` 模块），不在此处改写；
本语料中的 ``receipt`` 仅作为初始/文档说明。引文指针一律由
``report_id + version + paragraph_id`` 三元组定位到明确文稿版本与原段落。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

REVIEW: dict[str, Any] = {
    "review_id": "RV-2026-1128",
    "title": "星河产线设备采购合同外聘意见复核",
    "contract_id": "CT-XH-2026-017",
    "contract_name": "星河产线设备采购合同",
    "contract_version": "v1.2",
    "t0_at": "2026-12-02T09:10:00+08:00",
    "operator": "周明",
    "review_owner": "陈静",
    # 两份“意见”一起送复核的当前有效版本（矛盾视图的两版输入）。
    "opinion_report_ids": [
        "RPT-MH-20261120-V1",
        "RPT-ZY-20261128-V2CORR",
    ],
    "arguments": [
        {"argument_id": "ARG-TERM", "name": "解除方案", "topic_id": "TERM-82"},
        {"argument_id": "ARG-COMP", "name": "赔偿论点", "topic_id": "COMP-113"},
    ],
}

CONTRACT_CLAUSES: dict[str, dict[str, str]] = {
    "8.1": {
        "title": "催告与补救",
        "text": (
            "卖方迟延交付设备或者交付的设备不符合约定的，买方应当先向卖方发出书面催告；"
            "卖方在收到书面催告之日起十五日内完成补救并交付合格设备的，合同继续履行。"
            "补救期届满卖方仍未履行的，买方有权依据本合同第8.2条解除合同。"
        ),
    },
    "8.2": {
        "title": "解除权",
        "text": (
            "卖方逾期交付超过三十日，或者经买方书面催告后在第8.1条约定的补救期内仍未交付"
            "合格设备的，买方有权向卖方发出书面解除通知，解除全部或者相应部分合同，"
            "并要求卖方赔偿由此造成的损失。"
        ),
    },
    "11.3": {
        "title": "逾期交付赔偿",
        "text": (
            "卖方逾期交付设备的，每逾期一日，应当按照合同总价人民币3,000,000元的0.5‰"
            "向买方支付违约金。约定的违约金低于买方实际损失的，买方有权就差额部分请求赔偿。"
        ),
    },
}

LAWS: dict[str, dict[str, str]] = {
    "LAW-CIVIL-562-2": {
        "title": "《中华人民共和国民法典》第五百六十二条第二款",
        "text": "当事人可以约定一方解除合同的事由。解除合同的事由发生时，解除权人可以解除合同。",
    },
    "LAW-CIVIL-585-2": {
        "title": "《中华人民共和国民法典》第五百八十五条第二款",
        "text": (
            "约定的违约金低于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求"
            "予以增加；约定的违约金过分高于造成的损失的，可以根据当事人的请求予以适当减少。"
        ),
    },
}

REPORTS: list[dict[str, Any]] = [
    {
        "report_id": "RPT-MH-20261120-V1",
        "doc_number": "MH-LEGAL-2026-017",
        "firm": "明衡律师事务所",
        "report_title": "关于《星河产线设备采购合同》争议事项的法律意见书",
        "version": "V1.0",
        "version_kind": "原版意见",
        "issued_at": "2026-11-20",
        "sequence": 1,
        "status": "active",
        "correction_of": None,
        "correction_note": None,
        "receipt": {
            "receipt_status": "signed",
            "signed_by": "周明",
            "signed_at": "2026-11-21T10:15:00+08:00",
        },
        "paragraphs": [
            {
                "paragraph_id": "MH-P3-1",
                "section": "第三部分 合同解除方案",
                "paragraph_no": "3.1",
                "topic_id": "TERM-82",
                "topic_title": "同一合同条款：第8.1条催告补救 / 第8.2条解除权",
                "clause_refs": ["8.2", "8.1"],
                "law_refs": ["LAW-CIVIL-562-2"],
                "stance_code": "terminate_now",
                "stance_family": "terminate",
                "stance_label": "主张立即解除",
                "title": "解除条件已成就，可径行发出解除通知",
                "conclusion": (
                    "截至本意见出具之日（2026年11月20日），卖方逾期交付已达36日，"
                    "超过合同第8.2条约定的30日门槛，买方依第8.2条享有的约定解除权已成就，"
                    "无须再行催告；建议立即向卖方发出《解除合同通知书》解除合同，"
                    "并同步主张损失赔偿。"
                ),
            },
            {
                "paragraph_id": "MH-P4-1",
                "section": "第四部分 赔偿论点",
                "paragraph_no": "4.1",
                "topic_id": "COMP-113",
                "topic_title": "同一合同条款：第11.3条 逾期交付赔偿",
                "clause_refs": ["11.3"],
                "law_refs": ["LAW-CIVIL-585-2"],
                "stance_code": "claim_actual_loss",
                "stance_family": "claim_loss",
                "stance_label": "主张按实际损失调高赔偿",
                "title": "违约金低于实际损失，应按386,000元主张赔偿",
                "conclusion": (
                    "按合同第11.3条以合同总价3,000,000元、日0.5‰计算，"
                    "2026年10月16日至2026年11月20日逾期36日的违约金暂计为54,000元；"
                    "买方因替代采购产生价差损失312,000元、额外仓储及人工费用74,000元，"
                    "实际损失合计386,000元，高于约定违约金。依《民法典》第五百八十五条第二款，"
                    "建议请求将赔偿额调整至实际损失386,000元，"
                    "并附替代采购合同、价差发票及仓储费用凭证。"
                ),
                "amounts": {
                    "contract_total": 3000000,
                    "daily_rate": 0.0005,
                    "delay_days": 36,
                    "liquidated_damages": 54000,
                    "cover_price_diff": 312000,
                    "storage_labor": 74000,
                    "actual_loss": 386000,
                    "claimed_amount": 386000,
                },
            },
        ],
    },
    {
        "report_id": "RPT-ZY-20261128-V2CORR",
        "doc_number": "ZY-LEGAL-2026-031-C1",
        "firm": "正源律师事务所",
        "report_title": "关于《星河产线设备采购合同》争议事项的法律意见书（更正版）",
        "version": "V2.0-C1",
        "version_kind": "更正版（更正解除方案）",
        "issued_at": "2026-11-28",
        "sequence": 2,
        "status": "active_correction",
        "correction_of": "RPT-ZY-20261125-V1",
        "correction_note": (
            "本更正版替换本所2026年11月25日V1.0意见第3.1段解除方案：经复核合同第8.1条"
            "催告补救前置程序及催告送达情况，将“可立即解除”更正为“应先书面催告、"
            "给予15日补救期，暂不解除”；第四部分赔偿论点结论维持不变。"
        ),
        "receipt": {
            "receipt_status": "unsigned",
            "signed_by": None,
            "signed_at": None,
        },
        "paragraphs": [
            {
                "paragraph_id": "ZY-C1-P3-2",
                "section": "第三部分 合同解除方案（更正后）",
                "paragraph_no": "3.2",
                "topic_id": "TERM-82",
                "topic_title": "同一合同条款：第8.1条催告补救 / 第8.2条解除权",
                "clause_refs": ["8.1", "8.2"],
                "law_refs": ["LAW-CIVIL-562-2"],
                "stance_code": "cure_first",
                "stance_family": "cure",
                "stance_label": "主张先催告补救、暂不解除",
                "title": "催告补救是解除前置程序，解除条件尚未成就",
                "corrects_paragraph_id": "ZY-V1-P3-1",
                "conclusion": (
                    "合同第8.1条约定的书面催告与15日补救期是第8.2条解除权行使的前置程序；"
                    "经核查买方尚未向卖方发出书面催告，补救期亦未起算届满，"
                    "故第8.2条的解除条件尚未成就。若在催告及补救期届满前径行发出解除通知，"
                    "存在被认定为违法解除并承担赔偿责任的风险。本段更正本所V1.0第3.1段"
                    "“可立即解除”的意见，建议先发送《催告函》并给予15日补救期，"
                    "期满仍未交付合格设备的，再依第8.2条解除。"
                ),
            },
            {
                "paragraph_id": "ZY-C1-P4-2",
                "section": "第四部分 赔偿论点",
                "paragraph_no": "4.2",
                "topic_id": "COMP-113",
                "topic_title": "同一合同条款：第11.3条 逾期交付赔偿",
                "clause_refs": ["11.3"],
                "law_refs": ["LAW-CIVIL-585-2"],
                "stance_code": "claim_actual_loss",
                "stance_family": "claim_loss",
                "stance_label": "主张按实际损失调高赔偿",
                "title": "赔偿论点不受更正影响，仍按实际损失386,000元主张",
                "conclusion": (
                    "赔偿论点不受第三部分更正影响，维持本所原有结论：按第11.3条计算，"
                    "截至2026年11月28日逾期43日的违约金暂计64,500元"
                    "（3,000,000元×0.5‰×43日）；买方实际损失386,000元"
                    "（替代采购价差312,000元＋额外仓储及人工74,000元）高于约定违约金，"
                    "依《民法典》第五百八十五条第二款，应按实际损失386,000元主张赔偿；"
                    "该结论与明衡律师事务所V1.0第4.1段一致。"
                ),
                "amounts": {
                    "contract_total": 3000000,
                    "daily_rate": 0.0005,
                    "delay_days": 43,
                    "liquidated_damages": 64500,
                    "cover_price_diff": 312000,
                    "storage_labor": 74000,
                    "actual_loss": 386000,
                    "claimed_amount": 386000,
                },
            },
        ],
    },
    {
        # 更正所替代的旧版报告：保留在语料中用于更正链路与旧件追溯，
        # 不属于“一并送复核的两份意见”，不进入矛盾视图的当前对拍集合。
        "report_id": "RPT-ZY-20261125-V1",
        "doc_number": "ZY-LEGAL-2026-031",
        "firm": "正源律师事务所",
        "report_title": "关于《星河产线设备采购合同》争议事项的法律意见书",
        "version": "V1.0",
        "version_kind": "原版（已被 V2.0-C1 更正替代，归档留痕）",
        "issued_at": "2026-11-25",
        "sequence": 1,
        "status": "superseded",
        "correction_of": None,
        "superseded_by": "RPT-ZY-20261128-V2CORR",
        "correction_note": "第3.1段解除意见已被更正版第3.2段替代；赔偿部分未更正。",
        "receipt": {
            "receipt_status": "superseded",
            "signed_by": "周明",
            "signed_at": "2026-11-26T09:30:00+08:00",
        },
        "paragraphs": [
            {
                "paragraph_id": "ZY-V1-P3-1",
                "section": "第三部分 合同解除方案",
                "paragraph_no": "3.1",
                "topic_id": "TERM-82",
                "topic_title": "同一合同条款：第8.1条催告补救 / 第8.2条解除权",
                "clause_refs": ["8.2"],
                "law_refs": ["LAW-CIVIL-562-2"],
                "stance_code": "terminate_now",
                "stance_family": "terminate",
                "stance_label": "主张立即解除（已被更正）",
                "title": "可立即解除（旧版结论，已被更正替代）",
                "conclusion": (
                    "卖方逾期交付超过30日，买方有权依第8.2条立即解除合同。"
                    "【该结论已被正源所更正版V2.0-C1第3.2段更正为“先催告补救、暂不解除”。】"
                ),
                "superseded_by_paragraph": "ZY-C1-P3-2",
            },
            {
                "paragraph_id": "ZY-V1-P4-1",
                "section": "第四部分 赔偿论点",
                "paragraph_no": "4.1",
                "topic_id": "COMP-113",
                "topic_title": "同一合同条款：第11.3条 逾期交付赔偿",
                "clause_refs": ["11.3"],
                "law_refs": ["LAW-CIVIL-585-2"],
                "stance_code": "claim_actual_loss",
                "stance_family": "claim_loss",
                "stance_label": "主张按实际损失调高赔偿",
                "title": "按实际损失386,000元主张赔偿",
                "conclusion": (
                    "逾期违约金暂计63,000元（42日），低于实际损失386,000元，"
                    "建议依《民法典》第五百八十五条第二款按实际损失386,000元主张。"
                ),
            },
        ],
    },
]

INTERNAL_ARTIFACTS: list[dict[str, Any]] = [
    {
        "artifact_id": "AUD-COMP-20261130",
        "kind": "赔偿论点核定单",
        "title": "赔偿论点核定单（ARG-COMP）",
        "status": "核定通过",
        "approver": "陈静",
        "at": "2026-11-30T16:20:00+08:00",
        "basis_refs": [
            "RPT-MH-20261120-V1#MH-P4-1",
            "CT-XH-2026-017#11.3",
            "EV-20261128",
        ],
        "note": (
            "赔偿计算口径与损失证据齐备，核定按实际损失386,000元主张；"
            "核定依据为已签收的明衡V1.0第4.1段、合同第11.3条及损失证据包。"
            "正源更正版第4.2段结论一致，仅作印证，不作为本核定的依据。"
        ),
    },
    {
        "artifact_id": "EV-20261128",
        "kind": "损失证据包",
        "title": "替代采购合同、价差发票与仓储费用凭证包",
        "status": "已核验",
        "approver": "周明",
        "at": "2026-11-28T18:00:00+08:00",
        "note": "价差损失312,000元、仓储及人工74,000元凭证齐全。",
    },
]

TARGET_DRAFT: dict[str, Any] = {
    "draft_id": "DRAFT-CLAIM-01",
    "title": "《致星河设备制造有限公司索赔函》（送审稿）",
    "version": "draft-v0.3",
    "sections": [
        {
            "section_id": "SEC-TERM",
            "argument_id": "ARG-TERM",
            "title": "一、解除合同",
            "original_text": (
                "贵司逾期交货已构成根本违约，我方现决定立即解除"
                "《星河产线设备采购合同》，并要求贵司赔偿全部损失。"
            ),
        },
        {
            "section_id": "SEC-COMP",
            "argument_id": "ARG-COMP",
            "title": "二、赔偿请求",
            "original_text": (
                "贵司应按《星河产线设备采购合同》第11.3条约定，"
                "向我方支付逾期交付违约金人民币54,000元。"
            ),
        },
    ],
}


# ---------------------------------------------------------------------------
# 索引与引文解析
# ---------------------------------------------------------------------------

REPORTS_BY_ID: dict[str, dict[str, Any]] = {r["report_id"]: r for r in REPORTS}

PARAGRAPH_INDEX: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
for _report in REPORTS:
    for _para in _report["paragraphs"]:
        PARAGRAPH_INDEX[f"{_report['report_id']}#{_para['paragraph_id']}"] = (
            _report,
            _para,
        )

ARTIFACTS_BY_ID: dict[str, dict[str, Any]] = {
    item["artifact_id"]: item for item in INTERNAL_ARTIFACTS
}


class CitationError(KeyError):
    """引文三元组无法解析到明确文稿版本与原段落。"""


def split_ref(ref: str) -> tuple[str, str | None]:
    """把 ``report_id#paragraph_id`` 拆成两段；合同/证据等无段落引用返回 None。"""
    if "#" in ref:
        report_id, paragraph_id = ref.split("#", 1)
        return report_id, paragraph_id
    return ref, None


def resolve_citation(ref: str) -> dict[str, Any]:
    """把引文引用解析为带明确版本与原段落的完整引文对象。

    支持三类依据：外聘报告段落（``RPT...#P...``）、合同条款
    （``CT-XH-2026-017#8.2``）、内部核定/证据（``AUD-...`` / ``EV-...``）。
    """
    report_id, paragraph_id = split_ref(ref)

    if report_id in REPORTS_BY_ID and paragraph_id is not None:
        key = f"{report_id}#{paragraph_id}"
        if key not in PARAGRAPH_INDEX:
            raise CitationError(f"引文段落不存在：{ref}")
        report, para = PARAGRAPH_INDEX[key]
        if not report.get("version"):
            raise CitationError(f"引文缺少明确文稿版本：{ref}")
        return {
            "kind": "external_report_paragraph",
            "ref": ref,
            "report_id": report["report_id"],
            "version": report["version"],
            "version_kind": report.get("version_kind", ""),
            "firm": report["firm"],
            "report_title": report["report_title"],
            "doc_number": report.get("doc_number", ""),
            "issued_at": report["issued_at"],
            "report_status": report.get("status", "active"),
            "paragraph_id": para["paragraph_id"],
            "paragraph_no": para.get("paragraph_no", ""),
            "section": para.get("section", ""),
            "topic_id": para.get("topic_id"),
            "stance_code": para.get("stance_code"),
            "stance_family": para.get("stance_family"),
            "stance_label": para.get("stance_label"),
            "paragraph_title": para.get("title", ""),
            "conclusion": para["conclusion"],
            "pointer": render_pointer(ref),
        }

    if report_id == REVIEW["contract_id"] and paragraph_id in CONTRACT_CLAUSES:
        clause = CONTRACT_CLAUSES[paragraph_id]
        return {
            "kind": "contract_clause",
            "ref": ref,
            "contract_id": REVIEW["contract_id"],
            "contract_version": REVIEW["contract_version"],
            "clause_id": paragraph_id,
            "paragraph_id": paragraph_id,
            "version": REVIEW["contract_version"],
            "paragraph_title": clause["title"],
            "conclusion": clause["text"],
            "pointer": (
                f"《{REVIEW['contract_name']}》{REVIEW['contract_version']}"
                f" · 第{paragraph_id}条 {clause['title']}"
            ),
        }

    if report_id in LAWS:
        law = LAWS[report_id]
        return {
            "kind": "statute",
            "ref": ref,
            "law_id": report_id,
            "version": "现行有效",
            "paragraph_id": report_id,
            "paragraph_title": law["title"],
            "conclusion": law["text"],
            "pointer": law["title"],
        }

    if report_id in ARTIFACTS_BY_ID:
        artifact = ARTIFACTS_BY_ID[report_id]
        return {
            "kind": "internal_artifact",
            "ref": ref,
            "artifact_id": artifact["artifact_id"],
            "version": artifact["at"][:10],
            "paragraph_id": artifact["artifact_id"],
            "paragraph_title": artifact["title"],
            "conclusion": artifact.get("note", ""),
            "artifact_status": artifact["status"],
            "pointer": f"{artifact['title']}（{artifact['artifact_id']}，{artifact['at'][:10]}）",
        }

    raise CitationError(f"无法解析引文依据：{ref}")


def book_title(title: str) -> str:
    """把含嵌套书名号的文稿标题规范化为外层《》、内层〈〉。"""
    inner = title.replace("《", "〈").replace("》", "〉")
    return f"《{inner}》"


def render_pointer(ref: str) -> str:
    """生成人类可读、可核验的引文指针：律所+文稿+明确版本+原段落编号。"""
    report_id, paragraph_id = split_ref(ref)
    if report_id in REPORTS_BY_ID and paragraph_id:
        report, para = PARAGRAPH_INDEX[f"{report_id}#{paragraph_id}"]
        return (
            f"{report['firm']}{book_title(report['report_title'])}"
            f"（编号 {report.get('doc_number', report['report_id'])}，"
            f"版本 {report['version']}，{report['issued_at']} 出具）"
            f" · {para.get('section', '')} 第{para.get('paragraph_no', '')}段"
            f"（原段落编号 {para['paragraph_id']}）"
        )
    return resolve_citation(ref)["pointer"]


def receipt_status_for(report: dict[str, Any], receipt_rows: list[dict[str, Any]] | None) -> dict[str, Any]:
    """以签收台账（可变更）为准，返回某报告当前签收状态。"""
    if receipt_rows:
        for row in receipt_rows:
            if row.get("report_id") == report["report_id"]:
                return {
                    "receipt_status": row.get("receipt_status", report["receipt"]["receipt_status"]),
                    "signed_by": row.get("signed_by"),
                    "signed_at": row.get("signed_at"),
                    "ledger_id": row.get("id"),
                }
    return deepcopy(report["receipt"])


def all_topic_ids() -> list[str]:
    seen: list[str] = []
    for report_id in REVIEW["opinion_report_ids"]:
        for para in REPORTS_BY_ID[report_id]["paragraphs"]:
            if para["topic_id"] not in seen:
                seen.append(para["topic_id"])
    return seen
