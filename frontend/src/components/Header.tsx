interface HeaderProps {
  apiConfigured: boolean;
  onOpenSettings: () => void;
  onOpenQA: () => void;
}

export default function Header({ apiConfigured, onOpenSettings, onOpenQA }: HeaderProps) {
  return (
    <header className="app-header">
      <div className="app-header-inner">
        <div className="brand">
          <span className="brand-logo" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="24" height="24" fill="none">
              <path
                d="M6 4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V19l-2-1.4-1 .8-1 .8-1-.9-1-.7-1 .8L11 19l-1-.8-1-.7-1 .9L7 18.4V4.5z"
                fill="#fff"
              />
              <path
                d="M9.5 7.5l2.5 3 2.5-3M12 10.5v3M9.5 13.5h5"
                stroke="#2457d6"
                strokeWidth="1.4"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </span>
          <span className="brand-text">
            <strong>财务报销审核平台</strong>
            <small>规则引擎为主 · LLM 语义兜底 · 全流程留痕</small>
          </span>
        </div>

        <div className="header-actions">
          <span className="live-badge">
            <span className="pulse-dot" />
            规则引擎就绪
          </span>
          <button type="button" className="btn btn-primary btn-sm" onClick={onOpenQA}>
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" aria-hidden="true">
              <path
                d="M21 12a8 8 0 0 1-8 8H7l-4 2 1.2-4.2A8 8 0 1 1 21 12z"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
              <path d="M9 11h6M9 14h4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
            智能问答
          </button>
          <button
            type="button"
            className={`btn btn-ghost btn-sm ${apiConfigured ? '' : 'is-warning'}`}
            onClick={onOpenSettings}
            title="设置 API 密钥与模型"
          >
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" aria-hidden="true">
              <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="1.7" />
              <path
                d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09a1.7 1.7 0 0 0-1.1-1.55 1.7 1.7 0 0 0-1.88.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6h.01a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1 1.55 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9v.01a1.7 1.7 0 0 0 1.55 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1z"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinejoin="round"
              />
            </svg>
            API 配置
          </button>
        </div>
      </div>
    </header>
  );
}
