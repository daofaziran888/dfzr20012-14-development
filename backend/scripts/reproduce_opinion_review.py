#!/usr/bin/env python3
"""两版外聘意见 → 矛盾引文视图 → 取舍记录 → 赔偿改写采纳 → 更正签收依据比对。

用法（在 backend 目录下）：
    .venv/bin/python scripts/reproduce_opinion_review.py

产物目录：runtime/opinion-review-output/
退出码：0 表示全部验收点通过；1 表示存在失败验收点。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# 复现使用独立数据库，避免与开发库/测试库互相影响；每次运行重建以保证确定性。
DB_PATH = BACKEND_DIR / "runtime" / "opinion_review_repro.sqlite3"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
if DB_PATH.exists():
    DB_PATH.unlink()
os.environ["WORKBENCH_DB"] = str(DB_PATH)

from app.services.opinion_review.reproduction import (  # noqa: E402
    T0_AT,
    T1_AT,
    run_two_phase_reproduction,
)

OUTPUT_DIR = BACKEND_DIR / "runtime" / "opinion-review-output"


def main() -> int:
    print("=" * 72)
    print("外聘意见矛盾引文复核 · 两阶段场景复现")
    print(f"T0 更正未签收：{T0_AT}    T1 更正签收：{T1_AT}")
    print(f"数据库：{DB_PATH}")
    print(f"产物目录：{OUTPUT_DIR}")
    print("=" * 72)

    result = run_two_phase_reproduction(OUTPUT_DIR)

    for check in result["checks"]:
        mark = "✅" if check["passed"] else "❌"
        print(f"{mark} [{check['id']}] {check['name']}")
        if not check["passed"]:
            print(f"      └─ {check['detail']}")

    print("-" * 72)
    effect = result["effect"]
    print("核心结论：")
    print("  1) T0（更正未签收）可送审赔偿改写："
          f"{'已给出且核验通过' if result['t0']['adoption_summary']['adopted'] else '缺失'}")
    adopted = result["t0"]["adoption_summary"]["adopted"]
    if adopted:
        item = adopted[0]
        print(f"     - 修正建议：{item['replacement_code']}（id={item['replacement_id']}，"
              f"状态 {item['replacement_status']}）")
        print(f"     - 审批节点：{item['approval_code']}（id={item['approval_id']}）")
        print(f"     - 送审包：{item['submission_code']}（id={item['submission_id']}），"
              f"引文核验 {item['verification']['passed_count']}/{len(item['verification']['checks'])} 通过")
    rejected = result["t0"]["adoption_summary"]["rejected"]
    for item in rejected:
        print(f"  2) 解除论点阻断：{item['argument_id']} 原因码 {', '.join(item['block_codes'])}")
    print(f"  3) 签收后赔偿依据生效变化：{'有' if effect['compensation_basis_changed'] else '无'}")
    print(f"     - 指纹 T0={effect['compensation_basis_fingerprint_t0']}")
    print(f"     - 指纹 T1={effect['compensation_basis_fingerprint_t1']}")
    print(f"     - 解除签收后状态：{effect['termination_after_sign']['selection_status']}，"
          f"视图关系={effect['termination_after_sign']['view_relation']}，"
          f"双依据保留={effect['termination_after_sign']['both_bases_retained']}")
    print(f"  4) 产物文件 {len(result['artifacts'])} 个已写入：{OUTPUT_DIR}")

    if result["all_passed"]:
        print("=" * 72)
        print("🎉 全部验收点通过")
        return 0
    print("=" * 72)
    print("⚠️ 存在未通过验收点，请检查上方 ❌ 条目")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
