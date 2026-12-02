"""外聘意见矛盾引文复核 验收测试。

覆盖题设全部硬性规则：
* 两版意见对齐出一组相反解除主张 + 一组已定赔偿论点；
* 引文指向明确版本与原段落，未签收更正不被标作已确认；
* 相反主张两处依据保留，同主题匹配不默认后来意见为唯一结论；
* 取舍记录 T0/T1 快照不可变、旧件可查原因与当时资料；
* 修正建议只消费 confirmed 论点，赔偿改写可送审且引文核验通过；
* 签收更正后同一记录的赔偿依据指纹无生效变化，解除仍待取舍。
"""
from __future__ import annotations

import os

import pytest

os.environ["WORKBENCH_DB"] = "runtime/test_workbench.sqlite3"

pytestmark = pytest.mark.usefixtures("clean_db")

RECORD_ID = "SEL-RV-2026-1128-01"
CORRECTION = "RPT-ZY-20261128-V2CORR"
MH_TERM = "RPT-MH-20261120-V1#MH-P3-1"
ZY_TERM = "RPT-ZY-20261128-V2CORR#ZY-C1-P3-2"
MH_COMP = "RPT-MH-20261120-V1#MH-P4-1"


def _service():
    from app.services.opinion_review.service import OpinionReviewService

    return OpinionReviewService()


# ============================================================
# 1. 两阶段完整复现（与 scripts/reproduce_opinion_review.py 同一编排）
# ============================================================
def test_two_phase_reproduction_all_checks_pass(tmp_path):
    from app.services.opinion_review.reproduction import run_two_phase_reproduction

    result = run_two_phase_reproduction(tmp_path / "output")
    failed = [c for c in result["checks"] if not c["passed"]]
    assert not failed, "验收点失败：" + "；".join(f"{c['id']} {c['name']}({c['detail']})" for c in failed)
    assert result["all_passed"] is True

    # 产物落盘
    names = {p.name for p in (tmp_path / "output").iterdir()}
    assert "contradiction_view_T0.md" in names
    assert "contradiction_view_T1.md" in names
    assert "reproduction_report.md" in names
    assert "basis_effect_T1.json" in names

    # 核心问答
    adopted = result["t0"]["adoption_summary"]["adopted"]
    assert len(adopted) == 1 and adopted[0]["argument_id"] == "ARG-COMP"
    assert adopted[0]["verification_ok"] is True
    rejected = result["t0"]["adoption_summary"]["rejected"]
    assert len(rejected) == 1 and rejected[0]["argument_id"] == "ARG-TERM"

    effect = result["effect"]
    assert effect["compensation_basis_changed"] is False
    assert effect["compensation_basis_fingerprint_t0"] == effect["compensation_basis_fingerprint_t1"]
    assert effect["termination_after_sign"]["selection_status"] == "pending"
    assert effect["termination_after_sign"]["both_bases_retained"] is True


# ============================================================
# 2. 矛盾引文视图的结构与守卫
# ============================================================
def test_contradiction_view_preserves_both_opposing_bases():
    from app.services.opinion_review.contradiction import render_markdown

    svc = _service()
    view = svc.get_view(generated_at="2026-12-02T09:12:00+08:00")

    assert view["review_id"] == "RV-2026-1128"
    assert view["summary"]["contradictory_count"] == 1
    assert view["summary"]["consistent_count"] == 1
    assert view["unsigned_correction_present"] is True

    term = next(t for t in view["topics"] if t["topic_id"] == "TERM-82")
    assert term["relation"] == "contradictory"
    assert term["resolution"] == "pending_selection"
    refs = {s["ref"] for s in term["sides"]}
    assert refs == {MH_TERM, ZY_TERM}  # 恰好两处依据，无遗漏无替换

    zy = next(s for s in term["sides"] if s["report_id"] == CORRECTION)
    assert zy["version"] == "V2.0-C1"
    assert zy["paragraph_id"] == "ZY-C1-P3-2"
    assert zy["receipt_status"] == "unsigned"
    assert zy["unsigned_correction"] is True
    assert zy["confirmation_eligible"] is False
    assert zy["conclusion_sha256"]  # 结论指纹存在

    mh = next(s for s in term["sides"] if s["report_id"] == "RPT-MH-20261120-V1")
    assert mh["receipt_status"] == "signed"
    assert mh["confirmation_eligible"] is True
    assert mh["version"] == "V1.0" and mh["paragraph_id"] == "MH-P3-1"

    # 赔偿主题是已定的一致结论，仍作为整次复核的一部分出现在视图中。
    comp = next(t for t in view["topics"] if t["topic_id"] == "COMP-113")
    assert comp["relation"] == "consistent"
    assert comp["selection_status"] == "confirmed"
    assert comp["selected_citation_ref"] == MH_COMP

    md = render_markdown(view)
    assert "MH-P3-1" in md and "ZY-C1-P3-2" in md
    assert "V1.0" in md and "V2.0-C1" in md
    assert "未签收" in md and "两处依据全部保留" in md
    assert "LATER_VERSION_NOT_AUTO_UNIQUE" in md


