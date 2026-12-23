import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { api, getToken, setToken, setUnauthorizedHandler } from './api.js'
import { useI18n } from '../i18n/index.jsx'

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }) {
  const { setLang } = useI18n()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))

  const signOut = useCallback(() => { setToken(null); setUser(null) }, [])
  useEffect(() => { setUnauthorizedHandler(signOut) }, [signOut])

  useEffect(() => {
    if (!getToken()) return
    api.me().then(setUser).catch(() => setToken(null)).finally(() => setLoading(false))
  }, [])

  const accept = useCallback((res) => {
    setToken(res.access_token)
    setUser(res.user)
    if (res.user.preferred_language) setLang(res.user.preferred_language)
    return res.user
  }, [setLang])

  const value = useMemo(() => ({
    user, loading, signOut,
    isOfficer: user?.role === 'officer', isCitizen: user?.role === 'citizen',
    signIn: async (email, password) => accept(await api.login(email, password)),
    signUp: async (payload) => accept(await api.register(payload)),
  }), [user, loading, signOut, accept])

  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>
}

export function RequireRole({ role, children }) {
  const { user, loading } = useAuth()
  const loc = useLocation()
  if (loading) return <div className="p-10 text-center text-ink-soft" role="status">…</div>
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname + loc.search }} replace />
  if (role && user.role !== role) return <Navigate to={user.role === 'officer' ? '/officer' : '/'} replace />
  return children
}
