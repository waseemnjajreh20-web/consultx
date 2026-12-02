const REVIEW = Object.freeze({
  status: "ENGINEER_REVIEW_REQUIRED",
  approval: "NOT_APPROVED",
  reference_status: "No code clause or edition independently verified by this tool."
});

export function calculateWaterStorage({ flow_lpm, duration_min }) {
  return {
    ...REVIEW,
    inputs: { flow_lpm, duration_min },
    formula: "V_m3 = Q_L/min * t_min / 1000",
    usable_volume_m3: (flow_lpm * duration_min) / 1000,
    limitations: "Excludes unusable volume, reserve, refill, and code-specific simultaneous demand."
  };
}

export function calculateDensityAreaFlow({ density_mm_min, area_m2 }) {
  return {
    ...REVIEW,
    inputs: { density_mm_min, area_m2 },
    formula: "Q_L/min = density_mm/min * area_m2",
    theoretical_flow_lpm: density_mm_min * area_m2,
    limitations: "Not a sprinkler network hydraulic calculation or a code-required design demand."
  };
}

export function calculatePipeFriction({ flow_lpm, length_m, diameter_mm, c_factor }) {
  const flowM3s = flow_lpm / 60000;
  const diameterM = diameter_mm / 1000;
  const headLossM =
    (10.67 * length_m * flowM3s ** 1.852) /
    (c_factor ** 1.852 * diameterM ** 4.8704);
  return {
    ...REVIEW,
    inputs: { flow_lpm, length_m, diameter_mm, c_factor },
    formula: "h_m = 10.67 L Q^1.852 / (C^1.852 d^4.8704); Q in m3/s, d in m",
    head_loss_m: headLossM,
    pressure_loss_kpa: headLossM * 9.80665,
    velocity_m_s: flowM3s / (Math.PI * diameterM ** 2 / 4),
    limitations: "Straight pipe only; water density assumed 1000 kg/m3. Not a network solver or compliance assessment."
  };
}

export function toolResult(value) {
  return {
    content: [{ type: "text", text: JSON.stringify(value) }],
    structuredContent: value
  };
}
