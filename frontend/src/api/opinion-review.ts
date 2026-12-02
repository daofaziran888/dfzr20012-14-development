/** 外聘意见矛盾引文复核专用接口封装。 */
import { fetchJson, request } from './client'

export const REVIEW_RECORD_ID = 'SEL-RV-2026-1128-01'
export const CORRECTION_REPORT_ID = 'RPT-ZY-20261128-V2CORR'

export interface CitationSide {
  citation_id: string
  ref: string
  pointer: string
  report_id: string
  firm: string
  report_title: string
  doc_number: string
  version: string
  version_kind: string
  issued_at: string
  sequence: number
  report_status: string
  paragraph_id: string
  paragraph_no: string
  section: string
  paragraph_title: string
  topic_id: string
  topic_title: string
  clause_refs: string[]
  law_refs: string[]
  stance_code: string
  stance_family: string
  stance_label: string
  conclusion: string
  conclusion_sha256: string
  corrects_paragraph_id?: string | null
  receipt_status: 'signed' | 'unsigned' | 'superseded' | string
  receipt_label: string
  signed_by?: string | null
  signed_at?: string | null
  unsigned_correction: boolean
  confirmation_eligible: boolean
  is_later_version: boolean
}

export interface Guard {
  code: string
  label?: string
  passed: boolean
  message: string
}

export interface TopicView {
  topic_id: string
  topic_title: string
  contract_clauses: string[]
  relation: 'contradictory' | 'consistent' | 'single' | string
  relation_label: string
  resolution: string
  selection_status: string | null
  selection_reason?: string
  selected_citation_ref: string | null
  sides: CitationSide[]
  guards: Guard[]
}

export interface ContradictionView {
  view_id: string
  review_id: string
  review_title: string
  generated_at: string
  input_report_ids: string[]
  unsigned_correction_present: boolean
  summary: {
    topic_count: number
    contradictory_count: number
    consistent_count: number
    citation_count: number
    unresolved_contradiction_count: number
  }
  topics: TopicView[]
  global_guards: Guard[]
}

export interface ContradictionViewResponse {
  view: ContradictionView
  markdown: string
}

export interface MaterialAtTime {
  ref: string
  label: string
  state: string
}

export interface SelectionItem {
  argument_id: string
  title: string
  topic_id: string
  contract_clause?: string
  status: 'confirmed' | 'pending' | string
  confirmed?: boolean
  chosen_citation: string | null
  candidate_citations: string[]
  opposition?: boolean
  source_artifact?: string
  reason: string
  materials_at_time: MaterialAtTime[]
  decided_by?: string | null
  decided_at?: string | null
}

export interface RecordEvent {
  at: string
  type: string
  actor: string
  argument_id?: string
  report_id?: string
  round?: string
  detail: string
}

export interface Snapshot {
  round: string
  at: string
  label: string
  trigger_event?: string
  receipt_states: Record<string, string>
  items: SelectionItem[]
  events: RecordEvent[]
  materials: MaterialAtTime[]
}

export interface SelectionRecord {
  id: number
  登记编号: string
  review_id: string
  合同名称: string
  负责人: string
  phase: string
  created_at: string
  updated_at: string
  items: SelectionItem[]
  events: RecordEvent[]
  snapshots: Snapshot[]
}

export interface CitationManifestEntry {
  ref: string
  kind: string
  role?: string
  pointer: string
  version?: string
  paragraph_id?: string
  conclusion?: string
  conclusion_sha256?: string
  [key: string]: unknown
}

export interface CorrectionProposal {
  proposal_id: string
  argument_id: string
  argument_name: string
  topic_id: string
  adoptable: boolean
  selection_record_id: string
  confirmed_by?: string
  confirmed_at?: string
  source_artifact?: string
  target_draft_id: string
  target_draft_title: string
  target_section?: { section_id: string; argument_id: string; title: string; original_text: string }
  original_text: string
  rewrite_text: string
  rewrite_anchors: string[]
  primary_citation: string
  retained_conclusion: string
  conclusion_sha256: string
  citation_manifest: CitationManifestEntry[]
  basis_fingerprint: string
  generated_at: string
  risk_note: string
  footnote: string
}

