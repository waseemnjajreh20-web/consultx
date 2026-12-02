import assert from "node:assert/strict";
import test from "node:test";
import { isProductionBlocked, productionBlockedResponse } from "../src/release-gate.mjs";

test("production MCP remains fail-closed before acceptance", async () => {
  assert.equal(isProductionBlocked("production"), true);
  const response = productionBlockedResponse();
  assert.equal(response.status, 503);
  assert.equal(response.headers.get("cache-control"), "no-store");
  assert.equal((await response.json()).error, "PRODUCTION_GATE_BLOCKED");
});

test("local and staging channels remain testable", () => {
  assert.equal(isProductionBlocked("local"), false);
  assert.equal(isProductionBlocked("staging"), false);
});
