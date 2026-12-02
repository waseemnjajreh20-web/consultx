const REVIEW = Object.freeze({
  status: "ENGINEER_REVIEW_REQUIRED",
  approval: "NOT_APPROVED",
  reference_status: "No code clause or edition independently verified by this tool."
});

export const MAX_PIPE_VELOCITY_M_S = 10;
const WATER_KINEMATIC_VISCOSITY_M2_S = 1e-6;
const TURBULENT_FLOW_SCREEN_REYNOLDS = 4_000;
const LARGE_STORAGE_REVIEW_M3 = 100_000;
const LARGE_DENSITY_FLOW_REVIEW_LPM = 100_000;

export function calculateWaterStorage({ flow_lpm, duration_min }) {
  const volume = (flow_lpm * duration_min) / 1000;
  return {
    ...REVIEW,
    inputs: { flow_lpm, duration_min },
    formula: "V_m3 = Q_L/min * t_min / 1000",
    usable_volume_m3: volume,
    warnings: volume >= LARGE_STORAGE_REVIEW_M3
      ? ["Unusually large preliminary storage volume. Check units, duration and project scale."]
      : [],
    limitations: "Excludes unusable volume, reserve, refill, and code-specific simultaneous demand."
  };
}

export function calculateDensityAreaFlow({ density_mm_min, area_m2 }) {
  const flow = density_mm_min * area_m2;
  return {
    ...REVIEW,
    inputs: { density_mm_min, area_m2 },
    formula: "Q_L/min = density_mm/min * area_m2",
    theoretical_flow_lpm: flow,
    warnings: flow >= LARGE_DENSITY_FLOW_REVIEW_LPM
      ? ["Unusually large preliminary density-area flow. Check units, design area and project scale."]
      : [],
    limitations: "Not a sprinkler network hydraulic calculation or a code-required design demand."
  };
}

export function calculatePipeFriction({ flow_lpm, length_m, diameter_mm, c_factor }) {
  const flowM3s = flow_lpm / 60000;
  const diameterM = diameter_mm / 1000;
  const areaM2 = Math.PI * diameterM ** 2 / 4;
  const velocity = flowM3s / areaM2;
  const inputs = { flow_lpm, length_m, diameter_mm, c_factor };

  // Compare in input units so an exact boundary constructed from the area is accepted.
  if (flow_lpm > MAX_PIPE_VELOCITY_M_S * areaM2 * 60_000) {
    return {
      ...REVIEW,
      inputs,
      error: "PIPE_VELOCITY_LIMIT_EXCEEDED",
      velocity_m_s: velocity,
      velocity_limit_m_s: MAX_PIPE_VELOCITY_M_S,
      limitations: "The velocity ceiling is an operating limit of this tool."
    };
  }

  const reynolds = velocity * diameterM / WATER_KINEMATIC_VISCOSITY_M2_S;
  const headLossM =
    (10.67 * length_m * flowM3s ** 1.852) /
    (c_factor ** 1.852 * diameterM ** 4.8704);
  return {
    ...REVIEW,
    inputs,
    formula: "h_m = 10.67 L Q^1.852 / (C^1.852 d^4.8704); Q in m3/s, d in m",
    head_loss_m: headLossM,
    pressure_loss_kpa: headLossM * 9.80665,
    velocity_m_s: velocity,
    reynolds_number_estimated: reynolds,
    assumed_kinematic_viscosity_m2_s: WATER_KINEMATIC_VISCOSITY_M2_S,
    warnings: reynolds < TURBULENT_FLOW_SCREEN_REYNOLDS
      ? ["Estimated Reynolds number is below 4000. Hazen–Williams may be unsuitable in laminar or transitional flow. Recheck with a regime-appropriate method."]
      : [],
    limitations: "Straight pipe only; water density assumed 1000 kg/m3. Not a network solver or compliance assessment."
  };
}

export function toolResult(value) {
  return {
    content: [{ type: "text", text: JSON.stringify(value) }],
    structuredContent: value
  };
}
