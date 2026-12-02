"""意见取舍记录台账：记录每个论点的候选依据、取舍结论、原因与当时可用资料。

状态全部落在既有 SQLite 仓库的三个模块行里：

* ``opinion_selection`` —— 本次复核的取舍记录（含事件流与 T0/T1 快照）；
* ``opinion_receipt``  —— 各报告版本的签收台账（未签收更正 → 已签收）；
* ``opinion_submission`` —— 采纳后形成的送审包与引文核验结果。

快照只追加、不改写：更正签收后新增 T1 快照，T0 快照仍可查取舍原因与当时资料。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.store import store

SELECTION_MODULE = "opinion_selection"
RECEIPT_MODULE = "opinion_receipt"
SUBMISSION_MODULE = "opinion_submission"

RECORD_CODE = "SEL-RV-2026-1128-01"
CORRECTION_REPORT_ID = "RPT-ZY-20261128-V2CORR"
T0_ROUND = "T0-unsigned"
T1_ROUND = "T1-signed"


class LedgerError(ValueError):
    """台账状态不满足操作前提。"""


def get_record(record_id: str | None = None) -> dict[str, Any]:
    rows = store.rows(SELECTION_MODULE)
    if not rows:
        raise LedgerError("取舍记录尚未初始化")
    if record_id is None:
        return rows[0]
    for row in rows:
        if row.get("登记编号") == record_id or str(row.get("id")) == str(record_id):
            return row
    raise LedgerError(f"取舍记录不存在：{record_id}")


def get_receipt_rows() -> list[dict[str, Any]]:
    return list(store.rows(RECEIPT_MODULE))


def get_receipt(report_id: str) -> dict[str, Any] | None:
    return next(
        (row for row in store.rows(RECEIPT_MODULE) if row.get("report_id") == report_id),
        None,
    )


def get_submissions() -> list[dict[str, Any]]:
    return list(store.rows(SUBMISSION_MODULE))


def get_submission(submission_id: int | str) -> dict[str, Any]:
    for row in store.rows(SUBMISSION_MODULE):
        if str(row.get("id")) == str(submission_id) or row.get("登记编号") == submission_id:
            return row
    raise LedgerError(f"送审包不存在：{submission_id}")


def receipt_state_map(receipt_rows: list[dict[str, Any]] | None = None) -> dict[str, str]:
    rows = receipt_rows if receipt_rows is not None else get_receipt_rows()
    return {row["report_id"]: row.get("receipt_status", "unknown") for row in rows}


def make_snapshot(
    record: dict[str, Any],
    round_: str,
    at: str,
    label: str,
    *,
    trigger_event: str | None = None,
) -> dict[str, Any]:
    """生成一份不可变快照投影（深拷贝，后续台账变更不影响快照内容）。"""
    return {
        "round": round_,
        "at": at,
        "label": label,
        "trigger_event": trigger_event,
        "receipt_states": receipt_state_map(),
        "items": deepcopy(record.get("items", [])),
        "events": deepcopy(record.get("events", [])),
        "materials": [
            material
            for item in record.get("items", [])
            for material in item.get("materials_at_time", [])
        ],
    }


def append_event(record: dict[str, Any], event: dict[str, Any]) -> None:
    record.setdefault("events", []).append(event)
    record["updated_at"] = event["at"]


def sign_correction(
    *,
    signed_by: str,
    signed_at: str,
    report_id: str = CORRECTION_REPORT_ID,
) -> dict[str, Any]:
    """签收尚未签收的更正版意见。

    签收只改变“文稿收文状态”并留痕、追加 T1 快照；**不**自动替法务完成
    解除论点的取舍，也不把更正结论标记为已确认。
    """
    with store.edit(RECEIPT_MODULE):
        receipt_rows = store.rows(RECEIPT_MODULE)
        receipt = next(
            (row for row in receipt_rows if row.get("report_id") == report_id), None
        )
        if receipt is None:
            raise LedgerError(f"签收台账缺少报告：{report_id}")
        before = receipt.get("receipt_status")
        if before == "signed":
            return {"already_signed": True, "receipt": deepcopy(receipt), "before": before}
        if before != "unsigned":
            raise LedgerError(f"报告 {report_id} 当前状态 {before}，不可执行签收")
        receipt["receipt_status"] = "signed"
        receipt["signed_by"] = signed_by
        receipt["signed_at"] = signed_at
        receipt["status"] = "已确认"
        receipt["pending"] = False
        receipt["abnormal"] = False

    with store.edit(SELECTION_MODULE):
        record = get_record()
        append_event(
            record,
            {
                "at": signed_at,
                "type": "correction_signed",
                "actor": signed_by,
                "report_id": report_id,
                "detail": (
                    "正源律师事务所更正版 V2.0-C1 已签收（收文确认）；"
                    "签收不等于对解除方案作出取舍，ARG-TERM 仍为待取舍，"
                    "矛盾视图继续保留两处依据。"
                ),
            },
        )
        snapshot = make_snapshot(
            record,
            T1_ROUND,
            signed_at,
            "更正签收后的取舍记录快照（T0 快照原样保留）",
            trigger_event="correction_signed",
        )
        record.setdefault("snapshots", []).append(snapshot)
        record["phase"] = T1_ROUND

    return {
        "already_signed": False,
        "before": "unsigned",
        "after": "signed",
        "receipt": get_receipt(report_id),
        "snapshot_round": T1_ROUND,
    }


def get_snapshot(record_id: str | None, round_: str) -> dict[str, Any]:
    record = get_record(record_id)
    for snapshot in record.get("snapshots", []):
        if snapshot["round"] == round_:
            return snapshot
    raise LedgerError(f"快照不存在：{round_}")
