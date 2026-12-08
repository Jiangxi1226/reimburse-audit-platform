import { useEffect, useRef, useState } from 'react';
import ApiSettingsDialog from './components/ApiSettingsDialog';
import ClaimInfoSection from './components/ClaimInfoSection';
import ConfirmDialog from './components/ConfirmDialog';
import Header from './components/Header';
import HistoryPanel from './components/HistoryPanel';
import ItemsSection, { type ItemDraft } from './components/ItemsSection';
import QADrawer from './components/QADrawer';
import ResultCard from './components/ResultCard';
import UploadSection from './components/UploadSection';
import { submitClaim } from './api';
import { todayISO } from './format';
import type { ClaimItemPayload, ReimburseData } from './types';

const ACCEPT_RE = /\.(png|jpe?g|pdf)$/i;
const MAX_FILE_SIZE = 20 * 1024 * 1024;
const API_CONFIG_KEY = 'reimburse_api_configured';

let itemSeq = 0;

function makeItem(overrides: Partial<ItemDraft> = {}): ItemDraft {
  itemSeq += 1;
  return {
    id: itemSeq,
    category: '餐饮',
    date: todayISO(),
    desc: '',
    amount: '',
    city: '',
    ...overrides,
  };
}

type ToastType = 'error' | 'success' | 'info';

interface Toast {
  type: ToastType;
  text: string;
}

interface ValidationResult {
  ok: boolean;
  error: string;
  items: ClaimItemPayload[];
}

