import type { Decision, Severity } from './types';

export interface DecisionMeta {
  label: string;
  short: string;
  icon: string;
  tone: 'approve' | 'partial' | 'reject' | 'manual_review';
}

const DECISION_MAP: Record<string, DecisionMeta> = {
  approve: { label: '审核通过', short: '通过', icon: '✓', tone: 'approve' },
  partial: { label: '部分核准', short: '部分', icon: '±', tone: 'partial' },
  reject: { label: '不予报销', short: '拒报', icon: '✕', tone: 'reject' },
  manual_review: { label: '待人工复核', short: '人工', icon: '?', tone: 'manual_review' },
};

export function decisionMeta(decision: Decision | undefined): DecisionMeta {
  return DECISION_MAP[decision ?? ''] ?? DECISION_MAP.manual_review;
}

const ISSUE_CODE_TEXT: Record<string, string> = {
  LODGING_OVER_CAP: '住宿超标',
  NO_ITEMIZATION: '未列明细',
  MEAL_OVER_DAILY: '餐饮每日超额',
  MEAL_OVERRUN_SEGMENT: '单笔餐饮超限',
  AIRLINE_HIGH_END: '机票超标',
  TAXI_OVER_CAP: '出租超限',
  NON_REIMBURSABLE: '不可报销项',
  PERSONAL_ITEM: '疑似个人消费',
  VAGUE_ITEMIZATION: '明细笼统',
  BLACKLISTED_SUPPLIER: '黑名单供应商',
  DUPLICATE_INVOICE: '发票重复',
  PAST_WINDOW: '超出报销期',
  BAD_DATE: '日期异常',
  LLM_ARBITRATE: '语义复核',
  LLM_FALLBACK_FAIL: '兜底待人工',
};

export function issueCodeText(code: string): string {
  return ISSUE_CODE_TEXT[code] || code || '';
}

const SEVERITY_TEXT: Record<string, string> = {
  high: '高风险',
  medium: '中风险',
  low: '低风险',
};

export function severityText(severity: Severity): string {
  return SEVERITY_TEXT[severity] || severity || '';
}

export function fmtMoney(value: number | null | undefined): string {
  return (Number(value) || 0).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function formatTs(ts: string | undefined): string {
  if (!ts) return '';
  return ts.slice(5, 16).replace('T', ' ');
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export const CATEGORIES = [
  '其他',
  '住宿',
  '餐饮',
  '交通-航空',
  '交通-出租',
  '交通',
  '礼品',
  '个人消费',
  '娱乐消费',
  '罚款',
];

export function todayISO(): string {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}
