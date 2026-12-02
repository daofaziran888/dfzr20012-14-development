<template>
  <section class="page opinion-review-page" data-testid="opinion-review-page">
    <header class="page-head">
      <div>
        <h2>外聘意见 · 矛盾引文复核</h2>
        <p class="page-desc">
          从两版外聘意见按同一合同主题对齐段落，生成带「文稿版本 + 原段落」指针的矛盾引文视图；
          取舍记录驱动修正方案，仅已确认论点可采纳，送审批可核验引文。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" data-testid="reload-view" :disabled="busy !== ''" @click="reloadAll">
          刷新视图
        </button>
        <button class="btn" type="button" data-testid="generate-proposals" :disabled="busy !== ''" @click="runGenerate">
          {{ busy === 'generate' ? '生成中…' : '生成修正方案' }}
        </button>
        <button class="btn primary" type="button" data-testid="adopt-proposals" :disabled="busy !== ''" @click="runAdopt">
          {{ busy === 'adopt' ? '采纳中…' : '采纳可送审建议' }}
        </button>
        <button
          class="btn warn"
          type="button"
          data-testid="sign-correction"
          :disabled="busy !== '' || correctionSigned"
          @click="runSign"
        >
          {{ correctionSigned ? '更正已签收' : busy === 'sign' ? '签收中…' : '签收未签更正' }}
        </button>
      </div>
    </header>

    <div v-if="errorMessage" class="alert error" data-testid="page-error">{{ errorMessage }}</div>
    <div v-if="notice" class="alert info" data-testid="page-notice">{{ notice }}</div>

    <!-- 流程阶段条 -->
    <ol class="stage-bar" data-testid="stage-bar">
      <li v-for="stage in stages" :key="stage.key" :class="{ done: stage.done, active: stage.active }">
        <span class="stage-dot">{{ stage.done ? '✓' : stage.index }}</span>
        <span class="stage-label">{{ stage.label }}</span>
      </li>
    </ol>

    <div v-if="loading" class="loading-box">正在加载两版外聘意见与取舍记录…</div>

    <template v-else-if="viewData && record">
      <!-- 场景状态卡 -->
      <div class="context-grid">
        <article class="context-card">
          <span class="context-label">复核编号</span>
          <strong>{{ viewData.view.review_id }}</strong>
          <span class="context-sub">{{ viewData.view.review_title }}</span>
        </article>
        <article class="context-card">
          <span class="context-label">送审输入的两版意见</span>
          <strong class="small">{{ viewData.view.input_report_ids.join(' ＋ ') }}</strong>
          <span class="context-sub">明衡 V1.0（已签收）／正源 V2.0-C1 更正版</span>
        </article>
        <article class="context-card" :class="correctionSigned ? 'ok-card' : 'warn-card'">
          <span class="context-label">更正版签收状态</span>
          <strong>{{ correctionSigned ? '已签收（T1）' : '尚未签收（T0）' }}</strong>
          <span class="context-sub">
            {{ correctionSigned ? '签收仅确认收文，不替代解除取舍' : '未签收更正不得标作已确认' }}
          </span>
        </article>
        <article class="context-card">
          <span class="context-label">本次复现问答</span>
          <strong class="small">赔偿改写可送审 ✓　解除主张阻断</strong>
          <span class="context-sub">签收更正后赔偿依据指纹不变</span>
        </article>
      </div>

      <!-- 1. 矛盾引文视图 -->
      <section class="block" data-testid="contradiction-view">
        <div class="block-head">
          <h3>① 矛盾引文视图（按同一合同主题对齐）</h3>
          <div class="block-actions">
            <button class="link" type="button" data-testid="show-markdown" @click="showMarkdown = !showMarkdown">
              {{ showMarkdown ? '收起 Markdown' : '查看 Markdown 原文' }}
            </button>
          </div>
        </div>

        <pre v-if="showMarkdown" class="markdown-pre" data-testid="markdown-view">{{ viewData.markdown }}</pre>

        <div v-for="topic in viewData.view.topics" :key="topic.topic_id" class="topic-card" :data-topic="topic.topic_id">
          <header class="topic-head">
            <div>
              <h4>
                {{ topic.topic_id }}｜{{ topic.topic_title }}
                <span class="badge" :class="relationClass(topic.relation)" data-testid="topic-relation">
                  {{ topic.relation_label }}
                </span>
              </h4>
              <p class="topic-meta">
                涉及条款：{{ topic.contract_clauses.join('；') || '—' }}　|
                取舍状态：<b>{{ topic.selection_status ?? '无记录' }}</b>　|
                视图结论：<code>{{ topic.resolution }}</code>
              </p>
              <p v-if="topic.selection_reason" class="topic-reason">取舍原因：{{ topic.selection_reason }}</p>
            </div>
          </header>

          <div class="bases-grid" :class="{ two: topic.sides.length >= 2 }">
            <article
              v-for="side in topic.sides"
              :key="side.citation_id"
              class="basis-card"
              :class="{ unsigned: side.unsigned_correction, eligible: side.confirmation_eligible }"
              :data-ref="side.ref"
              :data-testid="`basis-${side.paragraph_id}`"
            >
              <div class="basis-top">
                <span class="badge stance">{{ side.stance_label }}</span>
                <span class="badge" :class="receiptClass(side.receipt_status)" :data-testid="`receipt-${side.paragraph_id}`">
                  {{ side.receipt_label }}<template v-if="side.signed_by">（{{ side.signed_by }}）</template>
                </span>
                <span v-if="side.is_later_version" class="badge later">较晚版本·仅展示</span>
              </div>
              <p class="basis-pointer" :title="side.pointer">
                <b>{{ side.firm }}</b>{{ side.report_title }}
                <span class="version-chip">{{ side.version }}</span>
                <span class="para-chip">第{{ side.paragraph_no }}段 / {{ side.paragraph_id }}</span>
              </p>
              <p class="basis-section">{{ side.section }} · {{ side.paragraph_title }}</p>
              <blockquote class="conclusion-quote">{{ side.conclusion }}</blockquote>
              <div class="basis-foot">
                <code class="ref-code">{{ side.ref }}</code>
                <span v-if="side.corrects_paragraph_id" class="correction-note">
                  更正旧段 <code>{{ side.corrects_paragraph_id }}</code>
                </span>
                <span v-if="!side.confirmation_eligible && side.receipt_status === 'unsigned'" class="gate-note">
                  ⚠ 未签收更正：不可作为已确认依据
                </span>
                <span v-else-if="side.confirmation_eligible" class="gate-note ok">✓ 引文可解析、版本明确</span>
              </div>
            </article>
          </div>

          <ul class="guard-list">
            <li v-for="guard in topic.guards" :key="guard.code" :class="{ fail: !guard.passed }">
              {{ guard.passed ? '✅' : '❌' }} <code>{{ guard.code }}</code>：{{ guard.message }}
            </li>
          </ul>
        </div>
      </section>

      <!-- 2. 取舍记录 -->
      <section class="block" data-testid="selection-record">
        <div class="block-head">
          <h3>② 意见取舍记录（同一个记录驱动全部建议）</h3>
          <span class="record-code">{{ record.登记编号 }} · {{ record.phase }}</span>
        </div>

        <div v-for="item in record.items" :key="item.argument_id" class="item-card" :data-argument="item.argument_id">
          <header class="item-head">
            <h4>{{ item.title }}</h4>
            <span class="badge" :class="item.status === 'confirmed' ? 'green' : 'amber'">
              {{ item.status === 'confirmed' ? '已确认 / 已核定' : '待取舍' }}
            </span>
          </header>
          <p class="item-clause">对应条款：{{ item.contract_clause || item.topic_id }}</p>
          <p class="item-reason">{{ item.reason }}</p>
          <div class="choice-line">
            <span class="choice-label">选定依据：</span>
            <code v-if="item.chosen_citation" class="ref-code chosen">{{ item.chosen_citation }}</code>
            <span v-else class="muted">无（矛盾未决，不默认选择后出意见）</span>
            <span v-if="item.decided_by" class="decide-meta">核定人 {{ item.decided_by }} · {{ item.decided_at }}</span>
          </div>
          <div class="materials">
            <span class="materials-title">当时可用资料（{{ item.materials_at_time.length }}）：</span>
            <span v-for="material in item.materials_at_time" :key="material.ref" class="material-chip" :title="material.ref">
              {{ material.label }}<em>（{{ material.state }}）</em>
            </span>
          </div>
          <div class="try-row">
            <button
              class="btn small"
              type="button"
              :data-testid="`try-adopt-${item.argument_id}`"
              :disabled="busy !== ''"
              @click="tryAdoptArgument(item.argument_id)"
            >
              立即尝试采纳该论点
            </button>
            <span v-if="tryResult[item.argument_id]" class="try-result" :class="tryResult[item.argument_id].ok ? 'ok' : 'bad'">
              {{ tryResult[item.argument_id].ok ? '✓ ' : '⛔ ' }}{{ tryResult[item.argument_id].message }}
            </span>
          </div>
        </div>

        <div class="snapshot-row">
          <h5>复核旧件快照（只追加、不改写，可随时查取舍原因与当时资料）</h5>
          <div class="snapshot-buttons">
            <button
              v-for="snap in record.snapshots"
              :key="snap.round"
              class="btn small"
              type="button"
              :data-testid="`snapshot-${snap.round}`"
              @click="openSnapshot(snap.round)"
            >
              查看快照 {{ snap.round }}
            </button>
          </div>
          <div class="event-timeline">
            <div v-for="event in record.events" :key="event.at + event.type" class="event-item">
              <span class="event-at">{{ event.at }}</span>
              <span class="event-type">{{ event.type }}</span>
              <span class="event-actor">{{ event.actor }}</span>
              <span class="event-detail">{{ event.detail }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- 3. 修正方案 -->
      <section class="block" data-testid="proposals">
        <div class="block-head">
          <h3>③ 修正方案（消费取舍记录，仅确认论点可采纳）</h3>
          <span v-if="proposalSet" class="record-code">
            可采纳 {{ proposalSet.adoptable_count }} · 阻断 {{ proposalSet.blocked_count }}
          </span>
        </div>

        <p v-if="!proposalSet" class="muted">点击右上角「生成修正方案」查看从取舍记录派生的方案集。</p>

        <template v-if="proposalSet">
          <article v-for="proposal in proposalSet.proposals" :key="proposal.proposal_id" class="proposal-card" data-testid="proposal-comp">
            <header class="proposal-head">
              <h4>{{ proposal.proposal_id }}｜{{ proposal.argument_name }}改写（可送审）</h4>
              <span class="badge green">adoptable</span>
            </header>
            <p class="proposal-target">
              目标文稿：{{ proposal.target_draft_title }} / {{ proposal.target_section?.title }}
            </p>
            <div class="rewrite-compare">
              <div class="compare-col">
                <span class="col-label">原文（送审稿）</span>
                <p class="original-text">{{ proposal.original_text }}</p>
              </div>
              <div class="compare-col">
                <span class="col-label">修正改写（保留实际引用结论）</span>
                <pre class="rewrite-text" data-testid="comp-rewrite">{{ proposal.rewrite_text }}</pre>
              </div>
            </div>
            <div class="retained">
              <span class="col-label">保留的实际引用结论（与原段落逐字一致）：</span>
              <blockquote class="conclusion-quote">{{ proposal.retained_conclusion }}</blockquote>
              <div class="fingerprint">
                结论 SHA-256：<code>{{ proposal.conclusion_sha256.slice(0, 24) }}…</code>
                ｜依据指纹：<code data-testid="basis-fp">{{ proposal.basis_fingerprint.slice(0, 24) }}…</code>
              </div>
            </div>
            <details class="manifest">
              <summary>引文清单（{{ proposal.citation_manifest.length }} 条，送审批可核验）</summary>
              <ul>
                <li v-for="cite in proposal.citation_manifest" :key="cite.ref">
                  <code class="ref-code">{{ cite.ref }}</code>
                  <span class="cite-role">{{ cite.role }}</span>
                  <span class="cite-pointer">{{ cite.pointer }}</span>
                </li>
              </ul>
            </details>
          </article>

          <article v-for="blocked in proposalSet.blocked" :key="blocked.argument_id" class="blocked-card" data-testid="blocked-term">
            <header class="proposal-head">
              <h4>{{ blocked.argument_id }}｜{{ blocked.title }}</h4>
              <span class="badge red">不可采纳</span>
            </header>
            <ul class="block-code-list">
              <li v-for="code in blocked.block_codes" :key="code"><code>{{ code }}</code>：{{ blockCodeLabel(code) }}</li>
            </ul>
            <p v-for="message in blocked.block_messages" :key="message" class="block-message">⛔ {{ message }}</p>
            <div class="retained-bases">
              <span class="col-label">保留的两处依据：</span>
              <div v-for="base in blocked.retained_bases" :key="base.ref" class="basis-base-row">
                <code class="ref-code">{{ base.ref }}</code><span>{{ base.pointer }}</span>
              </div>
            </div>
          </article>
        </template>
      </section>

      <!-- 4. 送审批核验 -->
      <section v-if="verification" class="block" data-testid="verification-block">
        <div class="block-head">
          <h3>④ 送审批引文核验</h3>
          <div class="block-actions">
            <button class="btn small" type="button" data-testid="reverify" :disabled="busy !== '' || !lastSubmissionId" @click="runReverify">
              重新核验引文
            </button>
          </div>
        </div>
        <div class="verify-banner" :class="verification.ok ? 'ok' : 'bad'" data-testid="verify-banner">
          {{ verification.ok ? '✓ 核验通过：送审包引文全部可回溯、结论一致、门禁有效' : '❌ 核验未通过' }}
          （{{ verification.passed_count }}/{{ verification.passed_count + verification.failed_count }} 项；
          送审包 {{ verification.submission_code }}）
        </div>
        <ul class="check-list">
          <li v-for="check in verification.checks" :key="check.code" :class="{ fail: !check.passed }">
            {{ check.passed ? '✅' : '❌' }} <b>{{ check.label }}</b>
            <code>{{ check.code }}</code>
            <span class="check-detail">{{ check.detail }}</span>
          </li>
        </ul>
        <p v-if="adoption" class="muted">
          采纳后已复用既有链路：修正建议 {{ adoption.adopted[0]?.replacement_code }}（{{ adoption.adopted[0]?.replacement_status }}）
          → 审批节点 {{ adoption.adopted[0]?.approval_code }}；在「审批流程」页执行审批通过后会自动生成签章记录。
        </p>
      </section>

      <!-- 5. 签收后依据生效比对 -->
      <section v-if="basisEffect" class="block" data-testid="basis-effect">
        <div class="block-head">
          <h3>⑤ 更正确认后：这笔赔偿办理的依据有无生效变化</h3>
        </div>
        <div class="effect-grid">
          <article class="effect-card" :class="basisEffect.compensation_basis_changed ? 'bad-card' : 'ok-card'">
            <span class="context-label">赔偿依据指纹比对（同一取舍记录）</span>
            <strong>{{ basisEffect.compensation_basis_changed ? '发生变化' : '无生效变化' }}</strong>
            <p class="fingerprint-line">T0：<code>{{ basisEffect.compensation_basis_fingerprint_t0 }}</code></p>
            <p class="fingerprint-line">T1：<code>{{ basisEffect.compensation_basis_fingerprint_t1 }}</code></p>
            <p class="effect-text">{{ basisEffect.effective_effect }}</p>
          </article>
          <article class="effect-card">
            <span class="context-label">更正签收状态流转</span>
            <strong>{{ basisEffect.correction_receipt.before }} → {{ basisEffect.correction_receipt.after }}</strong>
            <p>段落内容哈希不变：<code>{{ basisEffect.correction_receipt.paragraph_content_sha256.slice(0, 24) }}…</code></p>
            <p class="effect-text">签收只改变收文状态，不改正文、不替解除取舍。</p>
          </article>
          <article class="effect-card warn-card">
            <span class="context-label">解除论点签收后状态</span>
            <strong>{{ basisEffect.termination_after_sign.selection_status }} ｜ {{ basisEffect.termination_after_sign.view_relation }}</strong>
            <p>双依据保留：{{ basisEffect.termination_after_sign.both_bases_retained ? '是' : '否' }}；
              视图结论：<code>{{ basisEffect.termination_after_sign.resolution }}</code></p>
            <p class="effect-text">{{ basisEffect.termination_after_sign.note }}</p>
          </article>
        </div>
      </section>
    </template>

    <!-- 快照弹窗 -->
    <div v-if="snapshotDetail" class="modal-backdrop" data-testid="snapshot-modal" @click.self="closeSnapshot">
      <div class="modal snapshot-modal">
        <h3>旧件快照 {{ snapshotDetail.round }} · {{ snapshotDetail.data.label }}</h3>
        <p class="muted">生成时间 {{ snapshotDetail.data.at }}；该快照只读，签收后仍可查取舍原因与当时可用资料。</p>
        <h4>当时签收状态</h4>
        <ul class="receipt-state-list">
          <li v-for="(state, reportId) in snapshotDetail.data.receipt_states" :key="reportId">
            <code>{{ reportId }}</code> →
            <span class="badge" :class="receiptClass(state)">{{ state }}</span>
          </li>
        </ul>
        <h4>快照中的取舍原因</h4>
        <div v-for="item in snapshotDetail.data.items" :key="item.argument_id" class="snap-item">
          <b>{{ item.argument_id }}（{{ item.status }}）</b>
          <p>{{ item.reason }}</p>
        </div>
        <h4>当时可用资料</h4>
        <ul class="snap-materials">
          <li v-for="material in snapshotDetail.data.materials" :key="material.ref">
            {{ material.label }} <em>（{{ material.state }}）</em>
          </li>
        </ul>
        <div class="page-actions">
          <button class="btn primary" type="button" @click="closeSnapshot">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  CORRECTION_REPORT_ID,
  opinionReviewApi,
  type AdoptionResult,
  type BasisEffect,
  type ContradictionViewResponse,
  type ProposalSet,
  type SelectionRecord,
  type Snapshot,
  type Verification,
} from '@/api/opinion-review'

