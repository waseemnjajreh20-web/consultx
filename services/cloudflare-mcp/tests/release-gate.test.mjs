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
