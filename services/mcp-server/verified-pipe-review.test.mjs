import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { SOURCE_GATES } from './cad-release-gate.mjs';
import { createVerifiedPipeReview } from './verified-pipe-review.mjs';

// Ephemeral keys and synthetic input only. No production approval is created.
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const keys = generateKeyPairSync('ed25519');
function setup() {
  const projectId = 'test-project';
  const bytes = [Buffer.from('test-source'), Buffer.from('test-levels')];
  const sources = bytes.map((b,i) => ({ id: String(i), sha256: digest(b) }));
  const job = { inputHash: digest('test-job'), sources, model: { unit: 'm', pipes: [
    { id: 'demo', sourceId: '0', handles: ['A'], material: 'test', c_factor: 120,
      flow_lpm: 1000, internal_diameter_mm: 100, route_m: [[0,0,0],[0,0,30]] }
  ] }};
  const audit = { purpose: 'consultx/staging/pipe-review/v1', projectId,
    sourceHash: job.inputHash, modelHash: digest(JSON.stringify(job.model)),
    status: 'VERIFIED', issuedAt: Date.now()-1000, expiresAt: Date.now()+60000,
    sources: sources.map(s => ({...s, handles: ['A']})),
    gates: Object.fromEntries(SOURCE_GATES.map(k => [k,'PASS'])),
    evidenceHashes: Object.fromEntries(SOURCE_GATES.map(k => [k,digest(k)])) };
  const reads = [];
  const config = { channel:'staging', projectId, reviewerKey:keys.publicKey,
    readAttestation: async () => {
      const payload = JSON.stringify(audit);
      return { payload, signature:sign(null, Buffer.from(payload), keys.privateKey) };
    },
    readSource: async ref => { reads.push(ref); return bytes[Number(ref.id)]; }
  };
  return { job, config, audit, bytes, reads };
}
test('valid signed fixture rehashes each source and remains a preview',async()=>{
  const {config,job,reads}=setup();
  const result=await createVerifiedPipeReview(config)(job);
  assert.equal(result.finalDelivery,false);
  assert.equal(result.status,'ENGINEER_REVIEW_REQUIRED');
  assert.deepEqual(reads,job.sources.map(({id})=>({id,projectId:config.projectId})));
});
const cases = {
  'wrong public key': x=> x.config.reviewerKey=generateKeyPairSync('ed25519').publicKey,
  'wrong project': x=> x.audit.projectId='other',
  'wrong domain': x=> x.audit.purpose='other',
  'expired review': x=> x.audit.expiresAt=Date.now()-1,
  'future review': x=> x.audit.issuedAt=Date.now()+30000,
  'missing gate evidence': x=> delete x.audit.evidenceHashes[SOURCE_GATES[0]],
  'unverified source gate': x=> x.audit.gates[SOURCE_GATES[1]]='HOLD',
  'changed route': x=> x.job.model.pipes[0].route_m[1][2]=31,
  'missing source': x=> x.job.sources.pop(),
  'changed secondary bytes': x=> x.bytes[1]=Buffer.from('changed'),
  'unattested handle': x=> x.audit.sources[0].handles=['B'],
  'unavailable record': x=> x.config.readAttestation=async()=>null,
  'tampered signature': x=> x.config.readAttestation=async()=>({
    payload:JSON.stringify(x.audit),signature:Buffer.alloc(64)}),
  'production': x=> x.config.channel='production',
  'input hash changed': x=> x.job.inputHash=digest('other')
};
for (const [name,change] of Object.entries(cases)) test(name,async()=>{
  const x=setup();
  x.job.audit=structuredClone(x.audit);
  change(x);
  const result=await createVerifiedPipeReview(x.config)(x.job);
  assert.equal(result.status,'HOLD');
  assert.equal(result.finalDelivery,false);
  assert.ok(!('pipes' in result));
  if(name!=='changed secondary bytes') assert.equal(x.reads.length,0);
});
