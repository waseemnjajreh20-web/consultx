// Internal staging preview only. Bind the verifier at service startup, never from a job.
// No CAD export, release authorization, network balancing or pump sizing.
import { createHash } from 'node:crypto';
import { assessSourceAudit } from './cad-release-gate.mjs';

const blocked = code => ({ code, status: 'HOLD', finalDelivery: false });
const id = v => typeof v === 'string' && v.length <= 200 && v.trim().length > 0;
const positive = v => Number.isFinite(v) && v > 0;
const xyz = p => Array.isArray(p) && p.length === 3 &&
  [0, 1, 2].every(i => Number.isFinite(p[i]) && Math.abs(p[i]) <= 1e7);

function calculate(pipe, sources) {
  const { sourceId, handles, route_m, flow_lpm, internal_diameter_mm, c_factor } = pipe;
  if (!id(pipe.id) || !id(pipe.material) || !sources.has(sourceId) ||
      !Array.isArray(handles) || !handles.length || !Array.from(handles).every(id) ||
      ![flow_lpm, internal_diameter_mm, c_factor].every(positive) ||
      !Array.isArray(route_m) || route_m.length < 2 || !Array.from(route_m).every(xyz)) {
    throw new TypeError('Missing pipe evidence');
  }
  let length_m = 0;
  for (let i = 1; i < route_m.length; i++) {
    const length = Math.hypot(...route_m[i].map((v, j) => v - route_m[i - 1][j]));
    if (!positive(length)) throw new RangeError('Degenerate segment');
    length_m += length;
  }
  const diameter = internal_diameter_mm / 1000;
  const flow = flow_lpm / 60000;
  const velocity_m_s = 4 * flow / (Math.PI * diameter ** 2);
  const friction_m = 10.67 * length_m * (flow / c_factor) ** 1.852 / diameter ** 4.8704;
  if (![velocity_m_s, friction_m].every(positive)) throw new RangeError('Invalid result');
  return { id: pipe.id, sourceId, handles, length_m,
    elevation_change_m: route_m.at(-1)[2] - route_m[0][2], velocity_m_s, friction_m };
}

// The installed adapter must check the exact model against independent source
// records, including route handles and levels, and attest its SHA-256 digest.
export function createStagedPipeReview({ channel, verifySourceAudit } = {}) {
  return async function review(request) {
    if (channel !== 'staging' || typeof verifySourceAudit !== 'function') {
      return blocked('VERIFIER_REQUIRED');
    }
    try {
      const { inputHash, sources, model } = structuredClone(request);
      if (typeof inputHash !== 'string' || !/^[a-f0-9]{64}$/.test(inputHash) ||
          !Array.isArray(sources) || !sources.length || !sources.every(s => id(s?.id)) ||
          new Set(sources.map(s => s.id)).size !== sources.length ||
          model?.unit !== 'm' || !Array.isArray(model.pipes) || !model.pipes.length) {
        return blocked('INPUT_INCOMPLETE');
      }
      const snapshot = { inputHash, sources, model };
      const modelHash = createHash('sha256').update(JSON.stringify(model)).digest('hex');
      const audit = await verifySourceAudit(structuredClone(snapshot));
      const gate = assessSourceAudit(audit, snapshot);
      if (!gate.ok) return blocked(gate.code);
      if (audit.modelHash !== modelHash) return blocked('MODEL_NOT_VERIFIED');
      const ids = new Set(sources.map(s => s.id));
      const pipes = Array.from(model.pipes, p => calculate(p, ids));
      if (new Set(pipes.map(p => p.id)).size !== pipes.length) return blocked('DUPLICATE_PIPE');
      return { status: 'ENGINEER_REVIEW_REQUIRED', finalDelivery: false,
        scope: 'WATER_STRAIGHT_PIPE_FRICTION_ONLY', inputHash, modelHash, pipes };
    } catch {
      return blocked('REVIEW_UNAVAILABLE');
    }
  };
}
