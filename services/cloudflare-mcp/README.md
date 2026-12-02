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
