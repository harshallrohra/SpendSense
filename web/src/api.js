async function request(path, options) {
  const res = await fetch(path, options)
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'Please check the values and try again.')
  }
  return body
}

const send = (method, path, data) =>
  request(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })

export const getHealth = () => request('/health')
export const getSummary = () => request('/insights/summary')
export const getTransactions = () => request('/transactions?limit=50')
export const getUnusual = () => request('/insights/unusual?limit=50')
export const addTransaction = (tx) => send('POST', '/transactions', tx)
export const correctCategory = (id, category) => send('PUT', `/transactions/${id}/category`, { category })
export const checkRisk = (data) => send('POST', '/insights/cash-flow-risk', data)
