import { CATEGORIES } from '../format';

export interface ItemDraft {
  id: number;
  category: string;
  date: string;
  desc: string;
  amount: string;
  city: string;
}

interface ItemsSectionProps {
  items: ItemDraft[];
  onChange: (id: number, patch: Partial<ItemDraft>) => void;
  onAdd: () => void;
  onRemove: (id: number) => void;
}

export default function ItemsSection({ items, onChange, onAdd, onRemove }: ItemsSectionProps) {
  return (
    <section className="card">
      <div className="section-head">
        <span className="step-index">3</span>
        <div>
          <h2>费用明细</h2>
          <p>
            逐条填写本次报销项目，至少一条；描述与金额必填。
            <span className="required">*</span>
          </p>
        </div>
      </div>

      <div className="items-table">
        <div className="items-head" aria-hidden="true">
          <span>类别</span>
          <span>日期</span>
          <span>描述</span>
          <span>金额（元）</span>
          <span>城市</span>
          <span />
        </div>

        {items.map((item) => (
          <div className="item-row" key={item.id}>
            <label className="item-cell">
              <span className="item-label">类别</span>
              <select
                value={item.category}
                onChange={(event) => onChange(item.id, { category: event.target.value })}
              >
                {CATEGORIES.map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
            </label>

            <label className="item-cell">
              <span className="item-label">日期</span>
              <input
                type="date"
                value={item.date}
                onChange={(event) => onChange(item.id, { date: event.target.value })}
              />
            </label>

            <label className="item-cell item-cell-desc">
              <span className="item-label">描述</span>
              <input
                type="text"
                value={item.desc}
                onChange={(event) => onChange(item.id, { desc: event.target.value })}
                placeholder="如：酒店标准间"
              />
            </label>

            <label className="item-cell">
              <span className="item-label">金额（元）</span>
              <input
                type="number"
                min="0"
                step="0.01"
                value={item.amount}
                onChange={(event) => onChange(item.id, { amount: event.target.value })}
                placeholder="0.00"
              />
            </label>

            <label className="item-cell">
              <span className="item-label">城市</span>
              <input
                type="text"
                value={item.city}
                onChange={(event) => onChange(item.id, { city: event.target.value })}
                placeholder="如：北京"
              />
            </label>

            <button
              type="button"
              className="item-remove"
              aria-label="删除该明细"
              onClick={() => onRemove(item.id)}
              disabled={items.length <= 1}
              title={items.length <= 1 ? '至少保留一条明细' : '删除'}
            >
              ✕
            </button>
          </div>
        ))}
      </div>

      <button type="button" className="btn btn-dashed" onClick={onAdd}>
        <span aria-hidden="true">＋</span> 添加明细
      </button>
    </section>
  );
}
