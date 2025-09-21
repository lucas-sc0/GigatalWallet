import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './index.css'
import App from './ui/App'
import { AuthProvider } from './services/AuthProvider'
import { SecurityModeProvider } from './services/SecurityModeProvider'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <SecurityModeProvider>
          <App />
        </SecurityModeProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
)
