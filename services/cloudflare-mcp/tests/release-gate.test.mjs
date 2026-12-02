import assert from "node:assert/strict";
import test from "node:test";
import { unstable_dev } from "wrangler";
import { releaseBlock } from "../src/release-gate.mjs";

test("development MCP requires the local channel and a loopback hostname", () => {
  for (const host of ["localhost", "127.0.0.1", "[::1]"]) {
    assert.equal(releaseBlock("local", host), null);
  }
  for (const [channel, host] of [
    [undefined, "localhost"],
    ["", "localhost"],
    ["preview", "localhost"],
    ["local", "gateway.example.org"]
  ]) {
    assert.equal(releaseBlock(channel, host).error, "RELEASE_CHANNEL_BLOCKED");
  }
});

for (const [env, expectedError] of [
  ["staging", "STAGING_OAUTH_NOT_CONFIGURED"],
  ["production", "PRODUCTION_GATE_BLOCKED"]
]) {
  test(`${env} Worker serves liveness, blocks readiness and the MCP entry point`, async () => {
    const worker = await unstable_dev("src/index.ts", {
      config: "wrangler.jsonc",
      env,
      local: true,
      ip: "127.0.0.1",
      port: 0,
      inspectorPort: 0,
      logLevel: "error",
      experimental: { disableExperimentalWarning: true, disableDevRegistry: true, watch: false }
    });
    try {
      const health = await worker.fetch("/health");
      assert.equal(health.status, 200);
      const data = await health.json();
      assert.equal(data.release_channel, env);
      assert.deepEqual(data.tools, []);
      const ready = await worker.fetch("/ready");
      assert.equal(ready.status, 503);
      assert.equal((await ready.json()).ready, false);
      const call = await worker.fetch("/mcp", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list", params: {} })
      });
      assert.equal(call.status, 503);
      assert.equal(call.headers.get("cache-control"), "no-store");
      assert.equal((await call.json()).error, expectedError);
    } finally {
      await worker.stop();
    }
  });
}

test("configured staging advertises OAuth and protects MCP before consent", async () => {
  const origin = "https://consultx-engineering-mcp-staging.njajrehwaseem.workers.dev";
  const worker = await unstable_dev("src/index.ts", {
    config: "wrangler.jsonc",
    env: "staging",
    local: true,
    port: 0,
    logLevel: "error",
    upstreamProtocol: "https",
    var: ["GOOGLE_CLIENT_ID:fixture", "GOOGLE_CLIENT_SECRET:fixture", "GOOGLE_TEST_EMAIL:test@example.test"],
    experimental: { disableExperimentalWarning: true, disableDevRegistry: true, watch: false }
  });
  try {
    const check = (path, init) => worker.fetch(origin + path, init);
    for (const headers of [{}, { Authorization: "Bearer invalid" }]) {
      const response = await check("/mcp", { headers });
      assert.equal(response.status, 401);
      assert.match(response.headers.get("www-authenticate"), /resource_metadata=/);
    }
    const resource = await check("/.well-known/oauth-protected-resource/mcp");
    assert.equal(resource.status, 200);
    assert.equal((await resource.json()).resource, origin + "/mcp");
    const metadata = await check("/.well-known/oauth-authorization-server");
    assert.equal(metadata.status, 200);
    assert.equal((await metadata.json()).issuer, origin);
    const register = (redirectUri) => check("/oauth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ redirect_uris: [redirectUri], token_endpoint_auth_method: "none" })
    });
    assert.equal((await register("https://example.test/callback")).status, 400);
    const redirectUri = "https://chatgpt.com/connector_platform_oauth_redirect";
    const registration = await register(redirectUri);
    assert.equal(registration.status, 201);
    const { client_id } = await registration.json();
    const query = new URLSearchParams({
      client_id, redirect_uri: redirectUri, response_type: "code",
      resource: origin + "/mcp", scope: "mcp:calculations", state: "fixture",
      code_challenge: "a".repeat(43), code_challenge_method: "S256"
    });
    const consent = await check("/authorize?" + query);
    assert.equal(consent.status, 200);
    assert.match(consent.headers.get("content-security-policy"), /frame-ancestors 'none'/);
    const handle = (await consent.text()).match(/name="handle" value="([^"]+)"/)[1];
    const body = new URLSearchParams({ handle, decision: "allow" });
    const submit = (headers) => check("/authorize", { method: "POST", body, headers, redirect: "manual" });
    assert.equal((await submit({})).status, 400);
    const cookie = consent.headers.getSetCookie().map((value) => value.split(";")[0]).join("; ");
    const upstream = await submit({ Cookie: cookie });
    assert.equal(upstream.status, 302);
    const google = new URL(upstream.headers.get("location"));
    assert.equal(google.origin, "https://accounts.google.com");
    assert.equal(google.searchParams.get("redirect_uri"), origin + "/oauth/google/callback");
    assert.equal(google.searchParams.get("code_challenge_method"), "S256");
    assert.equal((await check("/oauth/google/callback?state=" + google.searchParams.get("state"))).status, 400);
  } finally {
    await worker.stop();
  }
});
