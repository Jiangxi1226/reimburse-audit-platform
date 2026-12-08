export type Decision = 'approve' | 'partial' | 'reject' | 'manual_review' | string;

export type Severity = 'high' | 'medium' | 'low' | string;

export interface Issue {
  severity: Severity;
  issue_code: string;
  description: string;
}

export interface AdjudicationItem {
  desc: string;
  category?: string;
  date?: string;
  city?: string;
  amount: number;
  approved: number;
  decision: Decision;
  invoice_no?: string;
  supplier?: string;
}

export interface Verdict {
  decision: Decision;
  summary: string;
  claimed_amount: number;
  approved_amount: number;
  rejected_amount: number;
  items_adjudication: AdjudicationItem[];
  issues: Issue[];
  policy_references: string[];
  purpose?: string;
}

export interface ReimburseData {
  verdict: Verdict;
  llm_used: boolean;
  server_elapsed_ms: number;
  record_id?: string;
}

export interface ReimburseResponse {
  ok: boolean;
  data?: ReimburseData;
  error?: string;
}

export interface AuditRecord {
  id: string;
  ts: string;
  purpose: string;
  decision: Decision;
  summary: string;
  claimed_amount: number;
  approved_amount: number;
  rejected_amount: number;
  issue_count: number;
  llm_used: boolean;
  items_adjudication: AdjudicationItem[];
  issues: Issue[];
}

export interface RecordsResponse {
  ok: boolean;
  records: AuditRecord[];
  total?: number;
  error?: string;
}

export interface ClaimItemPayload {
  category?: string;
  date?: string;
  desc?: string;
  amount?: number;
  city?: string;
  invoice_no?: string;
  supplier?: string;
}

export interface SetupPayload {
  LLM_API_KEY: string;
  LLM_BASE_URL: string;
  LLM_TEXT_MODEL: string;
  LLM_IMAGE_MODEL: string;
}

export interface SetupResponse {
  ok?: boolean;
  configured?: boolean;
  detail?: string;
  error?: string;
}

export interface AskMetaEvent {
  type: 'meta';
  records: AuditRecord[];
  context: Record<string, unknown>;
  answer_prefix?: string;
  llm_used?: boolean;
  intent?: string[];
  stats?: Record<string, unknown>;
}

export interface AskDeltaEvent {
  type: 'delta';
  text: string;
}

export interface AskDoneEvent {
  type: 'done';
  answer: string;
  records?: AuditRecord[];
  llm_used?: boolean;
}

export interface AskErrorEvent {
  type: 'error';
  message: string;
}

export type AskStreamEvent = AskMetaEvent | AskDeltaEvent | AskDoneEvent | AskErrorEvent;
