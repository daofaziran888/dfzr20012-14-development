# 外聘意见矛盾引文复核

在“合同风险条款审查台”既有 18 个固定表格模块之外，新增一条**可运行、可测试、可联调**的
领域能力：从两版（两份）外聘意见中按同一合同主题对齐段落，生成
**矛盾引文视图**；法务核对**意见取舍记录**后生成修正方案；方案只消费获确认论点，
赔偿改写可送审并在送审批时核验引文；更正签收前后可比对办理依据是否发生生效变化，
旧复核快照永久可查。

复现场景：复核单 `RV-2026-1128`（《星河产线设备采购合同》CT-XH-2026-017），
同一次复核含**解除**与**赔偿**两个论点。

| 文稿 | 版本 | 关键段落 | 立场 | T0 签收状态 |
| --- | --- | --- | --- | --- |
| 明衡律师事务所《…法律意见书》`RPT-MH-20261120-V1` | `V1.0`（2026-11-20） | `MH-P3-1` 第3.1段（主题 TERM-82，第8.1/8.2条） | 逾期36日超30日门槛，**主张立即解除** | 已签收（周明 2026-11-21） |
| 明衡同上 | `V1.0` | `MH-P4-1` 第4.1段（主题 COMP-113，第11.3条） | 违约金54,000元低于实际损失386,000元，依《民法典》585条按实际损失主张 | 已签收；赔偿论点已经核定单 `AUD-COMP-20261130`（陈静 2026-11-30）核定 |
| 正源律师事务所《…法律意见书（更正版）》`RPT-ZY-20261128-V2CORR` | `V2.0-C1`（2026-11-28） | `ZY-C1-P3-2` 第3.2段（TERM-82） | 第8.1条催告+15日补救是前置程序、尚未催告，**主张先催告暂不解除**（更正旧段 `ZY-V1-P3-1`） | **未签收（更正）** → T1（2026-12-02 15:00 周明）签收 |
| 正源更正版 | `V2.0-C1` | `ZY-C1-P4-2` 第4.2段（COMP-113） | 赔偿结论与明衡一致（按386,000元），仅作印证 | 同上文稿签收状态 |
| 正源旧版 `RPT-ZY-20261125-V1` | `V1.0` | `ZY-V1-P3-1` | 旧“可立即解除”结论已被更正替代 | `superseded`，归档留痕，不进入当前对拍集合 |

时间线：

- **T0 = 2026-12-02 09:05–09:12**：两份意见一并送复核，更正尚未签收；取舍记录
  `SEL-RV-2026-1128-01` 中赔偿项 `confirmed`、解除项 `pending`，并固化 `T0-unsigned` 快照。
  法务“立即从同一个取舍记录”生成并尝试采纳：仅赔偿改写 `PROP-ARG-COMP-01` 可采纳，
  解除采纳被门禁拒绝；赔偿方案写入 `replacement`（`REPL-OP-COMP-04`），经既有
  “采纳建议”动作转已确认并生成审批节点 `APPR-0002`，审批通过后自动生成签章记录；
  送审包 `SUB-RV-2026-1128-01` 七项引文核验全部通过。
- **T1 = 2026-12-02 15:00**：签收正源更正版，追加 `T1-signed` 快照与
  `correction_signed` 事件；T0 快照原样保留。同一记录再生成赔偿方案，
  依据指纹 `9716235d…1749131` 前后一致 → **赔偿办理依据无生效变化**；
  解除仍为 `pending`，矛盾视图仍保留两处依据。

## 硬性规则与落实位置

1. **引文必须指向明确文稿版本和原段落**：每条引文由 `report_id + version + paragraph_id`
   三元组解析（`corpus.resolve_citation`），渲染为“律所＋文稿名＋版本＋出具日＋
   章节第 N 段（原段落编号）”指针；核验器逐条解析。