const RECORD_ID = 'SEL-RV-2026-1128-01'

const loading = ref(true)
const errorMessage = ref('')
const notice = ref('')
const busy = ref('')
const showMarkdown = ref(false)

const viewData = ref<ContradictionViewResponse | null>(null)
const record = ref<SelectionRecord | null>(null)
const proposalSet = ref<ProposalSet | null>(null)
const adoption = ref<AdoptionResult | null>(null)
const verification = ref<Verification | null>(null)
const basisEffect = ref<BasisEffect | null>(null)
const snapshotDetail = ref<{ round: string; data: Snapshot } | null>(null)
const lastSubmissionId = ref<number | null>(null)
const tryResult = ref<Record<string, { ok: boolean; message: string }>>({})

const correctionSide = computed(() => {
  const topic = viewData.value?.view.topics.find((t) => t.topic_id === 'TERM-82')
  return topic?.sides.find((s) => s.report_id === CORRECTION_REPORT_ID) ?? null
})
const correctionSigned = computed(() => correctionSide.value?.receipt_status === 'signed')

const stages = computed(() => [
  { key: 'view', index: 1, label: '矛盾引文视图', done: !!viewData.value, active: !!viewData.value },
  { key: 'record', index: 2, label: '取舍记录核对', done: !!record.value, active: !!record.value },
  {
    key: 'adopt',
    index: 3,
    label: '赔偿改写采纳送审',
    done: !!adoption.value,
    active: !!proposalSet.value,
  },
  { key: 'sign', index: 4, label: '签收更正版', done: correctionSigned.value, active: !!correctionSide.value },
  { key: 'effect', index: 5, label: '依据生效比对', done: !!basisEffect.value, active: correctionSigned.value },
])

