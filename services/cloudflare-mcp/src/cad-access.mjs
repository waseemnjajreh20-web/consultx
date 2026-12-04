// Private service must authorize every project and file, recheck on download,
// audit and deduplicate writes by principal + project + request_id.
export function cadAccess(env, ctx) {
  if (env.RELEASE_CHANNEL !== "staging" || !env.CAD_SERVICE ||
      !Array.isArray(ctx.auth?.scope) || !ctx.auth.scope.includes("mcp:drawings") ||
      typeof ctx.props?.email !== "string" || !ctx.props.email.trim()) return null;
  const principal = ctx.props.email;
  return async (operation, job) => {
    try {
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