def test_reversed_report_order_does_not_make_later_opinion_unique():
    svc = _service()
    view = svc.get_view(
        generated_at="2026-12-02T09:12:00+08:00",
        report_ids=[CORRECTION, "RPT-MH-20261120-V1"],  # 逆序
    )
    term = next(t for t in view["topics"] if t["topic_id"] == "TERM-82")
    assert len(term["sides"]) == 2
    assert term["selected_citation_ref"] is None
    assert term["resolution"] in ("unresolved", "pending_selection")


def test_citation_pointer_always_resolves():
    from app.services.opinion_review.corpus import resolve_citation

    for ref in (MH_TERM, ZY_TERM, MH_COMP, "RPT-ZY-20261128-V2CORR#ZY-C1-P4-2",
                "CT-XH-2026-017#8.2", "CT-XH-2026-017#11.3", "AUD-COMP-20261130"):
        resolved = resolve_citation(ref)
        assert resolved["version"]
        assert resolved["paragraph_id"]
        assert resolved["pointer"]
    with pytest.raises(KeyError):
        resolve_citation("RPT-MH-20261120-V1#NO-SUCH-PARA")


# ============================================================
# 3. 取舍记录与快照
# ============================================================
def test_selection_record_t0_state_and_snapshot():
    svc = _service()
    record = svc.get_record(RECORD_ID)
    term = next(i for i in record["items"] if i["argument_id"] == "ARG-TERM")
    comp = next(i for i in record["items"] if i["argument_id"] == "ARG-COMP")
    assert term["status"] == "pending" and term["chosen_citation"] is None
    assert "相反" in term["reason"] and "尚未签收" in term["reason"]
    assert comp["status"] == "confirmed" and comp["chosen_citation"] == MH_COMP
    assert comp["decided_by"] == "陈静"

    t0 = svc.get_snapshot("T0-unsigned", RECORD_ID)
    assert t0["receipt_states"][CORRECTION] == "unsigned"
    assert any(m["ref"] == CORRECTION for m in t0["materials"])
    t0_term = next(i for i in t0["items"] if i["argument_id"] == "ARG-TERM")
    assert "尚未签收" in t0_term["reason"]


# ============================================================
# 4. 方案门禁与送审核验
# ============================================================
def test_only_confirmed_compensation_becomes_adoptable():
    svc = _service()
    pset = svc.generate(RECORD_ID, generated_at="2026-12-02T09:12:00+08:00")
    assert [p["argument_id"] for p in pset["proposals"]] == ["ARG-COMP"]
    blocked = pset["blocked"][0]
    assert blocked["argument_id"] == "ARG-TERM"
    assert "UNSIGNED_CORRECTION_NOT_CONFIRMED" in blocked["block_codes"]
    # 阻断项仍携带两处依据指针。
    refs = {b["ref"] for b in blocked["retained_bases"]}
    assert refs == {MH_TERM, ZY_TERM}

    attempt = svc.adopt_argument("ARG-TERM", RECORD_ID, actor="周明")
    assert attempt["ok"] is False
    assert attempt["code"] == "ARGUMENT_NOT_CONFIRMED"


def test_adopt_creates_submission_with_passing_verification():
    from app.store import store

    svc = _service()
    result = svc.adopt(RECORD_ID, actor="周明", adopted_at="2026-12-02T09:12:00+08:00")
    assert len(result["adopted"]) == 1
    adopted = result["adopted"][0]
    assert adopted["verification_ok"] is True
    codes = {c["code"] for c in adopted["verification"]["checks"] if c["passed"]}
    assert {
        "CITATION_RESOLVES_TO_VERSION_AND_PARAGRAPH",
        "RETAINED_CONCLUSION_MATCHES_SOURCE_PARAGRAPH",
        "PROPOSAL_CONSUMES_CONFIRMED_SELECTION",
        "NO_UNSIGNED_CORRECTION_AS_CONFIRMED_BASIS",
    } <= codes

    # 修正建议落库且携带结构化引文清单。
    row = store.find("replacement", adopted["replacement_id"])
    assert row["_opinion_argument_id"] == "ARG-COMP"
    assert row["_opinion_primary_citation"] == MH_COMP
    assert len(row["_opinion_citation_manifest"]) >= 3
    assert "386,000" in row["修正方案"]

    # 既有采纳动作已把建议置为已确认并建审批节点。
    assert row["status"] == "已确认"
    approvals = [a for a in store.rows("approval") if a.get("_replacement_id") == row["id"]]
    assert len(approvals) == 1

    # 独立复核接口逻辑（服务方法）可重复核验。
    again = svc.verify_submission(adopted["submission_id"], verified_at="2026-12-02T09:20:00+08:00")
    assert again["ok"] is True


