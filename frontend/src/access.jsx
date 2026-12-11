import React, {createContext, useContext, useEffect, useState} from 'react'
import {createClient} from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
const auth = url && key ? createClient(url, key) : null
const Storage = createContext(null)
export const useAccountStorage = () => useContext(Storage)

export async function api(path, options = {}) {
  const {data, error} = await auth.auth.getSession()
  if (error || !data.session) throw new Error('Please sign in again.')
  const headers = new Headers(options.headers)
  headers.set('Authorization', 'Bearer ' + data.session.access_token)
  return fetch((import.meta.env.VITE_API_ORIGIN || '') + path, {...options, headers})
}

export function AccountGate({children}) {
  const [session, setSession] = useState(undefined)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!auth) return
    const {data} = auth.auth.onAuthStateChange((event, next) => setSession(next))
    return () => data.subscription.unsubscribe()
  }, [])
  if (!auth) return <main><h1>Loki</h1><p>GitHub sign-in needs to be configured.</p></main>
  if (session === undefined) return <main>Checking your session…</main>
  if (!session) return <main><h1>Loki</h1><p>Sign in to chat and work on a project.</p><button onClick={async () => {
    const {error} = await auth.auth.signInWithOAuth({provider:'github', options:{redirectTo:new URL(import.meta.env.BASE_URL, window.location.origin).href}})
    if (error) setError(error.message)
  }}>Continue with GitHub</button>{error && <p role="alert">{error}</p>}</main>
  const prefix = 'loki.' + session.user.id + '.'
  const storage = {getItem:k => localStorage.getItem(prefix+k), setItem:(k,v) => localStorage.setItem(prefix+k,v)}
  return <Storage.Provider key={session.user.id} value={storage}><button onClick={() => auth.auth.signOut({scope:'local'})}>Sign out</button>{children}</Storage.Provider>
}
