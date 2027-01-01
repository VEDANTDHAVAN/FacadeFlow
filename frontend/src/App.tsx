import { useState } from 'react'
import Login from './pages/Login'
import MasterData from './pages/MasterData'
import Orders from './pages/Orders'

let routerNavigate: (to: string) => void = () => {}
export function navigate(to: string) {
  routerNavigate(to)
}

export default function App() {
  const [route, setRoute] = useState<'login' | 'master' | 'orders'>(
    localStorage.getItem('ff_token') ? 'master' : 'login'
  )
  routerNavigate = (to: string) => {
    setRoute(to === '/orders' ? 'orders' : to === '/' || to === '/master' ? 'master' : 'login')
  }
  return (
    <div className="shell">
      {route === 'login' ? <Login /> : route === 'orders' ? <Orders /> : <MasterData />}
    </div>
  )
}