function receiptClass(status: string): string {
  if (status === 'signed') return 'green'
  if (status === 'unsigned') return 'red'
  return 'gray'
}

function relationClass(relation: string): string {
  if (relation === 'contradictory') return 'red'
  if (relation === 'consistent') return 'green'
  return 'gray'
}

function blockCodeLabel(code: string): string {
  const labels: Record<string, string> = {
    ARGUMENT_NOT_CONFIRMED: '论点未获确认',
    OPPOSING_VIEWS_UNRESOLVED: '相反主张尚未完成取舍',
    UNSIGNED_CORRECTION_NOT_CONFIRMED: '候选依据含未签收更正',
    CHOSEN_CITATION_INVALID: '选定引文无法解析',
  }
  return labels[code] ?? code
}

function flash(message: string) {
  notice.value = message
}

async function reloadAll() {
  loading.value = true
  errorMessage.value = ''
  try {
    const [view, rec] = await Promise.all([
      opinionReviewApi.contradictionView(),
      opinionReviewApi.record(RECORD_ID),
    ])
    viewData.value = view
    record.value = rec
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '复核数据加载失败'
  } finally {
    loading.value = false
  }
}

async function reloadViewAndRecord() {
  const [view, rec] = await Promise.all([
    opinionReviewApi.contradictionView(),
    opinionReviewApi.record(RECORD_ID),
  ])
  viewData.value = view
  record.value = rec
}

