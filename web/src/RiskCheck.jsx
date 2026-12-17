import { useState } from 'react'
import { checkRisk } from './api.js'
import { money } from './money.js'

export default function RiskCheck() {
  const [balance, setBalance] = useState('20000')
  const [days, setDays] = useState('12')
  const [message, setMessage] = useState('')

  async function submit(event) {
    event.preventDefault()
    try {
      const r = await checkRisk({ balance: Number(balance), days_to_income: Number(days) })
      setMessage(
        r.days_left === null
          ? 'No spends in the last 30 days, so nothing to project.'
          : `${r.level[0].toUpperCase()}${r.level.slice(1)} risk: at ${money(r.daily_spend)} a day, it lasts ${r.days_left} days.`,
      )
    } catch (e) {
      setMessage(e.message)
    }
  }

  return (
    <section>
      <h2>Will my money last?</h2>
      <form onSubmit={submit}>
        <label>
          Balance (₹)
          <input required type="number" min="0" value={balance} onChange={(e) => setBalance(e.target.value)} />
        </label>
        <label>
          Days to next income
          <input required type="number" min="1" max="62" value={days} onChange={(e) => setDays(e.target.value)} />
        </label>
        <button>Check</button>
      </form>
      <p aria-live="polite">{message}</p>
    </section>
  )
}
