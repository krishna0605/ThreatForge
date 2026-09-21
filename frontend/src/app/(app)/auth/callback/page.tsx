'use client';

import { useEffect, useState } from 'react';
import { apiPost } from '@/lib/api';
import { AuthResponseSchema, MFARequiredSchema } from '@/lib/schemas';
import { supabase } from '@/lib/supabase';
import { useRouter } from 'next/navigation';
import { useQueryClient } from '@tanstack/react-query';
import { getDashboardSummary } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

export default function AuthCallbackPage() {
  const [status, setStatus] = useState('Authenticating...');
  const router = useRouter();
  const queryClient = useQueryClient();

  useEffect(() => {
    const completeOAuth = async () => {
      const startedAt = performance.now();
      sessionStorage.setItem('oauth_callback_processing', 'true');

      try {
        const params = new URLSearchParams(window.location.search);
        const providerError = params.get('error_description') || params.get('error');
        if (providerError) {
          throw new Error(providerError);
        }

        const code = params.get('code');
        if (code) {
          setStatus('Verifying OAuth authorization...');
          const { error } = await supabase.auth.exchangeCodeForSession(code);
          if (error) throw error;
          console.debug('OAuth code exchange ms', Math.round(performance.now() - startedAt));
        }

        setStatus('Creating ThreatForge session...');
        const { data: { session } } = await supabase.auth.getSession();
        if (!session?.access_token) {
          throw new Error('Supabase session was not created');
        }

        const json = await apiPost('/auth/google', { access_token: session.access_token }) as {
          status?: string;
          data?: unknown;
          message?: string;
        };

        if (json.status !== 'success' || !json.data) {
          throw new Error(json.message || 'Backend authentication failed');
        }

        const mfaCheck = MFARequiredSchema.safeParse(json.data);
        if (mfaCheck.success && mfaCheck.data.mfa_required) {
          if (mfaCheck.data.temp_token) {
            sessionStorage.setItem('mfa_temp_token', mfaCheck.data.temp_token);
            sessionStorage.setItem('mfa_source', 'google');
          }
          router.replace('/login?mfa=google');
          return;
        }

        const result = AuthResponseSchema.safeParse(json.data);
        if (!result.success) {
          throw new Error('Invalid backend authentication response');
        }

        const { user, access_token, refresh_token } = result.data;
        localStorage.setItem('access_token', access_token);
        localStorage.setItem('refresh_token', refresh_token);
        localStorage.setItem('user', JSON.stringify(user));

        setStatus('Redirecting to dashboard...');
        // Start loading the dashboard data, but open the page right away.
        void queryClient.prefetchQuery({
          queryKey: queryKeys.dashboardSummary,
          queryFn: getDashboardSummary,
          staleTime: 20_000,
        });
        console.debug('OAuth callback total ms', Math.round(performance.now() - startedAt));
        router.replace('/dashboard');
      } catch (error) {
        console.error('OAuth callback failed', error);
        router.replace('/login?error=auth_failed');
      } finally {
        sessionStorage.removeItem('oauth_callback_processing');
      }
    };

    completeOAuth();

    return () => {
      sessionStorage.removeItem('oauth_callback_processing');
    }
  }, [queryClient, router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900">
      <div className="flex flex-col items-center gap-6 p-8 bg-white dark:bg-gray-800 rounded-lg shadow-xl border border-gray-200 dark:border-gray-700">
        <div className="relative w-16 h-16">
            <div className="absolute inset-0 border-4 border-gray-200 dark:border-gray-700 rounded-full"></div>
            <div className="absolute inset-0 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
        </div>
        <div className="text-center">
            <h2 className="font-display font-bold text-lg text-text-main dark:text-white mb-2">Processing Security Credentials</h2>
            <p className="font-mono text-sm text-text-muted dark:text-gray-400">{status}</p>
        </div>
      </div>
    </div>
  );
}
