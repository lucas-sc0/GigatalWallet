import { NavLink, Link } from 'react-router-dom'
import { useAuth } from '../../services/AuthProvider'

export default function NavBar() {
  const { logout, hasRole } = useAuth()
  const linkCls = ({ isActive }: { isActive: boolean }) =>
    `px-3 py-1.5 rounded-lg hover:bg-gray-50 ${isActive ? 'bg-gray-100 font-medium' : ''}`

  return (
    <header className="bg-white border-b">
      <div className="max-w-4xl mx-auto p-4 flex items-center gap-4 justify-between">
        <div className="flex items-center gap-6 min-w-0">
          <Link to="/" className="text-xl font-semibold truncate">IFS4205 Wallet</Link>
          <nav className="flex items-center gap-2 text-sm">
            <NavLink to="/wallets" className={linkCls}>Wallets</NavLink>
            {hasRole('customer') && <NavLink to="/send" className={linkCls}>Send</NavLink>}
            <NavLink to="/me" className={linkCls}>Me</NavLink>
            {hasRole('merchant') && <NavLink to="/merchant" className={linkCls}>Merchant</NavLink>}
            {hasRole('admin') && <NavLink to="/admin" className={linkCls}>Admin</NavLink>}
          </nav>
        </div>
        <button onClick={() => logout()} className="px-3 py-1.5 rounded-lg border hover:bg-gray-50">Logout</button>
      </div>
    </header>
  )
}
