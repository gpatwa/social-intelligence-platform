import type { Metadata } from "next";
import { IBM_Plex_Sans, IBM_Plex_Mono } from "next/font/google";
import { headers } from "next/headers";
import "./globals.css";

const plexSans = IBM_Plex_Sans({
  variable: "--font-sans",
  weight: ["400", "500", "600"],
  subsets: ["latin"],
});

const plexMono = IBM_Plex_Mono({
  variable: "--font-mono",
  weight: ["400"],
  subsets: ["latin"],
});

// The one public address. The workers.dev copy and local runs must not compete
// with it in search results, so they get a noindex tag. Each route sets its own
// canonical link on this origin in its page metadata.
const canonicalOrigin = "https://signals.koraiq.dev";

const title = "Social Intelligence — Enterprise AI Builder Intelligence";
const description =
  "Turn market signals and business workflows into evidence-backed product decisions, governed agent stacks, and measurable outcomes.";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host =
    requestHeaders.get("x-forwarded-host") ??
    requestHeaders.get("host") ??
    "localhost:3000";
  const protocol =
    requestHeaders.get("x-forwarded-proto") ??
    (host.startsWith("localhost") ? "http" : "https");
  const origin = `${protocol}://${host}`;
  const socialImage = `${origin}/og-agent-stack.png`;

  const isCanonicalHost = host === new URL(canonicalOrigin).host;

  return {
    metadataBase: new URL(origin),
    title,
    description,
    robots: isCanonicalHost
      ? { index: true, follow: true }
      : { index: false, follow: false },
    icons: {
      icon: "/favicon.svg",
      shortcut: "/favicon.svg",
    },
    openGraph: {
      type: "website",
      title,
      description,
      images: [
        {
          url: socialImage,
          width: 1200,
          height: 630,
          alt: "Enterprise AI Builder Intelligence — from business outcome to governed agent stack",
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [socialImage],
    },
  };
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${plexSans.variable} ${plexMono.variable}`}>
        {/* React moves this into <head>. Page metadata would replace a metadata "alternates" entry. */}
        <link
          rel="alternate"
          type="application/rss+xml"
          title="Social Intelligence weekly brief"
          href={`${canonicalOrigin}/brief/rss.xml`}
        />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify({
              "@context": "https://schema.org",
              "@type": "WebSite",
              name: "Social Intelligence",
              url: `${canonicalOrigin}/`,
              description,
              inLanguage: "en",
            }),
          }}
        />
        {children}
      </body>
    </html>
  );
}
