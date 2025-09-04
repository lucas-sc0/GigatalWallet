import { useAuth } from '../../services/AuthProvider'
export default function NavBar() {
  const { logout } = useAuth()
  return (
    <header className="bg-white border-b">
      <div className="max-w-4xl mx-auto p-4 flex items-center justify-between">
        <h1 className="text-xl font-semibold">IFS4205 Wallet</h1>
        <button onClick={() => logout()} className="px-3 py-1.5 rounded-lg border hover:bg-gray-50">Logout</button>
      </div>
    </header>
  )
}