2. **未签收更正不能被标作已确认**：视图中未签收更正段落照常展示以暴露矛盾，
   但 `confirmation_eligible=false`；方案门禁要求已采纳依据的报告签收状态为 `signed`
   且文稿为当前有效版本（`active`/`active_correction`，`superseded` 不可用）；
   送审核验含 `NO_UNSIGNED_CORRECTION_AS_CONFIRMED_BASIS` 专项检查。
3. **相反主张保留两处依据**：矛盾主题的 `sides` 完整保留两端，视图与阻断清单都带双指针；
   测试用逆序输入证明不依赖排列。
4. **同主题匹配不默认后来意见为唯一结论**：视图不做自动取舍，`resolution` 只读取
   取舍记录；“较晚版本”仅作展示徽标；守卫 `LATER_VERSION_NOT_AUTO_UNIQUE`。
5. **已送审建议保留实际引用结论**：方案携带与原段落逐字相等的 `retained_conclusion`
   及 SHA-256；核验 `RETAINED_CONCLUSION_MATCHES_SOURCE_PARAGRAPH`。
6. **更正后旧件仍可查取舍原因与当时可用资料**：取舍记录事件流 + 只追加快照
   （`T0-unsigned`/`T1-signed`），快照为深拷贝投影，签收后 T0 仍显示
   更正 `unsigned` 与完整资料清单；接口 `GET /records/{id}/snapshots/{round}`。
7. **修正建议消费取舍记录，只写确认论点**：`proposals.build_proposal_set` 遍历记录项，
   仅 `confirmed` 且主引文通过门禁者产出 `adoptable` 方案；其余产出带阻断码
   （`ARGUMENT_NOT_CONFIRMED` / `OPPOSING_VIEWS_UNRESOLVED` /
   `UNSIGNED_CORRECTION_NOT_CONFIRMED` / `CHOSEN_CITATION_INVALID`）的阻断项。
8. **送审批可核验对应引文**：`verification.verify_submission` 七项检查
   （清单非空、指针可解析、结论逐字一致、消费已确认取舍、来源已签收有效、
   无未签收更正、改写落实关键锚点）；采纳时自动核验，`GET /submissions/{id}/verify`
   可在送审批环节重复核验。
9. **签收不等于取舍**：`sign_correction` 只改签收台账、追加事件/快照，
   不修改 `ARG-TERM` 状态；T1 比对显式断言解除仍 `pending`、矛盾仍双依据。
10. **依据生效变化可比对**：`compare_basis_effect` 对赔偿方案的规范化依据集合
    （引用 ref/版本/段落/结论哈希）算指纹，签收前后同记录再生成并比对。

## 代码地图

```text
backend/app/services/opinion_review/
├── corpus.py          # 不可变文稿语料：复核、合同条款、两版报告段落、核定单、送审稿；引文解析
├── contradiction.py   # 矛盾引文视图构建 + Markdown 渲染 + 守卫与结论哈希
├── ledger.py          # 取舍记录/签收/送审包台账（SQLite 模块行）、事件流、不可变快照、签收流转
├── proposals.py       # 消费取舍记录生成方案集：赔偿改写、阻断码、引文清单、依据指纹
├── verification.py    # 送审批引文七项核验
├── service.py         # OpinionReviewService 门面：视图/生成/采纳(复用 replacement→approval→stamp)/签收/核验/依据比对
└── reproduction.py    # 两阶段复现编排（验收清单 + 产物落盘），测试与脚本共用
backend/app/routers/opinion_review.py  # /api/opinion-review/* 专用路由（先于通用资源路由注册）
backend/app/seed.py                    # 新增 opinion_receipt / opinion_selection / opinion_submission 种子模块
backend/tests/test_opinion_review.py   # 10 个验收测试（含完整两阶段复现与路由契约）
backend/scripts/reproduce_opinion_review.py  # 命令行复现入口
frontend/src/api/opinion-review.ts     # 前端接口与类型
frontend/src/views/OpinionReviewView.vue    # 矛盾引文复核专用页面（导航“矛盾引文复核”，路径 /opinion-review）
```

## 运行

