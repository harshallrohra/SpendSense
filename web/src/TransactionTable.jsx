import { money } from './money.js'

export default function TransactionTable({ rows, categories, onlyUnusual, onToggleUnusual, onChangeCategory }) {
  return (
    <section>
      <div className="table-head">
        <h2>{onlyUnusual ? 'Unusual spends' : 'Latest spends'}</h2>
        <label className="check">
          <input type="checkbox" checked={onlyUnusual} onChange={(e) => onToggleUnusual(e.target.checked)} />
          Only unusual
        </label>
      </div>
      <p>Wrong category? Change it, and SpendSense remembers it for that merchant.</p>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Date</th><th>Description</th><th>Category</th><th className="number">Amount</th></tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id}>
                <td className="date">{t.date}</td>
                <td>{t.description} {t.unusual && <strong className="flag">unusual</strong>}</td>
                <td>
                  <select aria-label={`Category for ${t.description}`} value={t.category}
                          onChange={(e) => onChangeCategory(t.id, e.target.value)}>
                    {categories.map((c) => <option key={c}>{c}</option>)}
                  </select>
                </td>
                <td className="number">{money(t.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length === 0 && <p>Nothing to show.</p>}
    </section>
  )
}
