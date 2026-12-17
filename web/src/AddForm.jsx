import { useState } from 'react'
import { addTransaction } from './api.js'
import { money } from './money.js'

// Local date as YYYY-MM-DD (toISOString would give yesterday's date in India before 5:30 AM).
const today = () => new Date().toLocaleDateString('en-CA')

export default function AddForm({ onAdded }) {
  const [description, setDescription] = useState('')
  const [amount, setAmount] = useState('')
  const [message, setMessage] = useState('')

  async function submit(event) {
    event.preventDefault()
    try {
      const tx = await addTransaction({ date: today(), description, amount: Number(amount) })
      const by = tx.source === 'user' ? 'from your correction' : 'by the model'
      setMessage(`${money(tx.amount)} filed under ${tx.category} ${by}${tx.unusual ? '. Unusually high!' : '.'}`)
      setDescription('')
      setAmount('')
      onAdded()
    } catch (e) {
      setMessage(e.message)
    }
  }

  return (
    <section>
      <h2>Add a spend</h2>
      <form onSubmit={submit}>
        <label>
          Description
          <input required maxLength={200} placeholder="UPI/SWIGGY CHENNAI 482913" value={description}
                 onChange={(e) => setDescription(e.target.value)} />
        </label>
        <label>
          Amount (₹)
          <input required type="number" min="0.01" max="10000000" step="0.01" value={amount}
                 onChange={(e) => setAmount(e.target.value)} />
        </label>
        <button>Add</button>
      </form>
      <p aria-live="polite">{message}</p>
    </section>
  )
}
