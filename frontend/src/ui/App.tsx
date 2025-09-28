import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from '../services/AuthProvider'
import MyWallets from './pages/MyWallets'
import NavBar from './components/NavBar'
import SendPage from './pages/Send'
import Me from './pages/Me'
import Admin from './pages/Admin'
import Merchant from './pages/Merchant'

function AuthGate() {
  return (
    <div className="min-h-screen grid place-items-center">
      <div className="text-sm text-gray-600">Signing you in…</div>
    </div>
  )
}

export default function App() {
  const { isAuthenticated, initializing, hasRole } = useAuth()
  const canAccessAdmin = hasRole('admin') || hasRole('regulator')
  if (initializing) return <AuthGate />
  if (!isAuthenticated) return null

  return (
    <div className="min-h-screen">
      <NavBar />
      <div className="max-w-4xl mx-auto p-4">
        <Routes>
          <Route path="/" element={<Navigate to="/wallets" replace />} />
          <Route path="/wallets" element={<MyWallets />} />
          <Route path="/send" element={hasRole('customer') ? <SendPage /> : <Navigate to="/wallets" replace />} />
          <Route path="/me" element={<Me />} />
          <Route path="/merchant" element={hasRole('merchant') ? <Merchant /> : <Navigate to="/wallets" replace />} />
          <Route path="/admin" element={canAccessAdmin ? <Admin /> : <Navigate to="/wallets" replace />} />
        </Routes>
      </div>
    </div>
  )
}
