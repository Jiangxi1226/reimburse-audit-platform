import { useEffect, useRef, useState } from 'react';
import { streamAsk } from '../api';
import { decisionMeta, fmtMoney, formatTs } from '../format';
import type { AuditRecord } from '../types';
import { RecordDetail } from './RecordViews';

interface QADrawerProps {
  open: boolean;
  onClose: () => void;
}

interface ChatMessage {
  id: number;
  role: 'user' | 'bot';
  text: string;
  records?: AuditRecord[];
  streaming?: boolean;
  error?: string;
}

let messageSeq = 0;

const GREETING =
  '你好，我是报销智能助手。我会先检索已审核的记录，再基于真实数据回答，结论可核验。';

export default function QADrawer({ open, onClose }: QADrawerProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: ++messageSeq, role: 'bot', text: GREETING },
  ]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);
  const contextRef = useRef<Record<string, unknown>>({});
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      window.setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    const node = listRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages, open]);

  const updateMessage = (id: number, patch: Partial<ChatMessage>) => {
    setMessages((prev) => prev.map((message) => (message.id === id ? { ...message, ...patch } : message)));
  };

  const send = async () => {
    const question = input.trim();
    if (!question || busy) return;

    const botId = ++messageSeq;
    setMessages((prev) => [
      ...prev,
      { id: ++messageSeq, role: 'user', text: question },
      { id: botId, role: 'bot', text: '', streaming: true },
    ]);
    setInput('');
    setBusy(true);

    const controller = new AbortController();
    controllerRef.current = controller;
    let answer = '';
    let records: AuditRecord[] = [];

    try {
      await streamAsk(
        question,
        contextRef.current,
        {
          onMeta: (event) => {
            contextRef.current = event.context ?? {};
            records = event.records ?? [];
            answer = event.answer_prefix ?? '';
            updateMessage(botId, { text: answer, records, streaming: true });
          },
          onDelta: (text) => {
            answer += text;
            updateMessage(botId, { text: answer });
          },
          onDone: (event) => {
            if (typeof event.answer === 'string') answer = event.answer;
            if (Array.isArray(event.records)) records = event.records;
            updateMessage(botId, { text: answer, records, streaming: false });
          },
          onError: (message) => {
            updateMessage(botId, { error: message, streaming: false });
          },
        },
        controller.signal,
      );
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        updateMessage(botId, { error: '（已停止生成）', streaming: false });
      } else {
        const message = err instanceof Error ? err.message : '请求失败';
        updateMessage(botId, { error: message, streaming: false });
      }
    } finally {
      controllerRef.current = null;
      setBusy(false);
      updateMessage(botId, { streaming: false });
    }
  };

  const stop = () => {
    controllerRef.current?.abort();
  };

  return (
    <>
      <div className={`drawer-overlay ${open ? 'is-open' : ''}`} onMouseDown={onClose} aria-hidden={!open} />
      <aside className={`qa-drawer ${open ? 'is-open' : ''}`} aria-hidden={!open} aria-label="智能问答">
        <div className="qa-header">
          <div>
            <h2>智能问答</h2>
            <p>对全部审核记录做查询、统计与解释，结论来自真实数据</p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="关闭智能问答">
            ✕
          </button>
        </div>

        <div className="qa-messages" ref={listRef}>
          {messages.map((message) => (
            <div className={`qa-message ${message.role}`} key={message.id}>
              <div className="qa-bubble">
                {message.text ? <span className="qa-text">{message.text}</span> : null}
                {message.streaming && !message.text ? (
                  <span className="typing" aria-label="思考中">
                    <span />
                    <span />
                    <span />
                  </span>
                ) : null}
                {message.streaming && message.text ? <span className="typing-caret" aria-hidden="true" /> : null}
                {message.error ? <span className="qa-error">{message.error}</span> : null}
                {message.role === 'bot' && message.records && message.records.length > 0 ? (
                  <details className="qa-sources">
                    <summary>{message.records.length} 条来源记录（点击核验）</summary>
                    <div className="qa-source-list">
                      {message.records.map((record) => (
                        <QASourceRecord record={record} key={record.id} />
                      ))}
                    </div>
                  </details>
                ) : null}
              </div>
            </div>
          ))}
        </div>

        <div className="qa-composer">
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
                event.preventDefault();
                void send();
              }
            }}
            placeholder="输入你的问题，如：上个月有哪些住宿超标？"
            disabled={busy}
            aria-label="输入问题"
          />
          {busy ? (
            <button type="button" className="btn btn-ghost" onClick={stop}>
              停止
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => void send()} disabled={!input.trim()}>
              发送
            </button>
          )}
        </div>
      </aside>
    </>
  );
}

function QASourceRecord({ record }: { record: AuditRecord }) {
  const [expanded, setExpanded] = useState(false);
  const meta = decisionMeta(record.decision);
  return (
    <div className="qa-source">
      <button
        type="button"
        className="qa-source-row"
        onClick={() => setExpanded((value) => !value)}
        aria-expanded={expanded}
      >
        <span className={`decision-pill tone-${meta.tone}`}>{meta.short}</span>
        <span className="qa-source-title">{record.purpose || '（未填事由）'}</span>
        <span className="qa-source-amount">¥{fmtMoney(record.approved_amount)}</span>
        <span className="qa-source-time">{formatTs(record.ts)}</span>
      </button>
      {expanded ? <RecordDetail record={record} /> : null}
    </div>
  );
}
