import { useCallback, useEffect, useState } from 'react'
import * as api from './api.js'
import AddForm from './AddForm.jsx'
import RiskCheck from './RiskCheck.jsx'
import Summary from './Summary.jsx'
import TransactionTable from './TransactionTable.jsx'

export default function App() {
  const [info, setInfo] = useState(null)
  const [summary, setSummary] = useState(null)
  const [rows, setRows] = useState([])
  const [onlyUnusual, setOnlyUnusual] = useState(false)
  const [error, setError] = useState('')

  // Reload from the server after every change, because one new spend can also
  // change the totals and which other spends count as unusual.
  const refresh = useCallback(async () => {
    try {
      const [s, t] = await Promise.all([api.getSummary(), onlyUnusual ? api.getUnusual() : api.getTransactions()])
      setSummary(s)
      setRows(t)
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }, [onlyUnusual])

  useEffect(() => {
    api.getHealth().then(setInfo).catch((e) => setError(e.message))
  }, [])
  useEffect(() => {
    refresh()
  }, [refresh])

  async function changeCategory(id, category) {
    try {
      await api.correctCategory(id, category)
      await refresh()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <main>
      <header>
        <h1>SpendSense</h1>
        <nav>
          <a href="/docs">API docs</a>
          <a href="https://github.com/harshallrohra/SpendSense">Code</a>
        </nav>
      </header>
      {info?.demo && (
        <p className="notice">
          Public demo with generated data. Anyone can see what you add, so don’t enter real transactions. The data resets
          when the server restarts.
        </p>
      )}
      {error && <p className="error" role="alert">{error}</p>}

      <div className="columns">
        <Summary summary={summary} />
        <div>
          <AddForm onAdded={refresh} />
          <RiskCheck />
        </div>
      </div>
      <TransactionTable
        rows={rows}
        categories={info?.categories ?? []}
        onlyUnusual={onlyUnusual}
        onToggleUnusual={setOnlyUnusual}
        onChangeCategory={changeCategory}
      />
    </main>
  )
}
