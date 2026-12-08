import { useEffect, useState } from 'react';
import { saveSetup } from '../api';
import Modal from './Modal';

interface ApiSettingsDialogProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}

export default function ApiSettingsDialog({ open, onClose, onSaved }: ApiSettingsDialogProps) {
  const [apiKey, setApiKey] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [textModel, setTextModel] = useState('');
  const [imageModel, setImageModel] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    if (!open) return;
    setApiKey('');
    setBaseUrl('');
    setTextModel('');
    setImageModel('');
    setError('');
    setSuccess('');
    setSaving(false);
  }, [open]);

  const submit = async () => {
    const key = apiKey.trim();
    const base = baseUrl.trim();
    const text = textModel.trim();
    const image = imageModel.trim();

    if (!key && !base && !text && !image) {
      setError('请至少填写一项配置');
      setSuccess('');
      return;
    }
    if (base && !/^https:\/\//i.test(base)) {
      setError('API Base URL 必须为 https 开头');
      setSuccess('');
      return;
    }

    setSaving(true);
    setError('');
    setSuccess('');
    try {
      await saveSetup({
        LLM_API_KEY: key,
        LLM_BASE_URL: base,
        LLM_TEXT_MODEL: text,
        LLM_IMAGE_MODEL: image || text,
      });
      setSuccess('已保存并热更新，服务无需重启。');
      onSaved();
      window.setTimeout(onClose, 1000);
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存失败');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      title="API 配置"
      onClose={onClose}
      width={480}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            取消
          </button>
          <button type="button" className="btn btn-primary" onClick={() => void submit()} disabled={saving}>
            {saving ? '保存中…' : '保存'}
          </button>
        </>
      }
    >
      <p className="settings-hint">
        支持任意 OpenAI 兼容端点。密钥写入服务端 .env；已配置密钥时留空即可保持不变。
      </p>

      <div className="settings-form">
        <label className="field">
          <span className="field-label">API Key</span>
          <input
            type="password"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder="sk-…"
            autoComplete="off"
          />
        </label>

        <label className="field">
          <span className="field-label">API Base URL</span>
          <input
            type="text"
            value={baseUrl}
            onChange={(event) => setBaseUrl(event.target.value)}
            placeholder="https://api.example.com"
          />
        </label>

        <label className="field">
          <span className="field-label">文本模型</span>
          <input
            type="text"
            value={textModel}
            onChange={(event) => setTextModel(event.target.value)}
            placeholder="如：deepseek-chat / qwen-plus"
          />
        </label>

        <label className="field">
          <span className="field-label">图像模型</span>
          <input
            type="text"
            value={imageModel}
            onChange={(event) => setImageModel(event.target.value)}
            placeholder="留空则与文本模型一致"
          />
        </label>
      </div>

      {error ? <div className="inline-alert error">{error}</div> : null}
      {success ? <div className="inline-alert success">{success}</div> : null}
    </Modal>
  );
}
