import { useEffect, useState } from 'react'
import { useApi } from '../../services/api'

export default function Me() {
  const api = useApi()
  const [me, setMe] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.me().then(setMe).catch((e: any) => setError(e.message))
  }, [])

  if (error) return <div className="p-4 text-red-600">{error}</div>
  if (!me) return <div className="p-4">Loading…</div>
  return (
    <div className="bg-white rounded-2xl shadow p-4">
      <h2 className="text-lg font-semibold mb-2">/me</h2>
      <pre className="text-sm bg-gray-50 p-3 rounded-lg overflow-auto">{JSON.stringify(me, null, 2)}</pre>
    </div>
  )
}
