import type {
  AskStreamEvent,
  AuditRecord,
  ClaimItemPayload,
  RecordsResponse,
  ReimburseResponse,
  SetupPayload,
  SetupResponse,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? '';

async function readJson<T>(res: Response): Promise<T> {
  const text = await res.text();
  if (!text) return {} as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error(`响应解析失败（HTTP ${res.status}）`);
  }
}

export interface SubmitClaimPayload {
  files: File[];
  purpose: string;
  employeeId: string;
  claimedTotal: string;
  items: ClaimItemPayload[];
}

export async function submitClaim(payload: SubmitClaimPayload): Promise<ReimburseResponse> {
  const form = new FormData();
  payload.files.forEach((file) => form.append('files', file, file.name));
  form.append('purpose', payload.purpose);
  if (payload.employeeId) form.append('employee_id', payload.employeeId);
  if (payload.claimedTotal) form.append('claimed_total', payload.claimedTotal);
  if (payload.items.length) form.append('items_json', JSON.stringify(payload.items));

  const res = await fetch(`${API_BASE}/v1/reimburse`, { method: 'POST', body: form });
  const json = await readJson<ReimburseResponse>(res);
  if (!res.ok && !json.error) {
    throw new Error(`审核请求失败（HTTP ${res.status}）`);
  }
  return json;
}

export async function fetchRecords(keyword = '', decision = ''): Promise<AuditRecord[]> {
  const params = new URLSearchParams({
    keyword,
    decision,
    limit: '100',
  });
  const res = await fetch(`${API_BASE}/v1/reimburse/records?${params.toString()}`);
  const json = await readJson<RecordsResponse>(res);
  if (!json.ok) throw new Error(json.error || `加载历史记录失败（HTTP ${res.status}）`);
  return json.records ?? [];
}

export async function saveSetup(payload: SetupPayload): Promise<SetupResponse> {
  const res = await fetch(`${API_BASE}/setup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const json = await readJson<SetupResponse>(res);
  if (!res.ok || json.ok === false) {
    throw new Error(json.detail || json.error || `保存失败（HTTP ${res.status}）`);
  }
  return json;
}

export interface AskStreamHandlers {
  onMeta?: (event: Extract<AskStreamEvent, { type: 'meta' }>) => void;
  onDelta?: (text: string) => void;
  onDone?: (event: Extract<AskStreamEvent, { type: 'done' }>) => void;
  onError?: (message: string) => void;
}

/**
 * 智能问答流式接口：后端返回 NDJSON（每行一个 JSON），不是 SSE。
 * 使用 fetch + ReadableStream 按 \n 切分解析，支持 AbortController 中途停止。
 */
export async function streamAsk(
  question: string,
  context: Record<string, unknown>,
  handlers: AskStreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_BASE}/v1/reimburse/ask_system/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, context }),
    signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`智能问答请求失败（HTTP ${res.status}）`);
  }

  const dispatch = (line: string) => {
    let event: AskStreamEvent;
    try {
      event = JSON.parse(line) as AskStreamEvent;
    } catch {
      return;
    }
    switch (event.type) {
      case 'meta':
        handlers.onMeta?.(event);
        break;
      case 'delta':
        handlers.onDelta?.(event.text ?? '');
        break;
      case 'done':
        handlers.onDone?.(event);
        break;
      case 'error':
        handlers.onError?.(event.message || '生成失败');
        break;
      default:
        break;
    }
  };

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let newline = buffer.indexOf('\n');
    while (newline >= 0) {
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      if (line) dispatch(line);
      newline = buffer.indexOf('\n');
    }
  }
  const tail = buffer.trim();
  if (tail) dispatch(tail);
}
