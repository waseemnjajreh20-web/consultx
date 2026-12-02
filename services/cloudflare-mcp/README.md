# ConsultX Engineering Cloudflare MCP

The staging Worker uses Cloudflare Agents and MCP SDK v2 for the three
preliminary engineering calculations. The local channel accepts only
loopback requests. The production channel's release gate remains closed.

## Connect ChatGPT to staging

Create a Google OAuth web application in [Google Auth Platform](https://console.cloud.google.com/auth/clients).
Use the external testing audience and add the authorized Google account as a
test user. Register this exact redirect URI:

```text
https://consultx-engineering-mcp-staging.njajrehwaseem.workers.dev/oauth/google/callback
```

Store `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_TEST_EMAIL`
as encrypted secrets on `consultx-engineering-mcp-staging`. The last
setting limits access to the specified verified Google email address.
Staging returns HTTP 503 from `/ready` and `/mcp` until the bindings are present.

In ChatGPT, create a custom app using OAuth and the MCP URL
`https://consultx-engineering-mcp-staging.njajrehwaseem.workers.dev/mcp`.
The Worker supplies OAuth discovery and supports ChatGPT client metadata
and dynamic registration. ConsultX handles app consent before redirecting
to Google. Google verifies identity and the staging Worker issues the
MCP grant. Only the MCP token is sent to the MCP client.

Verify that `/mcp` returns HTTP 401 with an OAuth challenge for both missing
and invalid bearer tokens. In ChatGPT, connect the app, approve access,
sign in with the test account, and ask it to run `calculate_water_storage`
with 100 L/min and 60 minutes. Verify that it returns 6,000 L.

Run `npm ci`, `npm test`, and `npm run check` for local verification.

## Engineering QA

The pipe-friction tool rejects velocities above 10 m/s. This is an operating
limit of the tool. The Reynolds screening estimate assumes a kinematic
viscosity of 1.0 × 10⁻⁶ m²/s, representative of water near 20 °C. Values
below 4,000 trigger a model suitability warning. Storage of 100,000 m³ or
more and density-area flow of 100,000 L/min or more trigger project-scale
review warnings. These are engineering review triggers. The formulas and
valid numeric results are preserved.

All three tools accept an optional `code_reference` with `document`,
`edition`, and `section`. The Worker looks up that exact locator in the
optional private KV binding `VERIFIED_CODE_REFERENCES`. Keys are JSON
arrays in the order document, edition, section. Only records curated by
the authorized source reviewer may be written there. Records carry the
same document, edition and section, plus `verification_status` equal to
`VERIFIED_PRIMARY`, a positive `pdf_page`, `source_sha256` and a
`source_locator`. Keep licensed source text outside the binding and this
repository. The binding is currently unconfigured. A matched record
supplies provenance for the reviewer. Every calculation retains
`ENGINEER_REVIEW_REQUIRED` and `NOT_APPROVED`.

The QA tests send requests directly to the Worker runtime without ChatGPT
client validation. The hosted acceptance run requires an authenticated
Staging client and a deployed candidate revision. Confirm an ordinary tool
call passes, a valid Bearer token with invalid tool arguments produces an
MCP error without calculation output, and unauthenticated calls return 401.
