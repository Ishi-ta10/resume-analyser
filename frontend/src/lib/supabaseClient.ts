// Supabase browser client (optional).
//
// The app talks to the FastAPI backend for all logic; this client is provided
// for direct Supabase usage (e.g. auth) and uses the public ANON key only.
// It is created lazily so the app still runs if Supabase env vars are unset.

import { createClient, type SupabaseClient } from '@supabase/supabase-js'

let client: SupabaseClient | null = null

export function getSupabase(): SupabaseClient | null {
  if (client) return client

  const url = import.meta.env.VITE_SUPABASE_URL as string | undefined
  const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined

  if (!url || !anonKey) {
    console.warn('Supabase env vars are not set; direct Supabase features are disabled.')
    return null
  }

  client = createClient(url, anonKey)
  return client
}
