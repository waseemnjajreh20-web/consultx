# ConsultX Engineering Cloudflare MCP

Staging candidate for the official Cloudflare Workers MCP transport. It uses
Cloudflare Agents with MCP SDK v2 and preserves the three verified production
calculation tools. The existing production Worker is not modified by this
directory.

Production deployment is intentionally blocked until a real OAuth 2.1 login
and consent flow, per-user/project isolation, rate limiting, audit storage,
negative authorization tests, rollback evidence, and owner approval exist.
The `/ready` endpoint returns HTTP 503 when configured for `production` until
those gates are implemented.

Run `npm ci`, `npm test`, and `npm run check`. Use only `deploy:staging` before
the acceptance evidence is complete. Do not place tokens, customer files, or
licensed standards in this package or Wrangler variables.
