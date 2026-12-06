import test from "node:test";
import assert from "node:assert/strict";
import {cadAccess} from "../src/cad-access.mjs";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const project_id="a".repeat(32),artifact_id="b".repeat(32);
const ctx={auth:{scope:["mcp:drawings"]},props:{email:"fixture@example.invalid"}};
const job={project_id,artifact_id};
const model={unit:"m",source:"fixture",segments:[{kind:"cad",from:[0,0,0],to:[1,0,0]}],pumps:[],
 provenance:{approval:"NOT_APPROVED",systems_design_allowed:false,scale_status:"CALIBRATED_CANDIDATE"}};
const envelope={principal:ctx.props.email,project_id,artifact_id,model};
function env(payload=envelope){return {RELEASE_CHANNEL:"staging",CAD_SERVICE:{fetch:async(url,req)=>{
 assert.equal(url,"https://cad.internal/viewer");
 assert.deepEqual(JSON.parse(req.body),{principal:ctx.props.email,...job});
 return Response.json(payload);
}}};}
test("viewer readback is bound to authorized artifact, principal, and project",async()=>{
 const r=await cadAccess(env(),ctx)("viewer_model",job);
 assert.equal(r.approval,"NOT_APPROVED");
 assert.deepEqual(r.viewer_model.segments,model.segments);
 for(const payload of [{...envelope,principal:"other"}, {...envelope,project_id:"c".repeat(32)}, {...envelope,artifact_id:"d".repeat(32)}, {...envelope,model:{...model,pumps:[{}]}}, {...envelope,model:{...model,segments:[{kind:"pipe",from:[0,0,0],to:[1,0,0]}]}}]){
  assert.equal((await cadAccess(env(payload),ctx)("viewer_model",job)).error,"DRAWING_JOB_UNAVAILABLE");
 }
 assert.equal(cadAccess(env(),{...ctx,auth:{scope:["mcp:calculations"]}}),null);
 assert.equal(cadAccess({...env(),RELEASE_CHANNEL:"production"},ctx),null);
});
test("viewer schema accepts candidate line and calculated diameter/flow but rejects bad fields",()=>{
 const html=readFileSync(new URL("../src/simulation.html",import.meta.url),"utf8");
 const start=html.indexOf("function validate(model)"),end=html.indexOf("let view, viewPromise",start);
 assert.ok(start>=0&&end>start);
 const validate=vm.runInNewContext("const number=v=>Number.isFinite(v)&&Math.abs(v)<=1e7;const point=v=>Array.isArray(v)&&v.length===3&&v.every(number);"+html.slice(start,end)+";validate");
 assert.doesNotThrow(()=>validate(model));
 const p={kind:"pipe",from:[0,1,0],to:[1,1,0],outer_diameter_m:.05,flow_lpm:10};
 assert.doesNotThrow(()=>validate({...model,segments:[p]}));
 for(const bad of [{...p,outer_diameter_m:0},{...p,flow_lpm:-1},{...p,outer_diameter_m:3},{...p,kind:"cad"}]){
  assert.throws(()=>validate({...model,segments:[bad]}));
 }
 assert.match(html,/if \(segment\.flow_lpm > 0\)/);
 assert.match(html,/if\(result\?\.viewer_model\) displayModel\(result\.viewer_model\)/);
});
