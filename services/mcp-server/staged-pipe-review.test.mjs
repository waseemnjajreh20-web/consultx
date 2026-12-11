import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { SOURCE_GATES } from './cad-release-gate.mjs';
import { createStagedPipeReview } from './staged-pipe-review.mjs';

// Synthetic unit tests only. A test double must never authorize an engineering job.
const request = () => ({
  inputHash: 'a'.repeat(64), sources: [{ id: 'test' }],
  model: { unit: 'm', pipes: [{ id: 'p', sourceId: 'test', handles: ['A1'],
    material: 'fixture', internal_diameter_mm: 100, flow_lpm: 1000, c_factor: 120,
    route_m: [[0,0,0], [0,0,6], [24,0,6]] }] }
});
const fixture = ({ inputHash, model }) => ({
  status: 'VERIFIED', sourceHash: inputHash, checkedSourceIds: ['test'],
  modelHash: createHash('sha256').update(JSON.stringify(model)).digest('hex'),
  gates: Object.fromEntries(SOURCE_GATES.map(k => [k, 'PASS']))
});
const review = (verifySourceAudit = fixture, channel = 'staging') =>
  createStagedPipeReview({ channel, verifySourceAudit });
function hold(r) {
  assert.equal(r.finalDelivery, false);
  assert.equal(r.status, 'HOLD');
  assert.ok(!('pipes' in r));
}
test('computes water friction using 3D length and internal diameter', async () => {
  const r = await review()(request());
  assert.equal(r.finalDelivery, false);
  assert.equal(r.pipes[0].length_m, 30);
  assert.equal(r.pipes[0].elevation_change_m, 6);
  assert.ok(Math.abs(r.pipes[0].friction_m - 1.7057127303) < 1e-8);
  assert.ok(Math.abs(r.pipes[0].velocity_m_s - 2.1220659079) < 1e-8);
});
test('production, absent adapter, exceptions and embedded audit stay blocked', async () => {
  const job = request();
  job.audit = fixture(job);
  hold(await review(fixture, 'production')(job));
  hold(await review(null)(job));
  hold(await review(() => { throw Error(); })(job));
});
test('requires source set, model digest and all source gates', async () => {
  for (const patch of [{ sourceHash: 'b'.repeat(64) }, { modelHash: '' },
      { checkedSourceIds: [] }, ...SOURCE_GATES.map(k => ({ gates: { ...fixture(request()).gates, [k]: 'HOLD' } }))]) {
    hold(await review(j => ({ ...fixture(j), ...patch }))(request()));
  }
});
test('invalid unit, empty sources, missing Z, duplicates and invalid dimensions', async () => {
  for (const mutate of [j => j.model.unit='mm', j => j.sources=[],
    j => j.model.pipes.push(j.model.pipes[0]), j => j.model.pipes=[]]) {
    const j = request(); mutate(j); hold(await review()(j));
  }
  for (const patch of [{ route_m:[[0,0,0],[1,2,null]] },{ route_m:[[0,0,0],[0,0,0]] },
    { flow_lpm:NaN }, { internal_diameter_mm:0 }, { c_factor:null }, { sourceId:'other' },
    { handles:[] }, { material:'' }]) {
    const j=request(); Object.assign(j.model.pipes[0],patch); hold(await review()(j));
  }
});
test('caller mutations during verification do not change the reviewed model', async () => {
  const job = request();
  const pending = review()(job);
  job.model.pipes[0].route_m[2][0] = 100;
  assert.equal((await pending).pipes[0].length_m, 30);
});
