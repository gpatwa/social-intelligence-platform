import { BrandLink } from "./brand-link";

export const githubUrl = "https://github.com/gpatwa/social-intelligence-platform";

const groups = [
  {
    name: "Topics",
    links: [
      { href: "/hot-topics", label: "Hot topics" },
      { href: "/hot-topics#github", label: "Hot on GitHub" },
      { href: "/#ideas", label: "Content ideas" },
      { href: "/brief", label: "Past briefs" },
    ],
  },
  {
    name: "About",
    links: [
      { href: "/how-it-works", label: "How it works" },
      { href: "/hot-topics#method", label: "How the list is made" },
      { href: "/pilot", label: "Pilot tools" },
    ],
  },
  {
    name: "Legal",
    links: [
      { href: "/privacy", label: "Privacy" },
      { href: "/terms", label: "Terms" },
      { href: "/data-deletion", label: "Data deletion" },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="site-footer-about">
        <BrandLink />
        <p>
          Hot topics from Hacker News, GitHub and YouTube, for marketers at AI and developer-tool companies. A staging
          pilot.
        </p>
      </div>
      {groups.map((group) => (
        <nav key={group.name} aria-label={group.name}>
          <h2>{group.name}</h2>
          <ul>
            {group.links.map((link) => (
              <li key={link.href}>
                <a href={link.href}>{link.label}</a>
              </li>
            ))}
          </ul>
        </nav>
      ))}
      <div className="site-footer-end">
        <a href={githubUrl} target="_blank" rel="noreferrer">
          View the source <span aria-hidden="true">↗</span>
        </a>
        <a href="#main">Back to top ↑</a>
      </div>
    </footer>
  );
}
