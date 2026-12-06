import type { Metadata, Viewport } from 'next';
import { Instrument_Serif, Inter, JetBrains_Mono } from 'next/font/google';
import QueryProvider from '@/components/QueryProvider';
import ThemeProvider from '@/components/ThemeProvider';
import Notice from '@/components/work/Notice';
import Session from '@/components/work/Session';
import WorkFooter from '@/components/work/WorkFooter';
import WorkHeader from '@/components/work/WorkHeader';
import { EARLY_SCRIPT } from '@/lib/early';
import './work.css';

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' });
const instrument = Instrument_Serif({ subsets: ['latin'], weight: '400', style: 'italic', variable: '--font-instrument', preload: false });
const jetbrains = JetBrains_Mono({ subsets: ['latin'], variable: '--font-jetbrains', preload: false });

export const metadata: Metadata = {
  title: { default: 'ThreatForge', template: '%s | ThreatForge' },
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#fbfcfe' },
    { media: '(prefers-color-scheme: dark)', color: '#0e121a' },
  ],
};

export default function WorkLayout({ children }: { children: React.ReactNode }) {
  return (
    <html data-scroll-behavior="smooth" lang="en" suppressHydrationWarning>
      <body>
        <link rel="preload" href="/fonts/inter-4.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <script dangerouslySetInnerHTML={{ __html: EARLY_SCRIPT }} />
        <ThemeProvider>
          <QueryProvider>
            <a href="#content" className="btn btn-main fixed top-3 left-3 z-50 -translate-y-24 focus:translate-y-0">
              Skip to content
            </a>
            <WorkHeader />
            <main id="content" tabIndex={-1} className="wrap min-h-[72svh] pt-8 max-md:pt-6 print:p-0">
              <Session>{children}</Session>
            </main>
            <WorkFooter />
            <Notice />
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
