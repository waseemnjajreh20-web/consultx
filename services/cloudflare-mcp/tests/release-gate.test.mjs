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
      assert.equal((await worker.fetch("/simulation")).status, 404);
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
    const viewer = await check("/simulation");
    assert.equal(viewer.status, 200);
    assert.match(viewer.headers.get("content-type"), /text\/html/);
    assert.match(viewer.headers.get("content-security-policy"), /frame-ancestors 'none'/);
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
    const policy = consent.headers.get("content-security-policy");
    assert.match(policy, /frame-ancestors 'none'/);
    assert.ok(policy.split("; ").includes("form-action 'self' https://accounts.google.com https://chatgpt.com"));
    const handle = (await consent.text()).match(/name="handle" value="([^"]+)"/)[1];
    const body = new URLSearchParams({ handle, decision: "allow" });
    const submit = (headers) => check("/authorize", { method: "POST", body, headers, redirect: "manual" });
    const missingConsentCookie = await submit({});
    assert.equal(missingConsentCookie.status, 400);
    assert.match(await missingConsentCookie.text(), /ConsultX Staging approval lost its browser session/);
    const cookie = consent.headers.getSetCookie().map((value) => value.split(";")[0]).join("; ");
    const upstream = await submit({ Cookie: cookie });
    assert.equal(upstream.status, 302);
    const google = new URL(upstream.headers.get("location"));
    assert.equal(google.origin, "https://accounts.google.com");
    assert.equal(google.searchParams.get("redirect_uri"), origin + "/oauth/google/callback");
    assert.equal(google.searchParams.get("code_challenge_method"), "S256");
    const callback = "/oauth/google/callback?state=" + google.searchParams.get("state");
    const missingCallbackCookie = await check(callback);
    assert.equal(missingCallbackCookie.status, 400);
    assert.match(await missingCallbackCookie.text(), /Google callback lost its browser session/);
    const upstreamCookie = upstream.headers.getSetCookie()
      .find((value) => value.startsWith("__Host-oauth-upstream-")).split(";")[0];
    const denied = await check(callback + "&error=access_denied", {
      headers: { Cookie: upstreamCookie }, redirect: "manual"
    });
    assert.equal(denied.status, 302);
    assert.equal(new URL(denied.headers.get("location")).searchParams.get("error"), "access_denied");
  } finally {
    await worker.stop();
  }
});

test("QA-001 and QA-003 enforce validation and velocity on direct Worker MCP requests", async () => {
  const pipe = { flow_lpm: 500, length_m: 100, diameter_mm: 100, c_factor: 120 };
  const worker = await unstable_dev("src/index.ts", {
    config: "wrangler.jsonc", local: true, port: 0, logLevel: "error",
    experimental: { disableExperimentalWarning: true, disableDevRegistry: true, watch: false }
  });
  let id = 0;
  async function request(method, params = {}) {
    const response = await worker.fetch("http://127.0.0.1/mcp", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream" },
      body: JSON.stringify({ jsonrpc: "2.0", id: ++id, method, params })
    });
    assert.equal(response.status, 200);
    const body = await response.text();
    return JSON.parse(body.startsWith("{") ? body : body.split("\n").find((line) => line.startsWith("data: ")).slice(6));
  }
  const call = (name, args) => request("tools/call", { name, arguments: args });

  try {
    const { result: { tools } } = await request("tools/list");
    assert.deepEqual(tools.map(({name}) => name).sort(), [
      "calculate_density_area_flow", "calculate_pipe_friction", "calculate_water_storage"
    ]);
    // The combined worker must not expose drawing dispatch in local/unauthenticated mode.
    const deniedDrawing = await call("consultx_pdf_inventory", {
      project_id:"a".repeat(32), file_id:"b".repeat(32), request_id:"c".repeat(32), options:{page:1}
    });
    assert.ok(deniedDrawing.error || deniedDrawing.result?.isError === true);
    assert.equal(deniedDrawing.result?.structuredContent?.artifact_id, undefined);
    assert.match(tools.find(({ name }) => name === "calculate_pipe_friction").description, /above 10 m\/s/);
    const uri = "ui://consultx/simulation-v1.html";
    const resource = await request("resources/read", { uri });
    const [widget] = resource.result.contents;
    assert.equal(widget.mimeType, "text/html;profile=mcp-app");
    assert.match(widget.text, /three@0\.160\.1/);
    assert.deepEqual(widget._meta.ui.csp.resourceDomains, ["https://cdn.jsdelivr.net"]);
    for (const { name, inputSchema: { properties }, _meta } of tools) {
      assert.equal(_meta.ui.resourceUri, uri);
      const fields = Object.entries(properties).filter(([key]) => key !== "code_reference");
      const base = Object.fromEntries(fields.map(([key, { minimum }]) => [key, minimum]));
      assert.equal((await call(name, base)).result.structuredContent.approval, "NOT_APPROVED");
      for (const [key, { minimum, maximum }] of fields) {
        const { [key]: removed, ...omitted } = base;
        for (const args of [
          omitted, { ...base, extra_field: 1 },
          ...[minimum / 2, maximum + 1, 0, -1, "42", null].map((value) => ({ ...base, [key]: value }))
        ]) {
          const response = await call(name, args);
          assert.ok(response.error || response.result?.isError === true, name + " " + key);
          assert.equal(response.result?.structuredContent, undefined);
        }
      }
    }
    for (const velocity of [9.999, 10, 10.001]) {
      const flow_lpm = velocity * (Math.PI * 0.1 ** 2 / 4) * 60_000;
      const { result } = await call("calculate_pipe_friction", { ...pipe, flow_lpm });
      if (velocity <= 10) {
        assert.ok(!result.isError);
        assert.ok(result.structuredContent.pressure_loss_kpa > 0);
      } else {
        assert.equal(result.isError, true);
        assert.equal(result.structuredContent.error, "PIPE_VELOCITY_LIMIT_EXCEEDED");
        assert.equal(result.structuredContent.pressure_loss_kpa, undefined);
      }
    }
    const { result } = await call("calculate_water_storage", {
      flow_lpm: 100, duration_min: 60,
      code_reference: { document: "SBC 801", edition: "2024", section: "fixture" }
    });
    assert.equal(result.structuredContent.usable_volume_m3, 6);
    assert.equal(result.structuredContent.visualization_url, "http://127.0.0.1/simulation");
    assert.equal(result.structuredContent.code_reference.status, "SOURCE_UNAVAILABLE");
    assert.equal(result.structuredContent.approval, "NOT_APPROVED");
  } finally {
    await worker.stop();
  }
});
