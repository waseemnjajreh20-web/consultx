import test from "node:test";
import assert from "node:assert/strict";
import { calculateWaterStorage as water, calculateDensityAreaFlow as density, calculatePipeFriction as pipe } from "../src/calculations.mjs";
const p = {flow_lpm:500,length_m:100,diameter_mm:100,c_factor:120};
const specs = [
 [water,{flow_lpm:100,duration_min:60},{flow_lpm:[.01,1e6],duration_min:[.01,1440]}],
 [density,{density_mm_min:5,area_m2:139},{density_mm_min:[.01,100],area_m2:[.01,100000]}],
 [pipe,p,{flow_lpm:[.01,100000],length_m:[.01,10000],diameter_mm:[10,2000],c_factor:[50,160]}]
];
for (const [fn,base,limits] of specs) {
 for (const [key,[lo,hi]] of Object.entries(limits)) {
  for (const bad of [lo*.99,hi*1.01,0,-1,"1",null,NaN,Infinity,-Infinity,true,[],{}]) {
   test(fn.name+" rejects "+key+" "+String(bad),()=>assert.throws(()=>fn({...base,[key]:bad})));
  }
  test(fn.name+" requires "+key,()=>{const x={...base};delete x[key];assert.throws(()=>fn(x));});
 }
 test(fn.name+" rejects extra fields",()=>assert.throws(()=>fn({...base,approved:true})));
 test(fn.name+" repeatable and unapproved",()=>{const a=fn(base);assert.deepEqual(a,fn(base));assert.equal(a.approval,"NOT_APPROVED");assert.equal(a.status,"ENGINEER_REVIEW_REQUIRED");assert.equal(a.code_verification,"NOT_VERIFIED");assert.deepEqual(a.verified_references,[]);});
}
test("water endpoints and advisory",()=>{assert.ok(Math.abs(water({flow_lpm:.01,duration_min:.01}).usable_volume_m3-1e-7)<1e-20);const r=water({flow_lpm:1e6,duration_min:1440});assert.equal(r.usable_volume_m3,1440000);assert.equal(r.warnings[0].code,"UNUSUAL_STORAGE");assert.equal(water({flow_lpm:100,duration_min:60}).usable_volume_m3,6);});
test("density endpoints and advisory",()=>{assert.equal(density({density_mm_min:.01,area_m2:.01}).theoretical_flow_lpm,.0001);const r=density({density_mm_min:100,area_m2:100000});assert.equal(r.theoretical_flow_lpm,1e7);assert.equal(r.warnings[0].code,"UNUSUAL_FLOW");assert.equal(density({density_mm_min:5,area_m2:139}).theoretical_flow_lpm,695);});
test("pipe baseline and proportionality",()=>{const r=pipe(p);assert.ok(Math.abs(r.head_loss_m-1.5749874011177023)<1e-12);assert.ok(Math.abs(r.pressure_loss_kpa-15.445350197170914)<1e-12);assert.ok(Math.abs(r.velocity_m_s-1.0610329539459689)<1e-12);assert.ok(Math.abs(pipe({...p,length_m:200}).head_loss_m/r.head_loss_m-2)<1e-12);});
test("pilot velocity boundary",()=>{const q=10*(Math.PI*.1**2/4)*60000;assert.ok(pipe({...p,flow_lpm:q*.9999}).velocity_m_s<10);assert.equal(pipe({...p,flow_lpm:q}).velocity_m_s,10);assert.throws(()=>pipe({...p,flow_lpm:q*1.0001}),/Velocity exceeds/);});
test("low Reynolds advisory",()=>{const r=pipe({...p,flow_lpm:.01});assert.ok(r.reynolds_estimate<4000);assert.equal(r.warnings[0].code,"LOW_REYNOLDS");});
test("compatible pipe limits",()=>{assert.ok(Number.isFinite(pipe({flow_lpm:.01,length_m:.01,diameter_mm:10,c_factor:50}).head_loss_m));assert.ok(Number.isFinite(pipe({flow_lpm:100000,length_m:10000,diameter_mm:2000,c_factor:160}).head_loss_m));});