export default function App() {
  const [files, setFiles] = useState<File[]>([]);
  const [purpose, setPurpose] = useState('');
  const [employeeId, setEmployeeId] = useState('');
  const [claimedTotal, setClaimedTotal] = useState('');
  const [items, setItems] = useState<ItemDraft[]>([
    makeItem({ category: '餐饮', desc: '晚餐商务宴请', amount: '250' }),
  ]);

  const [submitting, setSubmitting] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [pendingItems, setPendingItems] = useState<ClaimItemPayload[]>([]);
  const [result, setResult] = useState<ReimburseData | null>(null);
  const [historyToken, setHistoryToken] = useState(0);

  const [qaOpen, setQaOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [apiConfigured, setApiConfigured] = useState(() => {
    try {
      return localStorage.getItem(API_CONFIG_KEY) === '1';
    } catch {
      return false;
    }
  });

  const [toast, setToast] = useState<Toast | null>(null);
  const toastTimer = useRef<number | undefined>(undefined);

  useEffect(() => {
    return () => window.clearTimeout(toastTimer.current);
  }, []);

  useEffect(() => {
    if (!result) return;
    const node = document.getElementById('audit-result');
    node?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [result]);

  const notify = (type: ToastType, text: string) => {
    setToast({ type, text });
    window.clearTimeout(toastTimer.current);
    if (type !== 'error') {
      toastTimer.current = window.setTimeout(() => setToast(null), 6000);
    }
  };

  const addFiles = (incoming: File[]) => {
    const accepted: File[] = [];
    incoming.forEach((file) => {
      if (!ACCEPT_RE.test(file.name)) {
        notify('error', `仅支持 png / jpg / jpeg / pdf：${file.name}`);
        return;
      }
      if (file.size > MAX_FILE_SIZE) {
        notify('error', `单文件需小于 20MB：${file.name}`);
        return;
      }
      accepted.push(file);
    });
    if (accepted.length) {
      setFiles((prev) => [...prev, ...accepted]);
    }
  };

  const collectItems = (): ClaimItemPayload[] =>
    items
      .map((item) => {
        const payload: ClaimItemPayload = {};
        if (item.category) payload.category = item.category;
        if (item.date) payload.date = item.date;
        if (item.desc.trim()) payload.desc = item.desc.trim();
        if (item.city.trim()) payload.city = item.city.trim();
        const amount = Number(item.amount);
        if (item.amount !== '' && Number.isFinite(amount)) payload.amount = amount;
        return payload;
      })
      .filter(
        (item) =>
          typeof item.desc === 'string' &&
          item.desc.length > 0 &&
          typeof item.amount === 'number' &&
          item.amount > 0,
      );

  const validate = (): ValidationResult => {
    if (files.length === 0) {
      return { ok: false, error: '请先上传发票凭证，报销必须提供发票', items: [] };
    }
    if (!purpose.trim()) {
      return { ok: false, error: '请填写报销事由', items: [] };
    }
    if (!employeeId.trim()) {
      return { ok: false, error: '请填写员工工号（用于追责到人）', items: [] };
    }
    const total = Number(claimedTotal);
    if (!claimedTotal.trim() || !Number.isFinite(total) || total <= 0) {
      return { ok: false, error: '请填写大于 0 的申报总额', items: [] };
    }
    const claimItems = collectItems();
    if (claimItems.length === 0) {
      return { ok: false, error: '请至少填写一条费用明细（描述与金额必填）', items: [] };
    }
    return { ok: true, error: '', items: claimItems };
  };

  const openConfirm = () => {
    if (submitting) return;
    const check = validate();
    if (!check.ok) {
      notify('error', check.error);
      return;
    }
    setPendingItems(check.items);
    setConfirmOpen(true);
  };

  const runSubmit = async () => {
    if (submitting) return;
    setConfirmOpen(false);
    setSubmitting(true);
    setResult(null);
    notify('info', '已提交，正在审核，请稍候…');
    try {
      const response = await submitClaim({
        files,
        purpose: purpose.trim(),
        employeeId: employeeId.trim(),
        claimedTotal: claimedTotal.trim(),
        items: pendingItems,
      });
      if (!response.ok || !response.data) {
        notify('error', response.error || '审核失败');
        return;
      }
      setResult(response.data);
      setHistoryToken((token) => token + 1);
      notify('success', `审核完成，服务耗时 ${Math.round(Number(response.data.server_elapsed_ms) || 0)} ms`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : '请求失败');
    } finally {
      setSubmitting(false);
      setPendingItems([]);
    }
  };

  const handleSavedSettings = () => {
    setApiConfigured(true);
    try {
      localStorage.setItem(API_CONFIG_KEY, '1');
    } catch {
      // 本地存储不可用时忽略，仅影响按钮提示
    }
  };

  return (
    <div className="app-shell">
      <Header
        apiConfigured={apiConfigured}
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenQA={() => setQaOpen(true)}
      />

      <main className="app-main">
        <section className="page-intro">
          <span className="eyebrow">REIMBURSEMENT AUDIT</span>
          <h1>上传票据，规则引擎逐条核定</h1>
          <p>发票 OCR、差旅标准、重复票据与黑名单校验统一处理，结论可追溯到具体规则。</p>
          <div className="intro-tags">
            <span>规则引擎优先</span>
            <span>LLM 语义兜底</span>
            <span>审核全程留痕</span>
          </div>
        </section>

        <div className="form-stack">
          <UploadSection
            files={files}
            onAddFiles={addFiles}
            onRemoveFile={(index) => setFiles((prev) => prev.filter((_, i) => i !== index))}
          />

          <ClaimInfoSection
            purpose={purpose}
            employeeId={employeeId}
            claimedTotal={claimedTotal}
            onPurposeChange={setPurpose}
            onEmployeeIdChange={setEmployeeId}
            onClaimedTotalChange={setClaimedTotal}
          />

          <ItemsSection
            items={items}
            onChange={(id, patch) =>
              setItems((prev) => prev.map((item) => (item.id === id ? { ...item, ...patch } : item)))
            }
            onAdd={() => setItems((prev) => [...prev, makeItem()])}
            onRemove={(id) => setItems((prev) => (prev.length <= 1 ? prev : prev.filter((item) => item.id !== id)))}
          />
        </div>

        <div className="action-bar">
          <button type="button" className="btn btn-primary btn-lg" onClick={openConfirm} disabled={submitting}>
            {submitting ? (
              <>
                <span className="spinner" aria-hidden="true" />
                审核中…
              </>
            ) : (
              <>
                提交审核
                <span aria-hidden="true">→</span>
              </>
            )}
          </button>
          <span className="action-hint">提交前会再次确认发票、信息与明细。</span>
        </div>

        {result ? <ResultCard data={result} /> : null}

        <HistoryPanel refreshToken={historyToken} />
      </main>

      <footer className="app-footer">
        审核结论由后端规则引擎与既定评分逻辑生成，前端仅负责提交与展示。
      </footer>

      <ConfirmDialog
        open={confirmOpen}
        fileCount={files.length}
        items={pendingItems}
        purpose={purpose.trim()}
        employeeId={employeeId.trim()}
        claimedTotal={claimedTotal}
        submitting={submitting}
        onClose={() => setConfirmOpen(false)}
        onConfirm={() => void runSubmit()}
      />

      <ApiSettingsDialog
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSaved={handleSavedSettings}
      />

      <QADrawer open={qaOpen} onClose={() => setQaOpen(false)} />

      {toast ? (
        <div className={`toast toast-${toast.type}`} role="status">
          <span className="toast-text">{toast.text}</span>
          <button type="button" className="toast-close" aria-label="关闭提示" onClick={() => setToast(null)}>
            ✕
          </button>
        </div>
      ) : null}
    </div>
  );
}
