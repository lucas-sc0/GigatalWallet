import { NavLink, Link } from 'react-router-dom'
import { useAuth } from '../../services/AuthProvider'
import { useSecurityMode } from '../../services/SecurityModeProvider'

export default function NavBar() {
  const { logout, hasRole } = useAuth()
  const { enabled, loading, setEnabled, canToggle, updatedAt, updatedBy, error } = useSecurityMode()
  const canViewAdmin = hasRole('admin') || hasRole('"External Auditor"')
  const adminNavLabel = hasRole('admin') ? 'Admin' : hasRole('"External Auditor"') ? '"External Auditor"' : 'Admin'

  const linkCls = ({ isActive }: { isActive: boolean }) =>
    `px-3 py-1.5 rounded-lg hover:bg-gray-50 ${isActive ? 'bg-gray-100 font-medium' : ''}`

  const statusLabel = enabled ? 'ON' : 'OFF'
  const statusColor = enabled ? 'text-green-600' : 'text-red-600'
  const statusTitle = updatedAt
    ? `Last changed ${new Date(updatedAt).toLocaleString()}${updatedBy ? ` by ${updatedBy}` : ''}`
    : 'Security mode status'

  const onToggle = async () => {
    try {
      await setEnabled(!enabled)
    } catch {
      // Provider already surfaces error state; no-op here.
    }
  }

  return (
    <header className="bg-white border-b">
      <div className="max-w-4xl mx-auto p-4 flex flex-col gap-2">
        <div className="flex items-center gap-4 justify-between">
          <div className="flex items-center gap-6 min-w-0">
            <Link to="/" className="text-xl font-semibold truncate">IFS4205 Wallet</Link>
            <nav className="flex items-center gap-2 text-sm">
              <NavLink to="/wallets" className={linkCls}>Wallets</NavLink>
              {hasRole('customer') && <NavLink to="/send" className={linkCls}>Send</NavLink>}
              <NavLink to="/top-up" className={linkCls}>Top Up</NavLink>
              <NavLink to="/me" className={linkCls}>Me</NavLink>
              {hasRole('merchant') && <NavLink to="/merchant" className={linkCls}>Merchant</NavLink>}
              {canViewAdmin && <NavLink to="/admin" className={linkCls}>{adminNavLabel}</NavLink>}
            </nav>
          </div>
          <div className="flex items-center gap-3">
            <span className={`text-xs font-semibold tracking-wide ${statusColor}`} title={statusTitle}>
              SECURITY {statusLabel}
            </span>
            {canToggle && (
              <button
                onClick={onToggle}
                disabled={loading}
                className="px-3 py-1.5 rounded-lg border text-xs font-medium hover:bg-gray-50 disabled:opacity-50"
              >
                {loading ? 'Updating...' : enabled ? 'Disable' : 'Enable'}
              </button>
            )}
            <button onClick={() => logout()} className="px-3 py-1.5 rounded-lg border hover:bg-gray-50">Logout</button>
          </div>
        </div>
        {error && (
          <div className="text-right text-xs text-red-600">{error}</div>
        )}
      </div>
    </header>
  )
}
