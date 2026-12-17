import Link from "next/link";
import { SiteNav, type SitePage } from "./site-nav";

export function BrandLink() {
  return (
    <Link className="brand" href="/" aria-label="Social Intelligence home">
      <span className="brand-mark" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      <b>Social Intelligence</b>
    </Link>
  );
}

export function SiteHeader({ page }: { page: SitePage }) {
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <header className="site-header">
        <BrandLink />
        <SiteNav page={page} />
        <a
          className="ds-btn ds-btn-primary nav-cta"
          href="/pilot"
          aria-current={page === "pilot" ? "page" : undefined}
        >
          Plan a pilot
        </a>
      </header>
    </>
  );
}