### 一键复现（推荐，含断言与产物）

```bash
cd backend
.venv/bin/python scripts/reproduce_opinion_review.py
# 退出码 0 = 全部验收点通过；产物在 runtime/opinion-review-output/
#   contradiction_view_T0.md / .json   签收前矛盾引文视图
#   contradiction_view_T1.md / .json   签收后视图
#   selection_T0_snapshot.json / selection_T1_snapshot.json
#   proposal_set_T0.json / adoption_T0.json / verification_T0.json
#   basis_effect_T1.json / verification_T1_after_sign.json
#   reproduction_report.md             验收清单与核心问答
```

脚本使用独立数据库 `runtime/opinion_review_repro.sqlite3`，每次运行重建，确定性时间戳。

### 测试

```bash
cd backend
.venv/bin/python -m pytest tests/ -q                 # 全部 26 个测试
.venv/bin/python -m pytest tests/test_opinion_review.py -q
```

### 启动服务与页面

```bash
cd backend && ./run.sh                  # http://127.0.0.1:8000 （健康检查 /api/health，modules=21）
cd frontend && npm run dev              # http://127.0.0.1:5173/opinion-review
```

前端通过 Vite 把 `/api` 代理到 `127.0.0.1:8000`（可用 `VITE_PROXY_TARGET` 覆盖）。
页面提供：阶段流程条、矛盾引文双依据卡片与守卫、取舍记录/资料清单/事件流/快照弹窗、
方案前后对照与引文清单、送审批核验清单、签收后依据指纹比对；所有动作调用下列接口。

### HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/opinion-review/scenario` | 场景总览（语料 + 台账 + 记录 + 送审包） |
| GET | `/api/opinion-review/contradiction-view` | 矛盾引文视图（`{view, markdown}`），可带 `review_id` |
| GET | `/api/opinion-review/records/{record_id}` | 取舍记录（含事件与快照元数据） |
| GET | `/api/opinion-review/records/{record_id}/snapshots/{round}` | 读取 T0/T1 旧件快照 |
| POST | `/api/opinion-review/records/{record_id}/generate` | 生成方案集（不落库） |
| POST | `/api/opinion-review/records/{record_id}/adopt` | 采纳：仅确认论点写 `replacement`，建审批节点与送审包并核验 |
| POST | `/api/opinion-review/records/{record_id}/adopt-argument` | 单论点采纳尝试（阻断返回 `ok:false` + 阻断码） |
| POST | `/api/opinion-review/reports/{report_id}/sign` | 签收更正版，追加 T1 快照，返回新视图摘要 |
| GET | `/api/opinion-review/submissions/{id}/verify` | 送审批引文复核 |
| GET | `/api/opinion-review/records/{record_id}/basis-effect` | 签收前后赔偿依据生效变化比对 |

快速 curl 流：

```bash
B=http://127.0.0.1:8000/api/opinion-review; R=SEL-RV-2026-1128-01
curl -s $B/contradiction-view | jq '.view.summary'
curl -s -X POST $B/records/$R/generate -H 'Content-Type: application/json' -d '{"actor":"周明"}'
curl -s -X POST $B/records/$R/adopt-argument -H 'Content-Type: application/json' -d '{"argument_id":"ARG-TERM"}'
curl -s -X POST $B/records/$R/adopt -H 'Content-Type: application/json' -d '{"actor":"周明"}'
curl -s -X POST $B/reports/RPT-ZY-20261128-V2CORR/sign -H 'Content-Type: application/json' -d '{"signed_by":"周明"}'
curl -s $B/records/$R/basis-effect | jq '.compensation_basis_changed, .effective_effect'
curl -s $B/records/$R/snapshots/T0-unsigned | jq '.receipt_states'
```

## 与既有模块的关系

- 不改动通用资源路由契约：`/api/{module}` 的固定表格 CRUD/动作/导出保持原样
  （`external_opinion` 仍是 18 模块之一的固定表格台账）。