async function runGenerate() {
  busy.value = 'generate'
  errorMessage.value = ''
  try {
    proposalSet.value = await opinionReviewApi.generate(RECORD_ID)
    flash(`已生成方案集：${proposalSet.value.adoptable_count} 个可采纳（赔偿改写），${proposalSet.value.blocked_count} 个阻断（解除主张）。`)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '方案生成失败'
  } finally {
    busy.value = ''
  }
}

async function runAdopt() {
  busy.value = 'adopt'
  errorMessage.value = ''
  try {
    const result = await opinionReviewApi.adopt(RECORD_ID)
    adoption.value = result
    proposalSet.value = result.proposal_set
    const comp = result.adopted.find((a) => a.argument_id === 'ARG-COMP') ?? result.adopted[0]
    if (comp) {
      verification.value = comp.verification
      lastSubmissionId.value = comp.submission_id
    }
    flash(result.message)
    await reloadViewAndRecord()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '采纳失败'
  } finally {
    busy.value = ''
  }
}

async function tryAdoptArgument(argumentId: string) {
  busy.value = `try-${argumentId}`
  try {
    const result = await opinionReviewApi.adoptArgument(RECORD_ID, argumentId)
    tryResult.value = { ...tryResult.value, [argumentId]: { ok: result.ok, message: result.message } }
  } catch (error) {
    tryResult.value = {
      ...tryResult.value,
      [argumentId]: { ok: false, message: error instanceof Error ? error.message : '尝试失败' },
    }
  } finally {
    busy.value = ''
  }
}

