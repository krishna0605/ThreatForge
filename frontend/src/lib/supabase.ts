import { createClient } from '@supabase/supabase-js';

// The stand-ins let the site build without settings. Google sign-in needs the real values.
export const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL || 'https://placeholder.supabase.co',
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || 'placeholder-key',
  // Google sends back a code that only this browser can use, instead of the tokens themselves.
  { auth: { flowType: 'pkce' } },
);
