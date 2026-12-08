import { useEffect, useRef, useState } from 'react';
import { fetchRecords } from '../api';
import { decisionMeta, fmtMoney, formatTs } from '../format';
import type { AuditRecord } from '../types';
import { RecordDetail } from './RecordViews';

interface HistoryPanelProps {
  refreshToken: number;
}

const DECISION_OPTIONS = [
  { value: '', label: '全部决策' },
  { value: 'approve', label: '通过' },
  { value: 'partial', label: '部分核准' },
  { value: 'reject', label: '不予报销' },
  { value: 'manual_review', label: '待人工复核' },
];

export default function HistoryPanel({ refreshToken }: HistoryPanelProps) {
  const [open, setOpen] = useState(true);
  const [keyword, setKeyword] = useState('');
  const [decision, setDecision] = useState('');
  const [records, setRecords] = useState<AuditRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const requestId = useRef(0);
  const filtersRef = useRef({ keyword: '', decision: '' });

  const load = async (kw: string, dec: string) => {
    const current = ++requestId.current;
    setLoading(true);
    setError('');
    try {
      const list = await fetchRecords(kw.trim(), dec);
      if (current !== requestId.current) return;
      setRecords(list);
    } catch (err) {
      if (current !== requestId.current) return;
      setError(err instanceof Error ? err.message : '加载历史记录失败');
      setRecords([]);
    } finally {
      if (current === requestId.current) setLoading(false);
    }
  };

  useEffect(() => {
    // 首屏与提交成功后刷新，沿用当前搜索/过滤条件
    void load(filtersRef.current.keyword, filtersRef.current.decision);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshToken]);

  return (
    <section className="card history-card" id="history">
      <div className="section-head">
        <span className="step-index neutral">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" aria-hidden="true">
            <path d="M4 6h16M4 12h16M4 18h10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </span>
        <div>
          <h2>历史审核记录</h2>
          <p>支持关键词检索、按决策过滤，点击记录可展开核定详情。</p>
        </div>
        <button type="button" className="btn btn-subtle btn-sm section-action" onClick={() => setOpen((value) => !value)}>
          {open ? '收起' : '展开'}
        </button>
      </div>

      {open ? (
        <>
          <form
            className="history-toolbar"
            onSubmit={(event) => {
              event.preventDefault();
              void load(keyword, decision);
            }}
          >
            <input
              type="search"
              value={keyword}
              onChange={(event) => {
                setKeyword(event.target.value);
                filtersRef.current.keyword = event.target.value;
              }}
              placeholder="搜索 事由 / 摘要 / 条目描述…"
              aria-label="搜索历史记录"
            />
            <select
              value={decision}
              onChange={(event) => {
                setDecision(event.target.value);
                filtersRef.current.decision = event.target.value;
                void load(filtersRef.current.keyword, event.target.value);
              }}
              aria-label="按决策过滤"
            >
              {DECISION_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <button type="submit" className="btn btn-primary btn-sm">
              检索
            </button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => void load(keyword, decision)}>
              刷新
            </button>
          </form>

          {error ? <div className="inline-alert error">{error}</div> : null}

          <div className="history-list">
            {loading ? <div className="empty-state">正在加载审核记录…</div> : null}
            {!loading && !error && records.length === 0 ? (
              <div className="empty-state">暂无匹配的审核记录</div>
            ) : null}
            {!loading &&
              records.map((record) => {
                const meta = decisionMeta(record.decision);
                const expanded = expandedId === record.id;
                return (
                  <div className={`history-item ${expanded ? 'is-open' : ''}`} key={record.id}>
                    <button
                      type="button"
                      className="history-row"
                      onClick={() => setExpandedId(expanded ? null : record.id)}
                      aria-expanded={expanded}
                    >
                      <span className={`decision-pill tone-${meta.tone}`}>{meta.short}</span>
                      <span className="history-main">
                        <span className="history-title">{record.purpose || '（未填事由）'}</span>
                        <span className="history-sub">{record.summary || '—'}</span>
                      </span>
                      <span className="history-amount">
                        ¥{fmtMoney(record.approved_amount)}
                        <span className="history-amount-claimed"> / ¥{fmtMoney(record.claimed_amount)}</span>
                      </span>
                      <span className="history-time">{formatTs(record.ts)}</span>
                      <span className={`chevron ${expanded ? 'is-open' : ''}`} aria-hidden="true">
                        <svg viewBox="0 0 16 16" width="12" height="12" fill="none">
                          <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                        </svg>
                      </span>
                    </button>
                    {expanded ? <RecordDetail record={record} /> : null}
                  </div>
                );
              })}
          </div>
        </>
      ) : null}
    </section>
  );
}
