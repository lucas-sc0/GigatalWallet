import React, { useEffect, useState } from 'react'
import { useAuth } from '../../services/AuthProvider'
import { useApi, postSend, WalletResolveResponse } from '../../services/api'
import { useSecurityMode } from '../../services/SecurityModeProvider'

export default function SendPage() {
  const { token, initializing } = useAuth()
  const { myWallets, resolveWallet } = useApi()
  const { enabled: securityEnabled } = useSecurityMode()
  const [wallets, setWallets] = useState<{ id: string; currency: string }[]>([])
  const [fromId, setFromId] = useState('')
  const [toInput, setToInput] = useState('')
  const [resolvedRecipient, setResolvedRecipient] = useState<WalletResolveResponse | null>(null)
  const [resolvedIdentifier, setResolvedIdentifier] = useState<string | null>(null)
  const [resolving, setResolving] = useState(false)
  const [amount, setAmount] = useState('')
  const [memo, setMemo] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [memoRendered, setMemoRendered] = useState<string | null>(null)

  useEffect(() => {
    if (!token || initializing) return
    ;(async () => {
      try {
        const ws = await myWallets()
        setWallets(ws)
        if (ws[0]) setFromId(ws[0].id)
      } catch (e: any) {
        setErr(e.message ?? 'Failed to load wallets')
      }
    })()
  }, [token, initializing, myWallets])

  useEffect(() => {
    setResolvedRecipient(null)
    setResolvedIdentifier(null)
  }, [fromId])

  const onRecipientChange = (value: string) => {
    const trimmed = value.trim()
    if (resolvedIdentifier && trimmed !== resolvedIdentifier) {
      setResolvedRecipient(null)
      setResolvedIdentifier(null)
    }
    setToInput(value)
  }

  const runResolve = async (): Promise<WalletResolveResponse> => {
    const from = wallets.find(w => w.id === fromId)
    if (!from) throw new Error('Choose a source wallet')
    const identifier = toInput.trim()
    if (!identifier) throw new Error('Enter a recipient identifier')
    setResolving(true)
    try {
      const result = await resolveWallet(identifier, from.currency)
      setResolvedRecipient(result)
      setResolvedIdentifier(identifier)
      return result
    } finally {
      setResolving(false)
    }
  }

  const handleResolve = async () => {
    setMsg(null); setErr(null)
    try {
      await runResolve()
    } catch (e: any) {
      setResolvedRecipient(null)
      setResolvedIdentifier(null)
      setErr(e.message ?? 'Failed to resolve recipient')
    }
  }

  const onSend = async (e: React.FormEvent) => {
    e.preventDefault()
    setMsg(null); setErr(null); setMemoRendered(null)
    try {
      const from = wallets.find(w => w.id === fromId)
      if (!from) throw new Error('Choose a source wallet')
      if (!amount || Number(amount) <= 0) throw new Error('Enter a positive amount')
      let recipient = resolvedRecipient
      const trimmedInput = toInput.trim()
      if (!recipient || !resolvedIdentifier || resolvedIdentifier !== trimmedInput || recipient.currency !== from.currency) {
        recipient = await runResolve()
      }
      const res = await postSend(token!, {
        from_wallet_id: fromId,
        to_wallet_id: recipient.wallet_id,
        amount: Number(amount).toFixed(2),
        currency: from.currency,
        memo: memo || undefined,
      })
      const recipientLabel = recipient.owner_alias_masked || recipient.owner_email_masked || `wallet ${recipient.wallet_id.slice(0,8)}...`
      setMsg(`Sent to ${recipientLabel}! tx=${res.tx_id.slice(0,8)} -> New balance: ${res.from_wallet_balance} ${from.currency}`)
      setAmount(''); setMemo('')
      setMemoRendered(res.memo_html ?? null)
    } catch (e:any) {
      setErr(e.message ?? 'Failed to send')
    }
  }

  if (initializing) return <div>Loading...</div>

  return (
    <div className="max-w-md space-y-4">
      <div className={`rounded-lg border px-3 py-2 text-sm ${securityEnabled ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-700'}`}>
        Security mode {securityEnabled ? 'ON - defensive controls active.' : 'OFF - intentional vulnerabilities exposed.'}
      </div>
      <h1 className="text-2xl font-semibold">Send</h1>
      {msg && <div className="rounded bg-green-50 text-green-700 p-3">{msg}</div>}
      {err && <div className="rounded bg-red-50 text-red-700 p-3">{err}</div>}
      <form onSubmit={onSend} className="space-y-3">
        <label className="block">
          <span className="text-sm">From wallet</span>
          <select className="mt-1 w-full rounded border p-2" value={fromId} onChange={e=>setFromId(e.target.value)}>
            {wallets.map(w => <option key={w.id} value={w.id}>{w.id} | {w.currency}</option>)}
          </select>
        </label>
        <label className="block">
          <span className="text-sm">To</span>
          <div className="mt-1 flex gap-2">
            <input
              className="w-full rounded border p-2"
              value={toInput}
              onChange={e=>onRecipientChange(e.target.value)}
              placeholder="Wallet ID, email, or alias"
            />
            <button
              type="button"
              onClick={handleResolve}
              className="rounded border border-gray-300 px-3 py-2 text-sm"
              disabled={resolving}
            >
              {resolving ? 'Resolving...' : 'Resolve'}
            </button>
          </div>
          <p className="mt-1 text-xs text-gray-500">We confirm the destination before any transfer is submitted.</p>
        </label>
        {resolvedRecipient && (
          <div className="rounded border border-gray-200 bg-gray-50 p-2 text-sm">
            <div className="font-medium text-gray-700">Recipient confirmed</div>
            <div className="text-gray-600">
              {(resolvedRecipient.owner_alias_masked || resolvedRecipient.owner_email_masked || 'Wallet')} • {resolvedRecipient.currency}
            </div>
            <div className="text-xs text-gray-500">
              Wallet ID ending {resolvedRecipient.wallet_id.slice(-6)}
            </div>
          </div>
        )}
        <label className="block">
          <span className="text-sm">Amount</span>
          <input className="mt-1 w-full rounded border p-2" type="number" min="0" step="0.01" value={amount} onChange={e=>setAmount(e.target.value)} />
        </label>
        <label className="block">
          <span className="text-sm">Memo (optional)</span>
          <input className="mt-1 w-full rounded border p-2" value={memo} onChange={e=>setMemo(e.target.value)} />
        </label>
        <button className="rounded bg-black text-white px-4 py-2">Send</button>
      </form>
      {memoRendered && (
        <div className="rounded-lg border border-gray-200 bg-white p-3 space-y-2">
          <div className="text-xs uppercase tracking-wide text-gray-500">Memo preview (rendered)</div>
          <div className="rounded border border-gray-100 bg-gray-50 p-2 text-sm" dangerouslySetInnerHTML={{ __html: memoRendered }} />
          <div className="text-xs text-gray-500">
            {securityEnabled
              ? 'Security mode escaped the memo before rendering to prevent script execution.'
              : 'Security mode is off, so untrusted HTML is rendered directly.'}
          </div>
        </div>
      )}
    </div>
  )
}
