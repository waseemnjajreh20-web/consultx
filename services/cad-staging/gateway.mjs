// Private binding only. Never expose this gateway through an internet route.
export default {
  async fetch(request, env) {
    if (env.RELEASE_CHANNEL !== "staging" || !env.BACKEND ||
        !/^[0-9a-f]{64}$/.test(env.GATEWAY_KEY ?? "") ||
        request.method !== "POST" || !["https://cad.internal/jobs","https://cad.internal/viewer"].includes(request.url))
      return new Response(null,{status:403});
    const body=await request.text();
    if (new TextEncoder().encode(body).length>65536) return new Response(null,{status:413});
    return env.BACKEND.fetch(request.url,{
      method:"POST", redirect:"error",body,
      headers:{"authorization":"Bearer "+env.GATEWAY_KEY,"content-type":"application/json"}
    });
  }
};