export interface BlockedArgument {
  argument_id: string
  title: string
  topic_id: string
  adoptable: boolean
  block_codes: string[]
  block_messages: string[]
  selection_status: string
  reason: string
  target_section?: { section_id: string; title: string; original_text: string }
  retained_bases: { ref: string; pointer: string }[]
}

export interface ProposalSet {
  record_id: string
  generated_at: string
  proposals: CorrectionProposal[]
  blocked: BlockedArgument[]
  adoptable_count: number
  blocked_count: number
  basis_fingerprint: string | null
}

export interface VerificationCheck {
  code: string
  label: string
  passed: boolean
  detail: string
}

export interface Verification {
  ok: boolean
  verified_at: string
  submission_id: number
  submission_code: string
  passed_count: number
  failed_count: number
  checks: VerificationCheck[]
}

export interface AdoptedItem {
  proposal_id: string
  argument_id: string
  replacement_id: number
  replacement_code: string
  replacement_status: string
  approval_id: number | null
  approval_code: string | null
  submission_id: number
  submission_code: string
  verification_ok: boolean
  verification: Verification
  basis_fingerprint: string
}

export interface AdoptionResult {
  ok: boolean
  message: string
  record_id: string
  proposal_set: ProposalSet
  adopted: AdoptedItem[]
  rejected: {
    argument_id: string
    title: string
    block_codes: string[]
    block_messages: string[]
    retained_bases: { ref: string; pointer: string }[]
  }[]
}

export interface SignResult {
  ok: boolean
  sign_result: {
    already_signed?: boolean
    before?: string
    after?: string
    receipt?: { report_id: string; receipt_status: string; signed_by?: string | null; signed_at?: string | null }
    snapshot_round?: string
  }
  view_summary: ContradictionView['summary']
  unsigned_correction_present: boolean
  record: SelectionRecord
}

export interface BasisEffect {
  checked_at: string
  same_selection_record_id: string
  compensation_basis_fingerprint_t0: string
  compensation_basis_fingerprint_t1: string
  compensation_basis_changed: boolean
  effective_effect: string
  correction_receipt: {
    report_id: string
    before: string
    after: string
    paragraph_content_sha256: string
    content_changed_by_signing: boolean
  }
  termination_after_sign: {
    selection_status: string
    view_relation: string
    resolution: string
    both_bases_retained: boolean
    note: string
  }
  t0_snapshot_still_queryable: boolean
  t0_snapshot_correction_state: string
}

async function postJson<T>(path: string, body: Record<string, unknown> = {}): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  if (!response.ok) {
    let detail = `接口返回 ${response.status}`
    try {
      const data = await response.json() as { detail?: string }
      if (data.detail) detail = data.detail
    } catch {
      /* 忽略非 JSON 错误体 */
    }
    throw new Error(detail)
  }
  return (await response.json()) as T
}

export const opinionReviewApi = {
  contradictionView: () =>
    fetchJson<ContradictionViewResponse>('/api/opinion-review/contradiction-view'),
  record: (recordId: string) =>
    fetchJson<SelectionRecord>(`/api/opinion-review/records/${recordId}`),
  snapshot: (recordId: string, round: string) =>
    fetchJson<Snapshot>(`/api/opinion-review/records/${recordId}/snapshots/${encodeURIComponent(round)}`),
  generate: (recordId: string) =>
    postJson<ProposalSet>(`/api/opinion-review/records/${recordId}/generate`, { actor: '周明' }),
  adopt: (recordId: string, actor = '周明') =>
    postJson<AdoptionResult>(`/api/opinion-review/records/${recordId}/adopt`, { actor }),
  adoptArgument: (recordId: string, argumentId: string) =>
    postJson<{ ok: boolean; code?: string; message: string }>(
      `/api/opinion-review/records/${recordId}/adopt-argument`,
      { argument_id: argumentId, actor: '周明' },
    ),
  signCorrection: (reportId: string, signedBy = '周明') =>
    postJson<SignResult>(`/api/opinion-review/reports/${reportId}/sign`, { signed_by: signedBy }),
  verifySubmission: (submissionId: number | string) =>
    fetchJson<Verification>(`/api/opinion-review/submissions/${submissionId}/verify`),
  basisEffect: (recordId: string) =>
    fetchJson<BasisEffect>(`/api/opinion-review/records/${recordId}/basis-effect`),
}