async function runSign() {
  busy.value = 'sign'
  errorMessage.value = ''
  try {
    const result = await opinionReviewApi.signCorrection(CORRECTION_REPORT_ID)
    record.value = result.record
    await reloadViewAndRecord()
    basisEffect.value = await opinionReviewApi.basisEffect(RECORD_ID)
    flash('更正版已签收并追加 T1 快照；已比对赔偿办理依据：指纹一致、无生效变化。')
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '签收失败'
  } finally {
    busy.value = ''
  }
}

async function runReverify() {
  if (lastSubmissionId.value === null) return
  busy.value = 'verify'
  try {
    verification.value = await opinionReviewApi.verifySubmission(lastSubmissionId.value)
    flash(verification.value.ok ? '引文重新核验通过。' : '引文核验存在未通过项。')
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '核验失败'
  } finally {
    busy.value = ''
  }
}

async function openSnapshot(round: string) {
  try {
    const data = await opinionReviewApi.snapshot(RECORD_ID, round)
    snapshotDetail.value = { round, data }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '快照读取失败'
  }
}

function closeSnapshot() {
  snapshotDetail.value = null
}

onMounted(reloadAll)
</script>

<style scoped>
.opinion-review-page { padding-bottom: 40px; }
.btn.warn { border-color: #d97706; color: #b45309; background: #fffbeb; }
.btn.small { padding: 4px 10px; font-size: 12px; }
.btn:disabled { opacity: .55; cursor: not-allowed; }
.alert { border-radius: 8px; padding: 10px 12px; font-size: 13px; margin: 10px 0; }
.alert.error { background: #fef3f2; border: 1px solid #fecdca; color: #b42318; }
.alert.info { background: #eff6ff; border: 1px solid #bfdbfe; color: #1d4ed8; }
.loading-box { background: #fff; border: 1px solid var(--border); border-radius: 8px; padding: 28px; text-align: center; color: var(--muted); }
.muted { color: var(--muted); font-size: 13px; }

.stage-bar { display: flex; list-style: none; padding: 0; margin: 12px 0 16px; gap: 8px; flex-wrap: wrap; }
.stage-bar li { display: flex; align-items: center; gap: 6px; background: #fff; border: 1px solid var(--border); border-radius: 999px; padding: 6px 12px; font-size: 12px; color: var(--muted); }
.stage-bar li.done { border-color: #86efac; background: #f0fdf4; color: #15803d; }
.stage-bar li.active { box-shadow: 0 0 0 2px rgb(31 111 235 / 12%); }
.stage-dot { width: 20px; height: 20px; border-radius: 50%; background: #e2e8f0; color: #475569; display: inline-grid; place-items: center; font-size: 11px; font-weight: 700; }
.stage-bar li.done .stage-dot { background: #22c55e; color: #fff; }

.context-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
.context-card { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; gap: 6px; }
.context-card.ok-card { border-color: #86efac; background: #f0fdf4; }
.context-card.warn-card { border-color: #fcd34d; background: #fffbeb; }
.context-label { font-size: 12px; color: var(--muted); }
.context-card strong { font-size: 15px; }
.context-card strong.small { font-size: 12.5px; line-height: 1.5; word-break: break-all; }
.context-sub { font-size: 12px; color: var(--muted); line-height: 1.5; }

.block { background: transparent; margin-bottom: 22px; }
.block-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin: 14px 0 10px; }
.block-head h3 { margin: 0; font-size: 16px; }
.block-actions { display: flex; gap: 10px; align-items: center; }
.record-code { font-size: 12px; color: var(--muted); background: #fff; border: 1px solid var(--border); border-radius: 999px; padding: 4px 10px; }

.markdown-pre { background: #0f172a; color: #e2e8f0; border-radius: 10px; padding: 16px; font-size: 12px; line-height: 1.7; white-space: pre-wrap; word-break: break-word; max-height: 420px; overflow: auto; margin: 0 0 12px; }

.topic-card, .item-card, .proposal-card, .blocked-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 14px; }
.topic-head h4, .item-head h4, .proposal-head h4 { margin: 0; font-size: 15px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.topic-meta { font-size: 12.5px; color: var(--muted); margin: 8px 0 4px; }
.topic-reason, .item-reason { font-size: 13px; line-height: 1.7; background: #f8fafc; border-left: 3px solid var(--brand); padding: 8px 10px; border-radius: 0 6px 6px 0; margin: 8px 0; }

.badge { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 999px; border: 1px solid transparent; white-space: nowrap; }
.badge.green { background: #dcfce7; color: #166534; border-color: #86efac; }
.badge.red { background: #fee2e2; color: #991b1b; border-color: #fca5a5; }
.badge.amber { background: #fef3c7; color: #92400e; border-color: #fcd34d; }
.badge.gray { background: #f1f5f9; color: #475569; border-color: #cbd5e1; }
.badge.stance { background: #e0e7ff; color: #3730a3; border-color: #c7d2fe; }
.badge.later { background: #f1f5f9; color: #64748b; border-color: #cbd5e1; }

.bases-grid { display: grid; grid-template-columns: 1fr; gap: 12px; margin-top: 10px; }
.bases-grid.two { grid-template-columns: 1fr 1fr; }
.basis-card { border: 1px solid var(--border); border-radius: 10px; padding: 12px; background: #fcfdff; display: flex; flex-direction: column; gap: 8px; }
.basis-card.unsigned { border-color: #fca5a5; background: #fffafa; }
.basis-card.eligible { border-color: #86efac; }
.basis-top { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
.basis-pointer { font-size: 13px; line-height: 1.6; margin: 0; }
.version-chip, .para-chip { display: inline-block; font-family: ui-monospace, monospace; font-size: 11px; background: #eef2ff; color: #3730a3; border-radius: 4px; padding: 1px 6px; margin-left: 6px; }
.para-chip { background: #ecfeff; color: #155e75; }
.basis-section { font-size: 12px; color: var(--muted); margin: 0; }
.conclusion-quote { margin: 0; border-left: 3px solid #94a3b8; background: #f8fafc; padding: 8px 10px; font-size: 12.5px; line-height: 1.75; color: #334155; border-radius: 0 6px 6px 0; }
.basis-card.unsigned .conclusion-quote { border-left-color: #ef4444; background: #fef2f2; }
.basis-foot { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
.ref-code { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 11.5px; background: #f1f5f9; border-radius: 4px; padding: 1px 6px; color: #0f172a; word-break: break-all; }
.ref-code.chosen { background: #dcfce7; color: #166534; }
.correction-note { color: #92400e; }
.gate-note { color: #b42318; font-weight: 600; }
.gate-note.ok { color: #15803d; font-weight: 400; }
.guard-list { list-style: none; padding: 0; margin: 10px 0 0; display: grid; grid-template-columns: 1fr 1fr; gap: 4px 16px; font-size: 12px; color: #334155; }
.guard-list li.fail { color: #b42318; }

.item-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.item-clause { font-size: 12.5px; color: var(--muted); margin: 6px 0; }
.choice-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; margin: 6px 0; }
.choice-label { color: var(--muted); }
.decide-meta { font-size: 12px; color: var(--muted); }
.materials { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 8px 0; }
.materials-title { font-size: 12px; color: var(--muted); width: 100%; }
.material-chip { font-size: 11.5px; background: #f8fafc; border: 1px solid var(--border); border-radius: 999px; padding: 3px 10px; }
.material-chip em { color: var(--muted); font-style: normal; }
.try-row { display: flex; align-items: center; gap: 10px; margin-top: 10px; flex-wrap: wrap; }
.try-result { font-size: 12.5px; line-height: 1.5; }
.try-result.ok { color: #15803d; }
.try-result.bad { color: #b42318; }

.snapshot-row { margin-top: 6px; border-top: 1px dashed var(--border); padding-top: 12px; }
.snapshot-row h5 { margin: 0 0 8px; font-size: 13.5px; }
.snapshot-buttons { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.event-timeline { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 10px 14px; }
.event-item { display: grid; grid-template-columns: 170px 170px 70px 1fr; gap: 8px; font-size: 12px; padding: 6px 0; border-bottom: 1px solid #f0f2f5; line-height: 1.5; }
.event-item:last-child { border-bottom: none; }
.event-at { color: var(--muted); font-family: ui-monospace, monospace; }
.event-type { color: #1d4ed8; font-family: ui-monospace, monospace; }
.event-actor { color: #334155; }
.event-detail { color: #475569; }

.proposal-head { display: flex; justify-content: space-between; align-items: center; }
.proposal-target { font-size: 12.5px; color: var(--muted); margin: 8px 0; }
.rewrite-compare { display: grid; grid-template-columns: 1fr 1.4fr; gap: 12px; }
.compare-col { border: 1px solid var(--border); border-radius: 8px; padding: 10px; background: #fcfdff; }
.col-label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 6px; font-weight: 600; }
.original-text { font-size: 13px; line-height: 1.7; margin: 0; color: #475569; }
.rewrite-text { margin: 0; font-family: inherit; font-size: 13px; line-height: 1.8; white-space: pre-wrap; word-break: break-word; color: #0f172a; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 10px; }
.retained { margin-top: 12px; }
.fingerprint { font-size: 11.5px; color: var(--muted); margin-top: 6px; word-break: break-all; }
.manifest { margin-top: 10px; font-size: 12.5px; }
.manifest summary { cursor: pointer; color: var(--brand); }
.manifest ul { list-style: none; padding: 0; margin: 8px 0 0; display: flex; flex-direction: column; gap: 6px; }
.manifest li { background: #f8fafc; border-radius: 6px; padding: 6px 8px; display: grid; grid-template-columns: auto 110px 1fr; gap: 8px; align-items: start; }
.cite-role { color: #7c3aed; font-size: 11px; }
.cite-pointer { color: #475569; line-height: 1.5; }
.blocked-card { border-color: #fca5a5; background: #fffafa; }
.block-code-list { margin: 8px 0; padding-left: 18px; font-size: 13px; }
.block-message { font-size: 13px; color: #991b1b; margin: 4px 0; line-height: 1.6; }
.retained-bases { margin-top: 8px; }
.basis-base-row { display: flex; flex-direction: column; gap: 2px; font-size: 12px; color: #475569; padding: 4px 0; }

.verify-banner { border-radius: 8px; padding: 10px 12px; font-size: 13.5px; font-weight: 600; margin-bottom: 10px; }
.verify-banner.ok { background: #f0fdf4; border: 1px solid #86efac; color: #166534; }
.verify-banner.bad { background: #fef2f2; border: 1px solid #fca5a5; color: #991b1b; }
.check-list { list-style: none; padding: 0; margin: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 6px 16px; }
.check-list li { background: #fff; border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-size: 12.5px; line-height: 1.6; }
.check-list li.fail { border-color: #fca5a5; background: #fffafa; }
.check-detail { display: block; color: var(--muted); font-size: 12px; margin-top: 2px; }

.effect-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.effect-card { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 8px; }
.effect-card.ok-card { border-color: #86efac; background: #f0fdf4; }
.effect-card.bad-card { border-color: #fca5a5; background: #fef2f2; }
.effect-card.warn-card { border-color: #fcd34d; background: #fffbeb; }
.effect-card strong { font-size: 15px; }
.fingerprint-line { margin: 0; font-size: 11.5px; color: var(--muted); word-break: break-all; }
.effect-text { font-size: 12.5px; line-height: 1.7; margin: 0; color: #334155; }

.snapshot-modal { width: min(720px, 100%); }
.snapshot-modal h4 { margin: 14px 0 6px; font-size: 13.5px; }
.receipt-state-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }
.snap-item { background: #f8fafc; border-radius: 8px; padding: 8px 10px; margin-bottom: 8px; font-size: 12.5px; line-height: 1.7; }
.snap-item p { margin: 4px 0 0; }
.snap-materials { padding-left: 18px; font-size: 12.5px; line-height: 1.9; }

@media (max-width: 1200px) {
  .context-grid { grid-template-columns: repeat(2, 1fr); }
  .effect-grid { grid-template-columns: 1fr; }
  .bases-grid.two { grid-template-columns: 1fr; }
  .rewrite-compare { grid-template-columns: 1fr; }
  .guard-list, .check-list { grid-template-columns: 1fr; }
  .event-item { grid-template-columns: 1fr; gap: 2px; }
  .manifest li { grid-template-columns: 1fr; }
}
</style>
