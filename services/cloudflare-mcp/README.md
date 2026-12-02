# ConsultX Engineering Cloudflare MCP

Staging candidate for the official Cloudflare Workers MCP transport. It uses
Cloudflare Agents with MCP SDK v2 and preserves the three verified production
calculation tools. The existing production Worker is not modified by this
directory.

Production deployment is intentionally blocked until a real OAuth 2.1 login
and consent flow, per-user/project isolation, rate limiting, audit storage,
negative authorization tests, rollback evidence, and owner approval exist.
In the staging configuration, the OAuth provider, issuer, and protected resource
identifier each have status `NOT_CONFIGURED`. The configured Worker name is
`consultx-engineering-mcp-staging`. Both hosted channels return HTTP 503 on
`/mcp` and `/ready`. Liveness is available on `/health`. Local MCP development
requires the `local` channel and a loopback request hostname.

Run `npm ci`, `npm test`, and `npm run check`. For a remote staging deployment,
present the verified production backup identifier and staging Worker name to
the owner and wait for explicit approval. See the
[backup and rollback procedure](../../docs/production-1.0-rollback.md).
