// Internal service boundary. Inject only installed dependencies and a project
// already authorized for the current principal. No signing material belongs here.
import { createHash, verify, KeyObject } from 'node:crypto';
import { SOURCE_GATES } from './cad-release-gate.mjs';
import { createStagedPipeReview } from './staged-pipe-review.mjs';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const hash = v => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
const validId = v => typeof v === 'string' && v.length > 0 && v.trim() === v && v.length <= 200;
const domain = 'consultx/staging/pipe-review/v1';

export function createVerifiedPipeReview({
  channel, projectId, reviewerKey, readAttestation, readSource
} = {}) {
  if (channel !== 'staging' || !validId(projectId) ||
      !(reviewerKey instanceof KeyObject) || reviewerKey.type !== 'public' ||
      reviewerKey.asymmetricKeyType !== 'ed25519' ||
      typeof readAttestation !== 'function' || typeof readSource !== 'function') {
    return createStagedPipeReview();
  }
  return createStagedPipeReview({ channel, verifySourceAudit: async job => {
    const { inputHash, sources, model } = job;
    const modelHash = digest(JSON.stringify(model));
    const record = await readAttestation({ projectId, inputHash, modelHash });
    const { payload, signature } = record;
    if (typeof payload !== 'string' || !Buffer.isBuffer(signature) ||
        signature.length !== 64 || !verify(null, Buffer.from(payload), reviewerKey, signature)) {
      return null;
    }
    const a = JSON.parse(payload);
    const current = () => Number.isSafeInteger(a.issuedAt) && Number.isSafeInteger(a.expiresAt) &&
      a.issuedAt <= Date.now() && Date.now() < a.expiresAt;
    if (a.purpose !== domain || a.projectId !== projectId || !current() ||
        a.modelHash !== modelHash || a.sourceHash !== inputHash || a.status !== 'VERIFIED' ||
        !Array.isArray(a.sources) || a.sources.length !== sources.length ||
        !SOURCE_GATES.every(k => a.gates?.[k] === 'PASS' && hash(a.evidenceHashes?.[k]))) {
      return null;
    }
    const index = new Map(a.sources.map(s => [s.id, s]));
    const checkedSourceIds = [];
    for (const { id, sha256 } of sources) {
      const source = index.get(id);
      if (!validId(id) || !hash(sha256) || source?.sha256 !== sha256 ||
          !Array.isArray(source.handles) || !source.handles.every(validId)) return null;
      const handles = new Set(source.handles);
      if (handles.size !== source.handles.length) return null;
      index.set(id, { ...source, handles });
    }
    for (const pipe of model.pipes) {
      const source = index.get(pipe.sourceId);
      if (!source || !Array.isArray(pipe.handles) || !pipe.handles.length ||
          !pipe.handles.every(h => source.handles.has(h))) return null;
    }
    // Resolve only signed IDs. Never accept bytes, file paths or URLs from the job.
    for (const { id, sha256 } of sources) {
      const bytes = await readSource({ projectId, id });
      if (!Buffer.isBuffer(bytes) || !bytes.length || digest(bytes) !== sha256) return null;
      checkedSourceIds.push(id);
    }
    if (!current()) return null;
    return { status: a.status, sourceHash: inputHash, modelHash, gates: a.gates, checkedSourceIds };
  }});
}
