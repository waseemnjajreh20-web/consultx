# Production 1.0 security and acceptance report

## Verified controls

- The current production service was inspected without modification.
- Customer drawings, licensed standards, credentials, and private indexes are
  excluded from the public repository and release packages.
- Calculation inputs are bounded and invalid field names fail closed.
- Engineering results explicitly carry `ENGINEER_REVIEW_REQUIRED` and
  `NOT_APPROVED`.
- The official Worker candidate uses Cloudflare Agents 0.34.1 and MCP server
  SDK 2.4.0 with Streamable HTTP compatibility.
- Production mode rejects `/mcp` with HTTP 503 until the release gate is
  deliberately removed after acceptance.
- GitHub CI passed plugin schema validation, package integrity, dependency
  audit, static security checks, optional-engine tests, Worker tests, Node
  20/22 bridge tests, TypeScript checking, and a Wrangler dry-run build.

## Open security gates

- A real OAuth 2.1 authorization server, login, per-client consent, revocation,
  rotation, and negative-token tests are not configured.
- Identity-backed tenant and project isolation has not been demonstrated.
- Durable audit storage, rate limiting, retention, and incident recovery are
  not implemented in the Worker candidate.
- Cloudflare deployment configuration and the last known production deployment
  ID cannot be backed up without owner-authorized account access.
- No cross-tenant test can be valid before two real isolated test identities
  and projects exist.
- Private knowledge hashes, page counts, permissions, and retrieval results
  cannot be verified because the private source package was not supplied.

## Acceptance verdict

Private Beta: **NO-GO** until OAuth, isolation, rate limiting/audit, staging
deployment, unauthorized/cross-tenant rejection, and live ChatGPT invocation
pass.

Production 1.0: **NO-GO**. G00-G11 are not closed, accepted real engineering
cases remain 0/3, rollback has not been exercised against a real deployment,
and owner approval has not been issued.

This verdict prevents an unsafe version-number promotion while preserving the
working v1.4.0-pilot production service.
