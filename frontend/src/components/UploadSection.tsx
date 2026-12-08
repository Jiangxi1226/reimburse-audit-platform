import { useEffect, useMemo, useRef, useState } from 'react';
import { formatFileSize } from '../format';

interface UploadSectionProps {
  files: File[];
  onAddFiles: (files: File[]) => void;
  onRemoveFile: (index: number) => void;
}

interface Preview {
  file: File;
  url: string;
  isPdf: boolean;
}

export default function UploadSection({ files, onAddFiles, onRemoveFile }: UploadSectionProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const previews = useMemo<Preview[]>(
    () =>
      files.map((file) => {
        const isPdf = /\.pdf$/i.test(file.name);
        return { file, isPdf, url: isPdf ? '' : URL.createObjectURL(file) };
      }),
    [files],
  );

  useEffect(() => {
    return () => {
      previews.forEach((preview) => {
        if (preview.url) URL.revokeObjectURL(preview.url);
      });
    };
  }, [previews]);

  const pick = (list: FileList | null) => {
    if (!list || !list.length) return;
    onAddFiles(Array.from(list));
  };

  return (
    <section className="card">
      <div className="section-head">
        <span className="step-index">1</span>
        <div>
          <h2>发票凭证</h2>
          <p>
            报销必须提供发票，支持 png / jpg / jpeg / pdf，可多张上传。
            <span className="required">*</span>
          </p>
        </div>
      </div>

      <div
        className={`dropzone ${dragging ? 'is-dragging' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          pick(event.dataTransfer.files);
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            inputRef.current?.click();
          }
        }}
      >
        <span className="dropzone-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="28" height="28" fill="none">
            <path
              d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <path
              d="M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
            />
          </svg>
        </span>
        <p className="dropzone-title">拖拽发票到这里，或点击选择文件</p>
        <p className="dropzone-hint">单文件不超过 20MB；首张图片会触发 OCR 模型加载，耗时稍长属正常</p>
        <input
          ref={inputRef}
          type="file"
          hidden
          multiple
          accept=".png,.jpg,.jpeg,.pdf"
          onChange={(event) => {
            pick(event.target.files);
            event.target.value = '';
          }}
        />
      </div>

      <div className="file-summary">
        {files.length > 0 ? (
          <span>
            已选择 <strong>{files.length}</strong> 张发票凭证，将随审核一并提交
          </span>
        ) : (
          <span className="muted">尚未上传发票，请先添加凭证</span>
        )}
      </div>

      {previews.length > 0 ? (
        <ul className="file-list">
          {previews.map((preview, index) => (
            <li className="file-chip" key={`${preview.file.name}-${index}`}>
              {preview.isPdf ? (
                <span className="file-thumb file-thumb-pdf" aria-hidden="true">
                  PDF
                </span>
              ) : (
                <img className="file-thumb" src={preview.url} alt={preview.file.name} />
              )}
              <span className="file-meta">
                <span className="file-name" title={preview.file.name}>
                  {preview.file.name}
                </span>
                <span className="file-size">{formatFileSize(preview.file.size)}</span>
              </span>
              <button
                type="button"
                className="file-remove"
                aria-label={`移除 ${preview.file.name}`}
                onClick={() => onRemoveFile(index)}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
