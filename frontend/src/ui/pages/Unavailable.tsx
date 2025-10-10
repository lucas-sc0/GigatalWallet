import { Link } from 'react-router-dom'

export default function Unavailable() {
  return (
    <div className="min-h-[60vh] grid place-items-center px-4">
      <div className="text-center space-y-3">
        <h1 className="text-xl font-semibold text-black dark:text-gray-900">Nothing to see here.</h1>
        <p className="text-sm text-gray-900 dark:text-gray-800 max-w-sm mx-auto">
          The content you were looking for is not available. Please return to a known location.
        </p>
        <Link
          to="/wallets"
          className="inline-flex items-center rounded-md border border-transparent bg-gray-900 text-white dark:bg-gray-100 dark:text-gray-900 px-4 py-2 text-sm font-medium shadow-sm hover:bg-black dark:hover:bg-white transition"
        >
          Back to wallets
        </Link>
      </div>
    </div>
  )
}


