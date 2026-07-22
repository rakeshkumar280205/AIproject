import { useState } from 'react'
import { ChatPage } from '@/pages/ChatPage'
import { Login } from '@/components/Login'

export default function App() {
  const [user, setUser] = useState<{ username: string; role: string } | null>(() => {
    const token = localStorage.getItem('eka_access_token')
    const username = localStorage.getItem('eka_username')
    const role = localStorage.getItem('eka_role')
    return token && username && role ? { username, role } : null
  })

  function handleLoginSuccess(username: string, role: string) {
    setUser({ username, role })
  }

  if (!user) {
    return <Login onLoginSuccess={handleLoginSuccess} />
  }

  return <ChatPage />
}
