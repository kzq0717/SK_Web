import { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { fetchCurrentUser, UserOut, AuthResponse } from '../api/auth'

interface AuthContextType {
  user: UserOut | null
  token: string | null
  isLoggedIn: boolean
  loginModalOpen: boolean
  openLoginModal: () => void
  closeLoginModal: () => void
  loginWithData: (data: AuthResponse) => void
  logout: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('sk_auth_token'))
  const [user, setUser] = useState<UserOut | null>(() => {
    const cached = localStorage.getItem('sk_auth_user')
    return cached ? JSON.parse(cached) : null
  })
  const [loginModalOpen, setLoginModalOpen] = useState(false)

  useEffect(() => {
    if (token) {
      fetchCurrentUser()
        .then((u) => {
          setUser(u)
          localStorage.setItem('sk_auth_user', JSON.stringify(u))
        })
        .catch(() => {
          // token 无效或过期
          setToken(null)
          setUser(null)
          localStorage.removeItem('sk_auth_token')
          localStorage.removeItem('sk_auth_user')
        })
    }
  }, [token])

  const openLoginModal = () => setLoginModalOpen(true)
  const closeLoginModal = () => setLoginModalOpen(false)

  const loginWithData = (data: AuthResponse) => {
    setToken(data.token)
    setUser(data.user)
    localStorage.setItem('sk_auth_token', data.token)
    localStorage.setItem('sk_auth_user', JSON.stringify(data.user))
    setLoginModalOpen(false)
  }

  const logout = () => {
    setToken(null)
    setUser(null)
    localStorage.removeItem('sk_auth_token')
    localStorage.removeItem('sk_auth_user')
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoggedIn: !!user,
        loginModalOpen,
        openLoginModal,
        closeLoginModal,
        loginWithData,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
