import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from '../services/AuthProvider'
import MyWallets from './pages/MyWallets'
import NavBar from './components/NavBar'
import SendPage from './pages/Send'
import Me from './pages/Me'
import TopUp from './pages/TopUp'
import Admin from './pages/Admin'
import Merchant from './pages/Merchant'
import Unavailable from './pages/Unavailable'

function AuthGate() {
  return (
    <div className="min-h-screen grid place-items-center">
      <div className="text-sm text-gray-600">Signing you in…</div>
    </div>
  )
}

export default function App() {
  const { isAuthenticated, initializing, hasRole } = useAuth()
  const canAccessAdmin = hasRole('admin') || hasRole('"External Auditor"')
  if (initializing) return <AuthGate />
  if (!isAuthenticated) return null

  return (
    <div className="min-h-screen">
      <NavBar />
      <div className="max-w-4xl mx-auto p-4">
        <Routes>
          <Route path="/" element={<Navigate to="/wallets" replace />} />
          <Route path="/wallets" element={<MyWallets />} />
          <Route path="/send" element={hasRole('customer') ? <SendPage /> : <Unavailable />} />
          <Route path="/top-up" element={<TopUp />} />
          <Route path="/me" element={<Me />} />
          <Route path="/merchant" element={hasRole('merchant') ? <Merchant /> : <Unavailable />} />
          <Route path="/admin" element={canAccessAdmin ? <Admin /> : <Unavailable />} />
          <Route path="*" element={<Unavailable />} />
        </Routes>
      </div>
    </div>
  )
}
