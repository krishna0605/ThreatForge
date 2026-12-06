import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  reactCompiler: true,
  // Everything this app needs is inside this folder.
  turbopack: { root: __dirname },
  // Artwork is prepared ahead of time, so the image optimizer stays off.
  images: { unoptimized: true },
  agentRules: false,
  experimental: { agentUpgrade: false },
  async redirects() {
    // The documentation used to be eight pages.
    const chapters = {
      architecture: '',
      stack: '',
      security: '#api-security',
      detection: '#checks',
      database: '#database',
      api: '#api',
      'api-reference': '#api',
      overview: '#start',
      roadmap: '#roadmap',
    };
    return [
      { source: '/features', destination: '/#scan-types', permanent: true },
      ...Object.entries(chapters).map(([topic, chapter]) => ({
        source: `/documentation/${topic}`,
        destination: `/documentation${chapter}`,
        permanent: true,
      })),
    ];
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          {
            key: 'X-DNS-Prefetch-Control',
            value: 'on'
          },
          {
            key: 'Strict-Transport-Security',
            value: 'max-age=63072000; includeSubDomains; preload'
          },
          {
            key: 'X-XSS-Protection',
            value: '1; mode=block'
          },
          {
            key: 'X-Frame-Options',
            value: 'SAMEORIGIN'
          },
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff'
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin'
          },
          {
            key: 'Permissions-Policy',
            value: 'camera=(), microphone=(), geolocation=(), browsing-topics=()'
          }
        ]
      },
      { source: '/fonts/:file*', headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }] },
    ]
  },
};

import withBundleAnalyzer from '@next/bundle-analyzer';

const bundleAnalyzer = withBundleAnalyzer({
  enabled: process.env.ANALYZE === 'true',
});

export default bundleAnalyzer(nextConfig);
