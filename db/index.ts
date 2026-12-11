import { env } from "cloudflare:workers";
import { drizzle } from "drizzle-orm/d1";
import * as schema from "./schema";

export function getDb() {
  if (!env.DB) {
    throw new Error(
      "Cloudflare D1 binding `DB` is unavailable. Bind a D1 database as `DB` in deploy/cloudflare/wrangler.jsonc (deploy) or vite.config.ts (local dev) before using the database."
    );
  }

  return drizzle(env.DB, { schema });
}
