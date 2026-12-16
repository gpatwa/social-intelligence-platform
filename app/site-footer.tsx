export const githubUrl = "https://github.com/gpatwa/social-intelligence-platform";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <p>
        Social Intelligence: collectors for YouTube, X and GitHub, governed
        Databricks analytics, Snowflake BA serving and an evidence-linked agent
        stack advisor.
      </p>
      <a href={githubUrl} target="_blank" rel="noreferrer">
        View the source <span aria-hidden="true">↗</span>
      </a>
      <a href="#main">Back to top ↑</a>
    </footer>
  );
}
