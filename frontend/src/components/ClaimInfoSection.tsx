interface ClaimInfoSectionProps {
  purpose: string;
  employeeId: string;
  claimedTotal: string;
  onPurposeChange: (value: string) => void;
  onEmployeeIdChange: (value: string) => void;
  onClaimedTotalChange: (value: string) => void;
}

export default function ClaimInfoSection({
  purpose,
  employeeId,
  claimedTotal,
  onPurposeChange,
  onEmployeeIdChange,
  onClaimedTotalChange,
}: ClaimInfoSectionProps) {
  return (
    <section className="card">
      <div className="section-head">
        <span className="step-index">2</span>
        <div>
          <h2>报销信息</h2>
          <p>
            三项均为必填，员工工号用于追责到人（仅存 ID，不存姓名）。
            <span className="required">*</span>
          </p>
        </div>
      </div>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">
            报销事由 <span className="required">*</span>
          </span>
          <input
            type="text"
            value={purpose}
            onChange={(event) => onPurposeChange(event.target.value)}
            placeholder="如：北京出差住宿"
          />
        </label>

        <label className="field">
          <span className="field-label">
            员工工号 <span className="required">*</span>
          </span>
          <input
            type="text"
            value={employeeId}
            onChange={(event) => onEmployeeIdChange(event.target.value)}
            placeholder="如：E042"
          />
        </label>

        <label className="field">
          <span className="field-label">
            申报总额（元） <span className="required">*</span>
          </span>
          <input
            type="number"
            min="0"
            step="0.01"
            value={claimedTotal}
            onChange={(event) => onClaimedTotalChange(event.target.value)}
            placeholder="如：1200"
          />
        </label>
      </div>
    </section>
  );
}
