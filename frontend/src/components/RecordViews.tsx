import { fmtMoney, issueCodeText, severityText } from '../format';
import type { AdjudicationItem, AuditRecord, Issue } from '../types';

export function ItemAdjudicationList({ items }: { items: AdjudicationItem[] }) {
  if (!items.length) {
    return <div className="empty-state">暂无逐条核定数据</div>;
  }
  return (
    <ul className="adjudication-list">
      {items.map((item, index) => (
        <li className={`adjudication-row tone-${item.decision}`} key={`${item.desc}-${index}`}>
          <span className={`decision-chip tone-${item.decision}`}>{decisionShort(item.decision)}</span>
          <span className="adjudication-main">
            <span className="adjudication-desc">{item.desc || '（未填描述）'}</span>
            <span className="adjudication-sub">
              {[item.category, item.city, item.date].filter(Boolean).join(' · ') || '—'}
            </span>
          </span>
          <span className="adjudication-amounts">
            <span className="amount-claimed">¥{fmtMoney(item.amount)}</span>
            <span className="amount-arrow">→</span>
            <span className="amount-approved">¥{fmtMoney(item.approved)}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

export function IssueList({ issues }: { issues: Issue[] }) {
  if (!issues.length) {
    return <div className="empty-state success">未命中任何问题或规则，符合报销标准</div>;
  }
  return (
    <ul className="issue-list">
      {issues.map((issue, index) => (
        <li className="issue-row" key={`${issue.issue_code}-${index}`}>
          <span className={`severity-badge severity-${issue.severity}`}>{severityText(issue.severity)}</span>
          <span className="issue-code" title={issue.issue_code}>
            {issueCodeText(issue.issue_code)}
          </span>
          <span className="issue-text">{issue.description || '—'}</span>
        </li>
      ))}
    </ul>
  );
}

export function RecordDetail({ record }: { record: AuditRecord }) {
  return (
    <div className="record-detail">
      <div className="record-detail-head">
        <span className={`decision-chip tone-${record.decision}`}>{decisionShort(record.decision)}</span>
        <span className="record-detail-amount">
          核定 ¥{fmtMoney(record.approved_amount)} · 拒报 ¥{fmtMoney(record.rejected_amount)}
        </span>
        <span className="record-detail-meta">
          申报 ¥{fmtMoney(record.claimed_amount)} · 发现 {record.issue_count ?? 0} 项问题 ·{' '}
          {record.llm_used ? '经语义复核' : '规则引擎判定'}
        </span>
      </div>
      {record.summary ? <p className="record-summary">{record.summary}</p> : null}
      {record.items_adjudication?.length ? (
        <div className="record-block">
          <h4>逐条核定</h4>
          <ItemAdjudicationList items={record.items_adjudication} />
        </div>
      ) : null}
      {record.issues?.length ? (
        <div className="record-block">
          <h4>命中的规则与问题</h4>
          <IssueList issues={record.issues} />
        </div>
      ) : null}
    </div>
  );
}

function decisionShort(decision: string): string {
  return (
    {
      approve: '批准',
      partial: '部分',
      reject: '拒报',
      manual_review: '人工',
    }[decision] ?? decision
  );
}
