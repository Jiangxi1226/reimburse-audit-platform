import { decisionMeta, fmtMoney } from '../format';
import type { ReimburseData } from '../types';
import { IssueList, ItemAdjudicationList } from './RecordViews';

export default function ResultCard({ data }: { data: ReimburseData }) {
  const verdict = data.verdict;
  const meta = decisionMeta(verdict.decision);
  const claimed = Number(verdict.claimed_amount) || 0;
  const approved = Number(verdict.approved_amount) || 0;
  const rejected = Number(verdict.rejected_amount) || 0;
  const base = claimed > 0 ? claimed : 1;
  const approvedPct = Math.min(100, Math.max(0, (approved / base) * 100));
  const rejectedPct = Math.min(100, Math.max(0, (rejected / base) * 100));
  const items = verdict.items_adjudication ?? [];
  const issues = verdict.issues ?? [];

  return (
    <section className="card result-card" id="audit-result">
      <div className="section-head">
        <span className="step-index success">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" aria-hidden="true">
            <path
              d="M5 12.5l4.5 4.5L19 7.5"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </span>
        <div>
          <h2>审核结论</h2>
          <p>规则引擎逐条核定结果，供财务复核参考。</p>
        </div>
      </div>

      <div className={`decision-banner tone-${meta.tone}`}>
        <span className="decision-icon" aria-hidden="true">
          {meta.icon}
        </span>
        <div className="decision-body">
          <h3>{meta.label}</h3>
          <p>{verdict.summary || '—'}</p>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi">
          <span className="kpi-label">申报核定额</span>
          <span className="kpi-value">¥{fmtMoney(claimed)}</span>
          <span className="kpi-note">本次申报总额</span>
        </div>
        <div className="kpi">
          <span className="kpi-label">可核准</span>
          <span className="kpi-value tone-text-approve">¥{fmtMoney(approved)}</span>
          <span className="kpi-bar">
            <span className="kpi-fill fill-approve" style={{ width: `${approvedPct}%` }} />
          </span>
          <span className="kpi-note">占申报 {approvedPct.toFixed(0)}%</span>
        </div>
        <div className="kpi">
          <span className="kpi-label">不予报销</span>
          <span className="kpi-value tone-text-reject">¥{fmtMoney(rejected)}</span>
          <span className="kpi-bar">
            <span className="kpi-fill fill-reject" style={{ width: `${rejectedPct}%` }} />
          </span>
          <span className="kpi-note">占申报 {rejectedPct.toFixed(0)}%</span>
        </div>
      </div>

      <div className="result-block">
        <h4 className="block-title">逐条核定</h4>
        <ItemAdjudicationList items={items} />
      </div>

      <div className="result-block">
        <h4 className="block-title">命中的规则与问题</h4>
        <IssueList issues={issues} />
      </div>

      <dl className="result-meta">
        <div>
          <dt>处理方式</dt>
          <dd>{data.llm_used ? '调用 LLM 兜底（语义模糊）' : '全规则引擎判定'}</dd>
        </div>
        <div>
          <dt>服务耗时</dt>
          <dd>{Math.round(Number(data.server_elapsed_ms) || 0)} ms</dd>
        </div>
        <div>
          <dt>条目数</dt>
          <dd>{items.length}</dd>
        </div>
        <div>
          <dt>命中规则</dt>
          <dd>{(verdict.policy_references ?? []).join(', ') || '无'}</dd>
        </div>
        <div>
          <dt>报销事由</dt>
          <dd>{verdict.purpose || '—'}</dd>
        </div>
        {data.record_id ? (
          <div>
            <dt>记录编号</dt>
            <dd className="mono">{data.record_id}</dd>
          </div>
        ) : null}
      </dl>
    </section>
  );
}
