"use client";

import { useEffect, useState } from "react";

// Home section links follow the order of the sections on the home page. They are
// written as /#id so they also work from the other pages.
export const siteNavLinks = [
  { href: "/hot-topics", label: "Hot topics" },
  { href: "/#topics", label: "Agent topics" },
  { href: "/#angles", label: "Content ideas" },
  { href: "/#evidence", label: "Latest videos" },
  { href: "/#adoption", label: "GitHub activity" },
  { href: "/how-it-works", label: "How it works" },
  { href: "/pilot", label: "Pilot tools" },
] as const;

export type SitePage = "home" | "hot-topics" | "brief" | "how-it-works" | "pilot";

export function SiteNav({ page }: { page: SitePage }) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState<string | null>(null);

  // On the home page, mark the section nearest the top of the screen.
  useEffect(() => {
    if (page !== "home") return;
    const sections = siteNavLinks
      .map((link) => document.getElementById(link.href.split("#")[1] ?? ""))
      .filter((el): el is HTMLElement => el !== null);
    if (sections.length === 0) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      // The current section is the last one whose top has passed the header.
      let active: string | null = null;
      for (const el of sections) {
        if (el.getBoundingClientRect().top <= 120) active = el.id;
      }
      setCurrent(active);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      if (frame) cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [page]);

  // Esc closes the menu.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <>
      <button
        type="button"
        className="nav-toggle"
        aria-expanded={open}
        aria-controls="site-nav-links"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="nav-toggle-label">{open ? "Close" : "Menu"}</span>
        <span className="nav-toggle-bars" aria-hidden="true">
          <i />
          <i />
          <i />
        </span>
      </button>
      <nav
        id="site-nav-links"
        className={open ? "site-nav is-open" : "site-nav"}
        aria-label="Primary navigation"
      >
        {siteNavLinks.map((link) => (
          <a
            key={link.href}
            href={link.href}
            aria-current={
              link.href === `/${page}`
                ? "page"
                : page === "home" && current !== null && link.href === `/#${current}`
                  ? "true"
                  : undefined
            }
            onClick={() => setOpen(false)}
          >
            {link.label}
          </a>
        ))}
      </nav>
    </>
  );
}
