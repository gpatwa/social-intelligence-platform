import type { Metadata } from "next";
import { SiteHeader } from "../site-header";
import { SiteFooter } from "../site-footer";
import { InternalPilotWorkspace } from "../internal-pilot-workspace";
import { AgentStackAdvisor } from "../agent-stack-advisor";

const title = "Pilot tools — Social Intelligence";
const description =
  "Draft a seven-day staging pilot plan and compare agent stack options. Examples are illustrative.";

export const metadata: Metadata = {
  title,
  description,
  alternates: { canonical: "https://signals.koraiq.dev/pilot" },
  openGraph: { type: "website", title, description, images: ["https://signals.koraiq.dev/og/site.png"] },
  twitter: { card: "summary_large_image", title, description, images: ["https://signals.koraiq.dev/og/site.png"] },
};

export default function PilotTools() {
  return (
    <>
      <SiteHeader page="pilot" />
      <main id="main" tabIndex={-1}>
        <div className="ds-hero">
          <h1>Pilot tools</h1>
          <p className="ds-lede">
            Scope one workflow in a seven-day staging plan, then compare an agent
            stack for it. Workspace examples are illustrative and not scored.
          </p>
        </div>
        <InternalPilotWorkspace />
        <AgentStackAdvisor />
      </main>
      <SiteFooter />
    </>
  );
}