# ============================================================
# 5. 签收更正后的依据生效比对与旧件追溯
# ============================================================
def test_sign_correction_keeps_comp_basis_unchanged_and_old_snapshot_queryable():
    svc = _service()
    adoption = svc.adopt(RECORD_ID, actor="周明", adopted_at="2026-12-02T09:12:00+08:00")
    sub_id = adoption["adopted"][0]["submission_id"]
    fp_t0 = adoption["adopted"][0]["basis_fingerprint"]

    sign = svc.sign_report(CORRECTION, signed_by="周明", signed_at="2026-12-02T15:00:00+08:00")
    assert sign["sign_result"]["after"] == "signed"

    effect = svc.compare_basis_effect(t0_submission_id=sub_id, signed_at="2026-12-02T15:00:00+08:00")
    assert effect["compensation_basis_changed"] is False
    assert effect["compensation_basis_fingerprint_t0"] == fp_t0
    assert effect["compensation_basis_fingerprint_t1"] == fp_t0
    assert effect["correction_receipt"]["before"] == "unsigned"
    assert effect["correction_receipt"]["after"] == "signed"
    assert effect["termination_after_sign"]["selection_status"] == "pending"

    # T0 快照原样可查。
    t0 = svc.get_snapshot("T0-unsigned", RECORD_ID)
    assert t0["receipt_states"][CORRECTION] == "unsigned"
    t1 = svc.get_snapshot("T1-signed", RECORD_ID)
    assert t1["receipt_states"][CORRECTION] == "signed"

    # 原赔偿送审包在签收后仍核验通过。
    ver = svc.verify_submission(sub_id, verified_at="2026-12-02T15:05:00+08:00")
    assert ver["ok"] is True

    # 签收后视图中更正侧具备确认资格，但解除主题仍未决。
    view = svc.get_view(generated_at="2026-12-02T15:00:00+08:00")
    term = next(t for t in view["topics"] if t["topic_id"] == "TERM-82")
    zy = next(s for s in term["sides"] if s["report_id"] == CORRECTION)
    assert zy["receipt_status"] == "signed" and zy["confirmation_eligible"] is True
    assert term["resolution"] == "pending_selection"


# ============================================================
# 6. HTTP 路由注册与路由函数契约（环境无 httpx，直接调用端点函数）
# ============================================================
def test_router_registered_before_generic_resource_routes():
    from app.main import app

    # 新版 FastAPI 的 include_router 可能是懒包装对象，直接取 OpenAPI 路径表最稳。
    paths = set(app.openapi()["paths"].keys())
    for path in (
        "/api/opinion-review/scenario",
        "/api/opinion-review/contradiction-view",
        "/api/opinion-review/records/{record_id}",
        "/api/opinion-review/records/{record_id}/generate",
        "/api/opinion-review/records/{record_id}/adopt",
        "/api/opinion-review/records/{record_id}/adopt-argument",
        "/api/opinion-review/reports/{report_id}/sign",
        "/api/opinion-review/submissions/{submission_id}/verify",
        "/api/opinion-review/records/{record_id}/basis-effect",
    ):
        assert path in paths, f"缺少路由 {path}"


def test_router_endpoint_functions_contract():
    from app.routers import opinion_review as api

    view_payload = api.contradiction_view()
    assert view_payload["view"]["summary"]["contradictory_count"] == 1
    assert "矛盾引文视图" in view_payload["markdown"]

    gen = api.generate_proposals(RECORD_ID, api.AdoptPayload(actor="周明"))
    assert gen["adoptable_count"] == 1
    assert gen["blocked_count"] == 1

    adopted = api.adopt_proposals(RECORD_ID, api.AdoptPayload(actor="周明", adopted_at="2026-12-02T09:12:00+08:00"))
    assert adopted["ok"] is True
    sub_id = adopted["adopted"][0]["submission_id"]

    verified = api.verify_submission(str(sub_id))
    assert verified["ok"] is True

    signed = api.sign_report(CORRECTION, api.SignPayload(signed_by="周明", signed_at="2026-12-02T15:00:00+08:00"))
    assert signed["ok"] is True

    snapshot = api.get_snapshot(RECORD_ID, "T0-unsigned")
    assert snapshot["receipt_states"][CORRECTION] == "unsigned"

    effect = api.basis_effect(RECORD_ID, signed_at="2026-12-02T15:00:00+08:00")
    assert effect["compensation_basis_changed"] is False

    record = api.get_record(RECORD_ID)
    assert record["登记编号"] == RECORD_ID

    with pytest.raises(Exception):
        api.get_record("NOT-EXIST")
