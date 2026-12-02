# Living roadmap — Production 1.0

## Completed

- Baseline live v1.4.0-pilot health, MCP negotiation, tool discovery, valid
  calls, and invalid-input behavior.
- V55 transfer tests: 30 passed.
- Independent plugin validation and official schema CI.
- MCP bridge integration and 24-test regression suite on Node 20/22.
- Official Cloudflare MCP SDK v2 staging candidate with the three baseline
  tools, health/readiness, production fail-closed gate, CI, and dry-run build.
- Draft PR #41; no production change.

## Next owner-enabled stage

1. Grant owner-controlled Cloudflare access and capture the current deployment
   backup and ID.
2. Select and configure the real OAuth identity provider and consent flow.
3. Add project grants, tenant isolation, durable audit storage, and rate limits.
4. Deploy the isolated staging Worker and execute official-client, OAuth,
   unauthorized, cross-tenant, recovery, and load tests.
5. Connect the private Plugin/Skill to staging and verify from ChatGPT Web,
   Mobile, Desktop, and Codex where supported.

## Engineering acceptance stage

1. Supply three distinct authorized real project cases with originals,
   revisions, units, expected evidence, and named qualified reviewers.
2. Supply authorized private code sources and validate hashes, editions, pages,
   retrieval, and permissions.
3. Execute only engines proven available for each case; report unavailable
   FDS/CFAST/DWG functions honestly.
4. Close G00-G11 with reproducible evidence and independent sign-off.
5. Exercise staging rollback, obtain explicit owner approval, then promote and
   validate Production 1.0.
