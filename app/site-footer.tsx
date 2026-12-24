export const githubUrl = "https://github.com/gpatwa/social-intelligence-platform";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <p>
        Social Intelligence: weekly topics from public YouTube, X and GitHub
        activity, for marketers at AI and developer-tool companies. A staging
        pilot.
      </p>
      <a href={githubUrl} target="_blank" rel="noreferrer">
        View the source <span aria-hidden="true">↗</span>
      </a>
      <a href="#main">Back to top ↑</a>
    </footer>
  );
}
