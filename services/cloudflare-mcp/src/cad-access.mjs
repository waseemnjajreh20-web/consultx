// Private service must authorize every project and file, recheck on download,
// audit and deduplicate writes by principal + project + request_id.
export function cadAccess(env, ctx) {
  if (env.RELEASE_CHANNEL !== "staging" || !env.CAD_SERVICE ||
      !Array.isArray(ctx.auth?.scope) || !ctx.auth.scope.includes("mcp:drawings") ||
      typeof ctx.props?.email !== "string" || !ctx.props.email.trim()) return null;
  const principal = ctx.props.email;
  return async (operation, job) => {
    try {
      if (operation === "viewer_model") {
        const {project_id,artifact_id} = job;
        if (!/^[a-f0-9]{32}$/.test(project_id) || !/^[a-f0-9]{32}$/.test(artifact_id)) throw Error();
        const res = await env.CAD_SERVICE.fetch("https://cad.internal/viewer", {
          method:"POST", redirect:"error", headers:{"content-type":"application/json"},
          body:JSON.stringify({principal,project_id,artifact_id})
        });
        if (!res.ok) throw Error();
        const raw=await res.arrayBuffer();
        if(raw.byteLength>1024*1024) throw Error();
        const v=JSON.parse(new TextDecoder().decode(raw)), m=v.model;
        const point=p=>Array.isArray(p)&&p.length===3&&p.every(n=>Number.isFinite(n)&&Math.abs(n)<=1e7);
        if(v.principal!==principal||v.project_id!==project_id||v.artifact_id!==artifact_id||
          m?.unit!=="m"||m.provenance?.approval!=="NOT_APPROVED"||
          m.provenance?.systems_design_allowed!==false||m.provenance?.scale_status!=="CALIBRATED_CANDIDATE"||
          !Array.isArray(m.segments)||m.segments.length<1||m.segments.length>3000||
          !Array.isArray(m.pumps)||m.pumps.length!==0||
          !m.segments.every(s=>s?.kind==="cad"&&point(s.from)&&point(s.to)&&s.from.some((x,i)=>x!==s.to[i]))) throw Error();
        return {approval:"NOT_APPROVED",viewer_model:{unit:"m",source:"Authorized CAD extraction; calibration candidate, unclassified geometry",
          segments:m.segments.map(s=>({kind:"cad",from:s.from,to:s.to})),pumps:[]}};
      }
      const res = await env.CAD_SERVICE.fetch("https://cad.internal/jobs", {
        method: "POST", redirect: "error", headers: {"content-type":"application/json"},
        body: JSON.stringify({principal, operation, job})
      });
      if (!res.ok) throw Error();
      const v = await res.json();
      if (v.principal !== principal || v.operation !== operation ||
          v.project_id !== job.project_id || v.request_id !== job.request_id ||
          v.file_id !== job.file_id || typeof v.artifact_id !== "string" ||
          !/^[a-f0-9]{32}$/.test(v.artifact_id)) throw Error();
      return {artifact_id:v.artifact_id, approval:"NOT_APPROVED"};
    } catch { return {error:"DRAWING_JOB_UNAVAILABLE"}; }
  };
}
