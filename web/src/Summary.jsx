import { money } from './money.js'

export default function Summary({ summary }) {
  if (!summary) return <section><h2>Spending by category</h2><p>Loading…</p></section>
  const largest = summary.by_category[0]?.share ?? 1
  return (
    <section>
      <h2>Spending by category</h2>
      <p className="total">{money(summary.total)}</p>
      {summary.by_category.length === 0 && <p>No spends yet. Add one to start.</p>}
      <ul className="bars">
        {summary.by_category.map((c) => (
          <li key={c.category}>
            <span>{c.category}</span>
            <span className="track"><span style={{ width: `${(c.share / largest) * 100}%` }} /></span>
            <span className="number">{money(c.total)}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
