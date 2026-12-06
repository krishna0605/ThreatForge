import type { Metadata, Viewport } from 'next';
import { Instrument_Serif, Inter, JetBrains_Mono } from 'next/font/google';
import ThemeProvider from '@/components/ThemeProvider';
import SiteFooter from '@/components/site/SiteFooter';
import SiteHeader from '@/components/site/SiteHeader';
import './site.css';

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' });
const instrument = Instrument_Serif({ subsets: ['latin'], weight: '400', style: 'italic', variable: '--font-instrument' });
const jetbrains = JetBrains_Mono({ subsets: ['latin'], variable: '--font-jetbrains', preload: false });

const DESCRIPTION =
  'Check files for malware, images for hidden data and network captures for unusual traffic, using YARA rules and machine learning.';

export const metadata: Metadata = {
  metadataBase: new URL('https://threat-forge.vercel.app'),
  title: { default: 'ThreatForge: threat detection, made clear', template: '%s | ThreatForge' },
  description: DESCRIPTION,
  authors: [{ name: 'Krishna Kapoor' }],
  openGraph: { type: 'website', siteName: 'ThreatForge', title: 'ThreatForge', description: DESCRIPTION },
  twitter: { card: 'summary' },
};

export const viewport: Viewport = {
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#fbfcfe' },
    { media: '(prefers-color-scheme: dark)', color: '#0e121a' },
  ],
};

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <html data-scroll-behavior="smooth" lang="en" suppressHydrationWarning>
      <body>
        <link rel="preload" href="/fonts/inter-4.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <link rel="preload" href="/fonts/instrument-serif-1.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <ThemeProvider>
          <a
            href="#content"
            className="btn btn-main fixed top-3 left-3 z-50 -translate-y-24 focus:translate-y-0"
          >
            Skip to content
          </a>
          <SiteHeader />
          <main id="content" tabIndex={-1}>
            {children}
          </main>
          <SiteFooter />
        </ThemeProvider>
      </body>
    </html>
  );
}