- 新台账以三个新的 SQLite 模块行承载（`opinion_receipt`、`opinion_selection`、
  `opinion_submission`），由 `app/seed.py` 随库初始化；专用路由在
  `app/routers/__init__.py` 中**先于** `resource` 注册，固定路径优先匹配。
- 采纳赔偿方案时直接复用 `ReplacementService.run_action(id, "采纳建议")`，
  因此自动创建 `approval` 审批节点；再经 `ApprovalService`“审批通过”自动生成
  `stamp` 签章记录——与既有“修正建议 → 审批 → 签章”链路完全一致，
  新增的引文清单/结论哈希/依据指纹以 `_opinion_*` 字段挂在修正建议行上。
- 前端新增独立路由 `/opinion-review` 与侧边导航“矛盾引文复核”，
  通用工作台 `/:moduleKey` 与各模块配置不变；`npm run build`（vue-tsc 严格模式）通过。

## 需求追溯（题设 → 验收）

| 题设要求 | 实现 | 自动验收 |
| --- | --- | --- |
| 从两版外聘意见生成矛盾引文视图 | `contradiction.build_contradiction_view` + `/contradiction-view` + Vue 页面 | `test_contradiction_view_preserves_both_opposing_bases`；复现 A10/A11 |
| 找到同一合同条款相反建议的段落 | TERM-82 主题对齐 `MH-P3-1` vs `ZY-C1-P3-2` | A10/A11；测试断言 refs 恰为两处 |
| 确认意见取舍记录后生成修正方案 | `opinion_selection` 台账 + `proposals` 消费记录 | `test_only_confirmed_compensation_becomes_adoptable`；A20 |
| 一次复核含解除、赔偿两论点 | REVIEW.arguments + 两个 topic 组 | A01/A02/A15 |
| 两家律所解除看法相反、一份更正未签收 | 明衡 V1.0 vs 正源 V2.0-C1；receipt 台账 T0 unsigned | A12；`test_..._t0_state_and_snapshot` |
| 赔偿论点已核定但仍是复核组成部分 | `AUD-COMP-20261130` + COMP 一致主题仍在视图 | A01/A15 |
| 引文指向明确版本和原段落 | 三元组解析 + pointer + 核验 | A14；`test_citation_pointer_always_resolves`；核验 CITATION_RESOLVES |
| 未签收更正不能标作已确认 | `confirmation_eligible` 门禁 + 核验专项 + 采纳阻断 | A12/A22/A24；`test_adopt_creates_submission...` |
| 相反主张保留两处依据；同主题不默认后来意见为唯一结论 | 双 sides 全保留；逆序测试；守卫 | A11/A16；`test_reversed_report_order...` |
| 已送审建议保留实际引用结论 | `retained_conclusion` 逐字 + SHA-256 核验 | A23/A31；RETAINED_CONCLUSION_MATCHES |
| 更正后旧件可查取舍原因和当时可用资料 | T0 快照深拷贝、只读接口、事件流 | A03/B04/B07；`test_..._old_snapshot_queryable` |
| 修正建议只把获确认论点写入可采纳方案 | 仅 ARG-COMP 出方案；TERM 阻断 | A20/A21/A30；`test_only_confirmed...` |
| 送审批时能核验对应引文 | 七项核验 + 重复核验接口 | A31/A35/B13；`test_adopt_creates_submission...` |
| 两版报告复现相反解除 + 已定赔偿 | `reproduction.run_two_phase_reproduction` 30+ 检查 | `test_two_phase_reproduction_all_checks_pass` |
| 两份意见一起送复核时更正未签收 | 种子 T0 状态与固定时间线 | A03/A12 |
| 法务立即从同一取舍记录生成并采纳，核对是否给出可送审赔偿改写 | 同一 record id 贯穿 generate/adopt/adopt-argument | R01/A20/A24/A30/A31 |
| 更正确认后核对这笔办理依据有无生效变化 | `compare_basis_effect` 指纹比对 | B10–B13；`test_sign_correction_keeps_comp_basis_unchanged...` |
