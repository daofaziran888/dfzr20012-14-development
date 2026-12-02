"""外聘意见矛盾引文复核专用接口。

通用资源路由 ``/api/{module}`` 只服务固定表格模块；本路由提供
矛盾引文视图、取舍记录/快照、方案生成与采纳、更正签收、送审批核验。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.opinion_review.ledger import LedgerError
from app.services.opinion_review.service import opinion_review_service

router = APIRouter(prefix="/api/opinion-review", tags=["外聘矛盾引文复核"])


class AdoptPayload(BaseModel):
    actor: str = "周明"
    adopted_at: str | None = None


class AdoptArgumentPayload(BaseModel):
    argument_id: str = Field(..., description="ARG-TERM / ARG-COMP")
    actor: str = "周明"


class SignPayload(BaseModel):
    signed_by: str = "周明"
    signed_at: str | None = None


@router.get("/scenario")
def scenario_overview() -> dict[str, Any]:
    """场景总览：复核、合同条款、两版报告段落、取舍记录与送审包。"""
    return opinion_review_service.scenario_overview()


@router.get("/contradiction-view")
def contradiction_view(
    review_id: str | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """生成矛盾引文视图（JSON 含渲染好的 Markdown）。"""
    view = opinion_review_service.get_view(
        review_id=review_id, generated_at=generated_at
    )
    from app.services.opinion_review.contradiction import render_markdown

    return {"view": view, "markdown": render_markdown(view)}


@router.get("/records/{record_id}")
def get_record(record_id: str) -> dict[str, Any]:
    try:
        return opinion_review_service.get_record(record_id)
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/records/{record_id}/snapshots/{round_name}")
def get_snapshot(record_id: str, round_name: str) -> dict[str, Any]:
    try:
        return opinion_review_service.get_snapshot(round_name, record_id)
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/records/{record_id}/generate")
def generate_proposals(record_id: str, payload: AdoptPayload | None = None) -> dict[str, Any]:
    """从取舍记录生成方案集（不落库）：可采纳方案 + 阻断论点。"""
    generated_at = payload.adopted_at if payload else None
    try:
        return opinion_review_service.generate(record_id, generated_at=generated_at)
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/records/{record_id}/adopt")
def adopt_proposals(record_id: str, payload: AdoptPayload) -> dict[str, Any]:
    """采纳：仅已确认论点写入修正建议，自动建审批节点与送审包并核验引文。"""
    try:
        return opinion_review_service.adopt(
            record_id, actor=payload.actor, adopted_at=payload.adopted_at
        )
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/records/{record_id}/adopt-argument")
def adopt_argument(record_id: str, payload: AdoptArgumentPayload) -> dict[str, Any]:
    """对单个论点的显式采纳尝试（未确认/矛盾未决返回 ok=False 与阻断码）。"""
    try:
        return opinion_review_service.adopt_argument(
            payload.argument_id, record_id, actor=payload.actor
        )
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/reports/{report_id}/sign")
def sign_report(report_id: str, payload: SignPayload) -> dict[str, Any]:
    """签收更正版意见，追加 T1 快照并重算视图状态。"""
    try:
        return opinion_review_service.sign_report(
            report_id, signed_by=payload.signed_by, signed_at=payload.signed_at
        )
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/submissions/{submission_id}/verify")
def verify_submission(submission_id: str) -> dict[str, Any]:
    """送审批时重新核验送审包中的全部引文。"""
    try:
        return opinion_review_service.verify_submission(submission_id)
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/records/{record_id}/basis-effect")
def basis_effect(record_id: str, signed_at: str | None = None) -> dict[str, Any]:
    """比对更正签收前后赔偿办理依据的生效变化。"""
    try:
        return opinion_review_service.compare_basis_effect(signed_at=signed_at)
    except LedgerError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
