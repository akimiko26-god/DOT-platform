import { createContext, createElement, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'

const UserContext = createContext(null)

export function UserProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const initialLoadRef = useRef(true)

  const reload = useCallback(() => {
    const token = localStorage.getItem('dot_token')
    if (!token) {
      setUser(null)
      setLoading(false)
      initialLoadRef.current = false
      return Promise.resolve()
    }
    if (initialLoadRef.current) setLoading(true)
    return api('/auth/me')
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => {
        setLoading(false)
        initialLoadRef.current = false
      })
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  const permsFor = (companyId) => {
    const row = user?.companies_access?.find((c) => c.company_id === companyId)
    return row?.permissions || {}
  }

  const value = { user, loading, reload, permsFor, isAdmin: !!user?.is_admin }

  return createElement(UserContext.Provider, { value }, children)
}

export function useUser() {
  const ctx = useContext(UserContext)
  if (!ctx) throw new Error('useUser must be used within UserProvider')
  return ctx
}
