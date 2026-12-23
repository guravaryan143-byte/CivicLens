import { createContext, useContext, useEffect, useState } from 'react'
import { api } from './api.js'

const MetaCtx = createContext({ meta: null, error: null })
export const useMeta = () => useContext(MetaCtx)

export function MetaProvider({ children }) {
  const [state, setState] = useState({ meta: null, error: null })
  useEffect(() => {
    api.meta().then((meta) => setState({ meta, error: null })).catch((error) => setState({ meta: null, error }))
  }, [])
  return <MetaCtx.Provider value={state}>{children}</MetaCtx.Provider>
}
