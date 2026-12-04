import test from "node:test";
import assert from "node:assert/strict";
import {cadAccess} from "../src/cad-access.mjs";
const ctx={props:{email:"fixture@example.invalid"},auth:{scope:["mcp:drawings"]}};
const env={RELEASE_CHANNEL:"staging",CAD_SERVICE:{fetch:async (_,req)=>{
 const {principal,operation,job}=JSON.parse(req.body);
 return Response.json({...job,principal,operation,project_id:"A",artifact_id:"a".repeat(32)});
}}};
test("no drawing access by default or in production",()=>{
 for(const c of [{}, {auth:ctx.auth}, {...ctx,auth:{scope:["mcp:calculations"]}}]) assert.equal(cadAccess(env,c),null);
 assert.equal(cadAccess({...env,RELEASE_CHANNEL:"production"},ctx),null);
 assert.equal(cadAccess({RELEASE_CHANNEL:"staging"},ctx),null);
});
test("bind response to project; return only opaque artifact",async()=>{
 const call=cadAccess(env,ctx), job={project_id:"A",request_id:"r",file_id:"f"};
 assert.deepEqual(await call("pdf_inventory",job),{artifact_id:"a".repeat(32),approval:"NOT_APPROVED"});
 assert.ok((await call("pdf_inventory",{...job,project_id:"B"})).error);
});
