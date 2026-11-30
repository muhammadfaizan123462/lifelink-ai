import React, { createContext, useContext, useEffect, useState } from 'react'
import { authApi, getToken, setToken, User } from './api'

interface AuthCtx {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (data: { name: string; email: string; password: string; role: string; city?: string; phone?: string }) => Promise<void>
  logout: () => void
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthCtx>({ user: null, loading: true, login: async () => {}, register: async () => {}, logout: () => {}, refresh: async () => {} })

export function useAuth() {
  return useContext(AuthContext)
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = async () => {
    if (!getToken()) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const me = await authApi.me()
      setUser(me)
    } catch (e) {
      // Only an expired/invalid token (401) signs the user out. A transient
      // network or server error must not wipe the session (it did during a
      // redeploy, when /auth/me briefly failed).
      if ((e as { status?: number })?.status === 401) setToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password })
    setToken(res.access_token)
    setUser(res.user)
  }

  const register = async (data: { name: string; email: string; password: string; role: string; city?: string; phone?: string }) => {
    await authApi.register(data)
    // Register returns the user (201); log in right after.
    await login(data.email, data.password)
  }

  const logout = () => {
    setToken(null)
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, loading, login, register, logout, refresh }}>{children}</AuthContext.Provider>
}
