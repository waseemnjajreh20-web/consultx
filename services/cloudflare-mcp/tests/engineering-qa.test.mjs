import assert from "node:assert/strict";
import test from "node:test";
import { unstable_dev } from "wrangler";
import { calculateDensityAreaFlow, calculatePipeFriction, calculateWaterStorage } from "../src/calculations.mjs";
import { getCodeReference } from "../src/code-reference.mjs";

const pipe = { flow_lpm: 500, length_m: 100, diameter_mm: 100, c_factor: 120 };

test("QA-002 estimates Reynolds and flags low-flow model suitability", () => {
  const normal = calculatePipeFriction(pipe);
  assert.ok(Math.abs(normal.pressure_loss_kpa - 15.445350197170914) < 1e-10);
  assert.ok(Math.abs(normal.reynolds_number_estimated - 106103.29539459689) < 1e-9);
  assert.deepEqual(normal.warnings, []);
  const low = calculatePipeFriction({ ...pipe, flow_lpm: 0.01 });
  assert.ok(low.reynolds_number_estimated < 4000);
  assert.match(low.warnings[0], /laminar or transitional/);
  assert.equal(low.approval, "NOT_APPROVED");
});

test("QA-004 flags unusually large values without changing the formulas", () => {
  const volume = calculateWaterStorage({ flow_lpm: 1_000_000, duration_min: 1440 });
  const flow = calculateDensityAreaFlow({ density_mm_min: 100, area_m2: 100_000 });
  assert.equal(volume.usable_volume_m3, 1_440_000);
  assert.equal(flow.theoretical_flow_lpm, 10_000_000);
  assert.equal(volume.warnings.length, 1);
  assert.equal(flow.warnings.length, 1);
  assert.deepEqual(calculateWaterStorage({ flow_lpm: 100, duration_min: 60 }).warnings, []);
  assert.deepEqual(calculateDensityAreaFlow({ density_mm_min: 5, area_m2: 139 }).warnings, []);
});

test("QA-005 accepts exact reviewed provenance only from the private binding", async () => {
  const requested = { document: "SBC 801", edition: "2024", section: "fixture" };
  const evidence = {
    ...requested, verification_status: "VERIFIED_PRIMARY", pdf_page: 1,
    source_sha256: "a".repeat(64), source_locator: "Synthetic evidence fixture"
  };
  const store = {
    async get(key, type) {
      assert.equal(key, JSON.stringify(["SBC 801", "2024", "fixture"]));
      assert.equal(type, "json");
      return evidence;
    }
  };
  assert.equal((await getCodeReference(undefined, requested)).status, "SOURCE_UNAVAILABLE");
  assert.deepEqual(await getCodeReference(store, requested), { status: "VERIFIED_REFERENCE_LOCATED", evidence });
  for (const invalid of [
    null, { ...evidence, source_sha256: "unverified" },
    { ...evidence, verification_status: "CANDIDATE" }, { ...evidence, edition: "2021" }
  ]) {
    assert.equal((await getCodeReference({ get: async () => invalid }, requested)).status, "NO_VERIFIED_MATCH");
  }
  const unavailable = { get: async () => { throw Error("fixture outage"); } };
  assert.equal((await getCodeReference(unavailable, requested)).status, "SOURCE_UNAVAILABLE");
});

test("QA-001 and QA-003 enforce validation and velocity on direct Worker MCP requests", async () => {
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
    assert.match(tools.find(({ name }) => name === "calculate_pipe_friction").description, /above 10 m\/s/);
    for (const { name, inputSchema: { properties } } of tools) {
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
    assert.equal(result.structuredContent.code_reference.status, "SOURCE_UNAVAILABLE");
    assert.equal(result.structuredContent.approval, "NOT_APPROVED");
  } finally {
    await worker.stop();
  }
});
