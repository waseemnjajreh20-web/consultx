import assert from "node:assert/strict";
import test from "node:test";
import {
  calculateDensityAreaFlow,
  calculatePipeFriction,
  calculateWaterStorage
} from "../src/calculations.mjs";

test("water storage preserves the production baseline result", () => {
  const result = calculateWaterStorage({ flow_lpm: 1000, duration_min: 30 });
  assert.equal(result.usable_volume_m3, 30);
  assert.equal(result.approval, "NOT_APPROVED");
});

test("density-area flow preserves the production baseline result", () => {
  const result = calculateDensityAreaFlow({ density_mm_min: 5, area_m2: 140 });
  assert.equal(result.theoretical_flow_lpm, 700);
});

test("pipe friction preserves the production baseline result", () => {
  const result = calculatePipeFriction({ flow_lpm: 1000, length_m: 30, diameter_mm: 100, c_factor: 120 });
  assert.ok(Math.abs(result.head_loss_m - 1.7057127303034663) < 1e-12);
  assert.ok(Math.abs(result.pressure_loss_kpa - 16.727327746630486) < 1e-12);
  assert.ok(Math.abs(result.velocity_m_s - 2.1220659078919377) < 1e-12);
});
