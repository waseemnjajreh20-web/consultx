// Run real bundled Three.js math, ObjectLoader and JSON round-trip in Node.
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const context = vm.createContext({console, setTimeout, clearTimeout});
const vendor = path.resolve(__dirname, '../../../assets/vendor/three.bundle.js');
vm.runInContext(fs.readFileSync(vendor, 'utf8'), context);
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
context.input = input;
vm.runInContext(`
const scene = new THREE.ObjectLoader().parse(input);
const copy = new THREE.ObjectLoader().parse(scene.toJSON());
const box = new THREE.Box3().setFromObject(copy);
globalThis.testResult = {revision: THREE.REVISION, children: copy.children.length,
  min: box.min.toArray(), max: box.max.toArray(), units: copy.userData.units};`, context);
const r=context.testResult;
assert.equal(r.children,1);assert.equal(r.units,'m');
assert.deepEqual(Array.from(r.min),[0,0,0]);assert.deepEqual(Array.from(r.max),[20,12,6]);
console.log(JSON.stringify(r));
