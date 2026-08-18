import { createContext, createElement, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'

function validId(id) {
  return Number.isFinite(id) && id > 0
}

const CompanyContext = createContext(null)

export function CompanyProvider({ children }) {
  const [companies, setCompanies] = useState([])
  const [companyId, setCompanyId] = useState(() => {
    const raw = Number(localStorage.getItem('dot_company_id'))
    return validId(raw) ? raw : null
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const initialLoadRef = useRef(true)

  const reload = useCallback(() => {
    if (initialLoadRef.current) setLoading(true)
    setError('')
    return api('/companies')
      .then((list) => {
        setCompanies(list)
        const stored = Number(localStorage.getItem('dot_company_id'))
        const id = validId(stored) && list.some((c) => c.id === stored)
          ? stored
          : list[0]?.id ?? null
        setCompanyId(id)
        if (id) localStorage.setItem('dot_company_id', String(id))
        else localStorage.removeItem('dot_company_id')
      })
      .catch((e) => setError(e.message))
      .finally(() => {
        setLoading(false)
        initialLoadRef.current = false
      })
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  const select = (id) => {
    if (!validId(id)) return
    setCompanyId(id)
    localStorage.setItem('dot_company_id', String(id))
  }

  const company = companies.find((c) => c.id === companyId)

  const value = { companies, company, companyId, select, loading, error, setCompanies, reload }

  return createElement(CompanyContext.Provider, { value }, children)
}

export function useCompany() {
  const ctx = useContext(CompanyContext)
  if (!ctx) throw new Error('useCompany must be used within CompanyProvider')
  return ctx
}
