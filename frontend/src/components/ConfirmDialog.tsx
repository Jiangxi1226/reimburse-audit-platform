import Modal from './Modal';
import type { ClaimItemPayload } from '../types';
import { fmtMoney } from '../format';

interface ConfirmDialogProps {
  open: boolean;
  fileCount: number;
  items: ClaimItemPayload[];
  purpose: string;
  employeeId: string;
  claimedTotal: string;
  submitting: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export default function ConfirmDialog({
  open,
  fileCount,
  items,
  purpose,
  employeeId,
  claimedTotal,
  submitting,
  onClose,
  onConfirm,
}: ConfirmDialogProps) {
  return (
    <Modal
      open={open}
      title="确认提交审核？"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={submitting}>
            取消
          </button>
          <button type="button" className="btn btn-primary" onClick={onConfirm} disabled={submitting}>
            {submitting ? '提交中…' : '确认提交'}
          </button>
        </>
      }
    >
      <div className="confirm-summary">
        <div className="confirm-line">
          <span>发票凭证</span>
          <strong>{fileCount} 张</strong>
        </div>
        <div className="confirm-line">
          <span>费用明细</span>
          <strong>{items.length} 条</strong>
        </div>
        <div className="confirm-line">
          <span>报销事由</span>
          <strong>{purpose || '—'}</strong>
        </div>
        <div className="confirm-line">
          <span>员工工号</span>
          <strong>{employeeId || '—'}</strong>
        </div>
        <div className="confirm-line">
          <span>申报总额</span>
          <strong>¥{claimedTotal ? fmtMoney(Number(claimedTotal)) : '0.00'}</strong>
        </div>
      </div>
      <p className="confirm-tip">提交后将按现行报销规则逐条核定，并写入审核记录。</p>
    </Modal>
  );
}
