import type { Metadata } from 'next';
import Script from 'next/script';
import { Providers } from './providers';
import '../styles/globals.css';

export const metadata: Metadata = {
  title: 'بصير',
  description: 'منصة عربية لتحليل الأخبار والبيانات المفتوحة وفق منهجية OSINT، ومطوّرة باستخدام FastAPI وNext.js',
  icons: {
    icon: '/favicon.png',
    shortcut: '/favicon.png',
    apple: '/favicon.png',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || '';

  return (
    <html lang="en">
      <body>
        <Script
          id="basir-runtime-config"
          strategy="beforeInteractive"
          dangerouslySetInnerHTML={{
            __html: `window.__BASIR_API_BASE_URL = ${JSON.stringify(apiBase)};`,
          }}
        />
        <Providers>
          {children}
        </Providers>
      </body>
    </html>
  );
}
