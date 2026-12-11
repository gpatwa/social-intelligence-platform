# Deploying the product site to your own Cloudflare account

The site is a vinext (Next-compatible) app built as a Cloudflare Worker with a
D1 database. Today it is hosted by OpenAI Sites. This folder lets you host it on
a Cloudflare account you own instead. Nothing here runs automatically.

| File | Purpose |
| --- | --- |
| `wrangler.jsonc` | Deploy config: Worker, static assets, Images, D1 `DB`, migrations |
| `../../.github/workflows/site-deploy-cloudflare.yml` | Manual build, validate and deploy |

## Fast path: one script

If your shell has `CLOUDFLARE_API_TOKEN` (Account / Workers Scripts / Edit,
D1 / Edit, Account Settings / Read, with an expiry) and `CLOUDFLARE_ACCOUNT_ID`
(not secret), one command does steps 2 and 4 below:

```bash
deploy/cloudflare/bootstrap.sh --dry-run   # print the plan, contact nothing
deploy/cloudflare/bootstrap.sh             # create D1, the environment, variables and the token secret
```

**No per-repo token:** create one bootstrap token per account whose only
permission is Account API Tokens: Edit (with an expiry), export it as
`CLOUDFLARE_BOOTSTRAP_TOKEN`, and run `deploy/cloudflare/bootstrap.sh
--mint-token`. The script mints a narrow deploy token for the repo (Workers
Scripts Write, D1 Write, Account Settings Read; 90 days by default, set with
`--expires-days`) through Cloudflare's token API and stores it as the GitHub
secret without printing it. The minting path is untested against a real account.

It reuses the D1 database if it exists, sends the token from your shell to
`gh` without printing it, and works for any repo (`--repo`, `--db`, `--env`).
Creating the token itself stays a dashboard step. `PIPELINE_STATUS_INGEST_KEY`
needs no environment secret: the deploy job reads the repo-level one. The
script was only checked in dry-run mode; the real run is untested.

## One-time setup (you do these; they change your Cloudflare account)

1. **Create or choose a Cloudflare account** and note its Account ID
   (dashboard, right sidebar of Workers & Pages).
2. **Create the D1 database** and note the `database_id` it prints:
   ```bash
   npx wrangler login
   npx wrangler d1 create social-intelligence-landing
   ```
3. **Create an API token** (My Profile, API Tokens, custom token) with only:
   Account / Workers Scripts / Edit, Account / D1 / Edit. Add
   Account / Workers Routes / Edit only if you use a custom domain.
   Set an expiry.
4. **Create a GitHub environment** named `cloudflare-production` (add required
   reviewers if you want a manual gate) and set:

   | Kind | Name | Value |
   | --- | --- | --- |
   | Secret | `CLOUDFLARE_API_TOKEN` | the token from step 3 |
   | Secret | `PIPELINE_STATUS_INGEST_KEY` | the same value the collectors already use |
   | Variable | `CLOUDFLARE_ACCOUNT_ID` | from step 1 |
   | Variable | `CLOUDFLARE_D1_DATABASE_ID` | from step 2 (not secret) |
   | Variable | `SITE_URL` | optional; enables the post-deploy smoke test |

   Never put the token in the repo, a workflow file, or chat.

## Deploy

1. Run the **Site deploy (Cloudflare)** workflow with `dry_run` left on. It
   lints, builds, runs the rendered-HTML tests and validates the Worker bundle
   without credentials.
2. Run it again with `dry_run` off. It applies D1 migrations, deploys, syncs the
   ingest key secret, and, if `SITE_URL` is set, checks the live page.
3. The site is served at `https://signals.koraiq.dev` (custom domain in
   `wrangler.jsonc`; the `koraiq.dev` zone must be on the same account and the deploy
   token needs Workers Routes: Edit) and also at `https://social-intelligence-landing.<subdomain>.workers.dev`.
   Set `SITE_URL` to it for later runs.

## Data refresh (twice a week)

The workflow also runs every Monday and Thursday at 13:20 UTC. Its build job first runs
`platform/scripts/export_site_snapshot.py`, which queries Databricks (30-day
YouTube and X counts per pilot topic, GitHub releases, and the newest evidence
links) and writes `app/data/site-snapshot.json`. The export also includes GitHub adoption (stars, forks, releases) from `gold_entity_adoption` / `gold_repo_adoption`; a star count that falls is treated as a reset on GitHub, so its 30-day growth is exported as null with `starsReset` true. The site is then built, tested
and, on scheduled runs, deployed. Nothing is committed back to git. It needs the
repo secrets `DATABRICKS_HOST` and `DATABRICKS_TOKEN`; the optional variable
`DATABRICKS_WAREHOUSE_ID` overrides the default warehouse. The export refuses to
write if both totals are zero or no evidence is found, which fails the build.

Evidence rule and its limit: the newest YouTube videos from the last 7 days that
matched both a topic rule and a named technology (up to 3, distinct topics), skipping
job, hiring and retweet text. X posts count in the topic cards but are not used as
evidence: on 2026-12-11 the newest matching X posts were mostly job seekers,
networking and promos. This is automatic, so an item can occasionally be off-topic.

Run it by hand:

```bash
gh workflow run "Site deploy (Cloudflare)" -f dry_run=false -f refresh_data=true
```

The `site-snapshot.json` in git is only the fallback: the last committed copy,
used when a run does not refresh (`refresh_data=false`) and for local builds.

## After the move

- **Collectors:** update the repo variable `PIPELINE_STATUS_URL` to
  `<site>/api/pipeline-status`. Until then, status heartbeats keep going to the
  old copy.
- **Old site:** the `chatgpt.site` URL stops matching `main` once you stop
  publishing there. Update any links you have shared. The repo no longer holds
  `.openai/hosting.json`; delete the old project in the Codex app.
- **D1 data:** the new database starts empty. `pipeline_status` refills on the
  next collector run; nothing else is stored in it.

## Local checks (no account needed)

```bash
npm run build
npx wrangler deploy --dry-run --outdir /tmp/wrangler-out --config deploy/cloudflare/wrangler.jsonc
```

## Known caveats

- The `IMAGES` binding powers `/_vinext/image`. Images transformations have a
  free monthly allowance; check current Cloudflare limits for your plan.
- The deploy config is hand-written. If a `vinext` upgrade changes the build
  output shape (`dist/server`, `dist/client`), re-run the dry run and compare with
  the generated `dist/server/wrangler.json`.
- Deploy has not been run end to end against a real account. Only the offline
  dry run and the workflow's YAML structure were checked.
