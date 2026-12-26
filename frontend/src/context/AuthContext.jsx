import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiRequest, getToken, setToken } from '../api/client'
import { useTheme } from './ThemeContext'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [settings, setSettings] = useState(null)
  const [loading, setLoading] = useState(true)
  const { setTheme } = useTheme()

  const loadSession = useCallback(async () => {
    const token = getToken()
    if (!token) {
      setUser(null)
      setSettings(null)
      setLoading(false)
      return
    }
    try {
      const [me, userSettings] = await Promise.all([
        apiRequest('/api/auth/me'),
        apiRequest('/api/settings'),
      ])
      setUser(me)
      setSettings(userSettings)
      if (userSettings?.theme === 'dark' || userSettings?.theme === 'light') {
        setTheme(userSettings.theme)
      }
    } catch {
      setToken(null)
      setUser(null)
      setSettings(null)
    } finally {
      setLoading(false)
    }
  }, [setTheme])

  useEffect(() => {
    loadSession()
  }, [loadSession])

  const login = async (email, password) => {
    const data = await apiRequest('/api/auth/login', {
      method: 'POST',
      body: { email, password },
    })
    setToken(data.access_token)
    setUser(data.user)
    try {
      const s = await apiRequest('/api/settings')
      setSettings(s)
      if (s?.theme === 'dark' || s?.theme === 'light') setTheme(s.theme)
    } catch {
      // ignore non-fatal settings fetch error
    }
    return data.user
  }

  const register = async (payload) => {
    const data = await apiRequest('/api/auth/register', {
      method: 'POST',
      body: payload,
    })
    setToken(data.access_token)
    setUser(data.user)
    try {
      const s = await apiRequest('/api/settings')
      setSettings(s)
    } catch {
      // ignore
    }
    return data.user
  }

  const logout = async () => {
    try {
      if (getToken()) {
        await apiRequest('/api/auth/logout', { method: 'POST' })
      }
    } catch {
      // always clear client state
    } finally {
      setToken(null)
      setUser(null)
      setSettings(null)
    }
  }

  const refreshSettings = async () => {
    if (!getToken()) return null
    const s = await apiRequest('/api/settings')
    setSettings(s)
    return s
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        settings,
        setSettings,
        loading,
        login,
        register,
        logout,
        refreshSettings,
        isAuthenticated: !!user,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
