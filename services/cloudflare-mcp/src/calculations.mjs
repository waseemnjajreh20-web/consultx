// Independent server-side validation: never trust transport schema alone.
const LIMITS = Object.freeze({
  water: { flow_lpm: [0.01, 1e6], duration_min: [0.01, 1440] },
  density: { density_mm_min: [0.01, 100], area_m2: [0.01, 100000] },
  pipe: { flow_lpm: [0.01, 100000], length_m: [0.01, 10000], diameter_mm: [10, 2000], c_factor: [50, 160] }
});
export const MAX_PILOT_VELOCITY = 10;
function validate(input, limits) {
  if (!input || typeof input !== "object" || Array.isArray(input)) throw new TypeError("Expected input object");
  for (const key of Object.keys(input)) if (!Object.hasOwn(limits, key)) throw new TypeError("Unexpected input: " + key);
  for (const [key, [min, max]] of Object.entries(limits)) {
    const value = input[key];
    if (!Object.hasOwn(input, key) || typeof value !== "number" || !Number.isFinite(value) || value < min || value > max)
      throw new RangeError(key + " must be a finite number in [" + min + ", " + max + "]");
  }
  return input;
}
// Advisory screening thresholds, not SBC/NFPA requirements.
function advisory(condition, code, message) {
  return condition ? [{ code, message }] : [];
}
const REVIEW = Object.freeze({
  status: "ENGINEER_REVIEW_REQUIRED",
  approval: "NOT_APPROVED",
  reference_status: "No code clause or edition independently verified by this tool.",
  code_verification: "NOT_VERIFIED",
  verified_references: []
});

export function calculateWaterStorage(input) {
  const { flow_lpm, duration_min } = validate(input, LIMITS.water);
  return {
    ...REVIEW,
    inputs: { flow_lpm, duration_min },
    formula: "V_m3 = Q_L/min * t_min / 1000",
    usable_volume_m3: (flow_lpm * duration_min) / 1000,
    warnings: advisory(flow_lpm * duration_min / 1000 > 10000, "UNUSUAL_STORAGE", "Volume exceeds 10,000 m3 screening threshold; confirm units and scope. Not a code limit."),
    limitations: "Excludes unusable volume, reserve, refill, and code-specific simultaneous demand."
  };
}

export function calculateDensityAreaFlow(input) {
  const { density_mm_min, area_m2 } = validate(input, LIMITS.density);
  return {
    ...REVIEW,
    inputs: { density_mm_min, area_m2 },
    formula: "Q_L/min = density_mm/min * area_m2",
    theoretical_flow_lpm: density_mm_min * area_m2,
    warnings: advisory(density_mm_min * area_m2 > 100000, "UNUSUAL_FLOW", "Flow exceeds 100,000 L/min screening threshold; confirm units and scope. Not a code limit."),
    limitations: "Not a sprinkler network hydraulic calculation or a code-required design demand."
  };
}

export function calculatePipeFriction(input) {
  const { flow_lpm, length_m, diameter_mm, c_factor } = validate(input, LIMITS.pipe);
  const flowM3s = flow_lpm / 60000;
  const diameterM = diameter_mm / 1000;
  const velocity = flowM3s / (Math.PI * diameterM ** 2 / 4);
  if (velocity > MAX_PILOT_VELOCITY) throw new RangeError("Velocity exceeds pilot calculation range (10 m/s); check inputs.");
  // Screening only: nominal water kinematic viscosity at approximately 20 C.
  const reynolds = velocity * diameterM / 1.004e-6;
  const headLossM =
    (10.67 * length_m * flowM3s ** 1.852) /
    (c_factor ** 1.852 * diameterM ** 4.8704);
  return {
    ...REVIEW,
    inputs: { flow_lpm, length_m, diameter_mm, c_factor },
    formula: "h_m = 10.67 L Q^1.852 / (C^1.852 d^4.8704); Q in m3/s, d in m",
    head_loss_m: headLossM,
    pressure_loss_kpa: headLossM * 9.80665,
    velocity_m_s: velocity,
    reynolds_estimate: reynolds,
    warnings: advisory(reynolds < 4000, "LOW_REYNOLDS", "Estimated Reynolds number below 4000; Hazen-Williams may be unsuitable. Consider Darcy-Weisbach with verified fluid properties."),
    limitations: "Straight pipe only; water density assumed 1000 kg/m3. Not a network solver or compliance assessment."
  };
}

export function toolResult(value) {
  return {
    content: [{ type: "text", text: JSON.stringify(value) }],
    structuredContent: value
  };
}
