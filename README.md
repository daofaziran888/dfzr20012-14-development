# 合同风险条款审查台

法务、业务人员和签约方在审查台中对合同条款进行文本比对、风险提示和条款修正，系统基于本地规则匹配识别常见条款陷阱并提供替换建议。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/views/OpinionReviewView.vue  矛盾引文复核专用页面（/opinion-review）
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/opinion_review.py  矛盾引文复核专用接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/opinion_review/  矛盾引文视图/取舍记录/方案/核验/两阶段复现
│   ├── app/services/base.py     共享服务骨架
│   ├── app/store.py          SQLite 模块数据仓库与示例数据
│   ├── scripts/reproduce_opinion_review.py  两版意见场景一键复现
│   └── OPINION_REVIEW.md     矛盾引文复核专项设计与需求追溯
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 合同登记 | `contract` | 合同 | 合同名称、签约主体、合同金额 |
| 条款扫描 | `clause_scanner` | 扫描报告 | 被扫合同、扫描范围、扫描结果 |
| 风险记录 | `risk_entry` | 风险条目 | 风险类型、涉及条款、严重程度 |
| 修正建议 | `replacement` | 建议条目 | 原文摘录、风险说明、修正方案 |
| 审查规则 | `rule_set` | 规则 | 规则名称、适用情形、触发条件 |
| 模板管理 | `template` | 模板 | 模板名称、合同类型、版本号 |
| 版本比对 | `compare` | 比对记录 | 基准版本、对比版本、差异数量 |
| 审批流程 | `approval` | 审批节点 | 审批人、审批意见、审批时间 |
| 签章管理 | `stamp` | 签章记录 | 签章类型、用章时间、用章人员 |
| 签约方信息 | `party_info` | 签约方 | 主体名称、统一代码、法定代表人 |
| 归档记录 | `archive` | 归档 | 归档分类、保存位置、保管期限 |
| 到期提醒 | `expiry` | 提醒记录 | 关联合同、到期性质、提醒日期 |
| 条款冲突 | `conflict` | 冲突记录 | 冲突条款、冲突根源、协商方案 |
| 补充协议 | `amendment` | 补充协议 | 原始合同、补充内容、签署日期 |
| 争议案件 | `dispute` | 案件 | 案由、涉案合同、标的金额 |
| 风险统计 | `statistics` | 统计报告 | 统计周期、合同总数、风险合同数 |
| 外聘意见 | `external_opinion` | 意见书 | 律所名称、出具日期、法律意见 |
| 案例库 | `knowledge` | 案例 | 案例名称、案由分类、裁判结果 |

## 外聘意见矛盾引文复核（专项能力）

固定表格的「外聘意见」模块之外，新增从两版外聘意见生成**矛盾引文视图**的闭环：
按同一合同主题对齐段落 → 保留相反主张的两处依据（引文精确到文稿版本与原段落，
未签收更正不标已确认、不以后出意见为唯一结论）→ 核对意见取舍记录 →
只把获确认论点写入修正方案（本场景即赔偿改写）→ 采纳后进入既有审批/签章链路，
送审批时可逐条核验引文 → 签收更正后比对同一取舍记录上赔偿办理依据的指纹变化，
T0 旧快照永久可查取舍原因与当时资料。

复现题设场景（一组相反的解除主张 + 一个已核定的赔偿论点；两份意见送复核时更正未签收；
法务从同一取舍记录立即生成并采纳；签收后核对依据是否生效变化）：

```bash
make repro          # 等价于 cd backend && .venv/bin/python scripts/reproduce_opinion_review.py
make test-backend   # 全部后端测试（含 tests/test_opinion_review.py 的 10 个验收测试）
```

脚本退出码 0 且输出 `🎉 全部验收点通过`，并在 `backend/runtime/opinion-review-output/`
落盘 T0/T1 矛盾引文视图（Markdown+JSON）、取舍快照、方案、采纳与核验、依据比对和复现报告。

启动后打开前端 `http://127.0.0.1:5173/opinion-review`（侧边导航「矛盾引文复核」），
可在页面上依次执行：生成修正方案 → 采纳可送审建议（赔偿改写，7 项引文核验通过）→
尝试采纳解除论点（被门禁拒绝）→ 签收未签更正 → 查看 T0/T1 快照与依据指纹比对。
完整规则、接口与需求追溯见 [`backend/OPINION_REVIEW.md`](backend/OPINION_REVIEW.md)。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由；矛盾引文复核是独立专用页面与专用路由 `/api/opinion-review/*`。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
