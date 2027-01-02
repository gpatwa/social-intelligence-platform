import type { Metadata } from "next";
import { Schibsted_Grotesk, IBM_Plex_Mono } from "next/font/google";
import { headers } from "next/headers";
import "./globals.css";

const sans = Schibsted_Grotesk({
  variable: "--font-sans",
  weight: ["400", "500", "600", "700"],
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

const title = "Social Intelligence: what AI builders are talking about";
const description =
  "Weekly topics from public YouTube, X and GitHub activity, for marketers at AI and developer-tool companies.";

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
  const socialImage = `${origin}/og/site.png`;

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
          alt: "Know what AI builders are talking about before you write",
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
      <body className={`${sans.variable} ${plexMono.variable}`}>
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
        <div className="liquid" aria-hidden="true" />
        {children}
      </body>
    </html>
  );
}
