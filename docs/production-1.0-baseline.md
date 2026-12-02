# ConsultX Engineering Production 1.0 baseline

Captured 2026-12-02 before any production change.

## Live production

- Endpoint: `https://consultx-engineering-mcp.njajrehwaseem.workers.dev/mcp`
- Health version: `1.4.0-pilot`
- MCP initialize protocol: `2025-03-26`
- Tools: `calculate_water_storage`, `calculate_density_area_flow`,
  `calculate_pipe_friction`
- Valid calls reproduced the documented SI results and invalid argument names
  failed closed.
- Health reports `private_knowledge: false`, `external_engines: false`, and
  `approval: NOT_APPROVED`.
- Production was not modified. Wrangler authentication was unavailable in the
  verification environment, so a deployment identifier and configuration
  backup still require owner-authorized Cloudflare access.

## Reproducible local evidence

| Component | Result | Qualification |
|---|---:|---|
| V55 transfer/host gates | 30 passed | Packaging and transfer behavior only |
| Independent plugin packaging | 9 passed | Official plugin schema not validated |
| MCP bridge branch | 24 passed | Hand-written MCP subset; mocked backend and synthetic workflow |
| Official Cloudflare MCP candidate | 3 passed | Regression calculations only |
| TypeScript check | passed | SDK v2 Worker compiles |
| Wrangler staging dry run | passed | Bundle produced; no remote deployment |
| Local Streamable HTTP round trip | passed | initialize, tools/list, tools/call |

## Acceptance status

The new Worker candidate uses Cloudflare Agents `0.34.1` and
`@modelcontextprotocol/server` `2.4.0`. It preserves the three verified tools
and adds `/health` and `/ready`. Production readiness deliberately returns 503
for the production channel until OAuth 2.1 login/consent, tenant and project
isolation, rate limiting, durable audit evidence, negative authorization
tests, rollback proof, three independent real engineering cases, qualified
engineering review, and owner approval are complete.

No source currently demonstrates real CAD/BIM ingestion, EPANET/FDS/CFAST
execution, verified private standards retrieval, or G00-G11 closure. Those
capabilities must remain unavailable rather than be represented by synthetic
tests or placeholder tools.
