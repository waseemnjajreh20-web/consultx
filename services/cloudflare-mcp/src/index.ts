import simulationHtml from "./simulation.html";
import { cadAccess } from "./cad-access.mjs";
import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import { z } from "zod";
import {
  calculateDensityAreaFlow,
  calculatePipeFriction,
  calculateWaterStorage,
  MAX_PIPE_VELOCITY_M_S
} from "./calculations.mjs";
import { codeReferenceSchema, getCodeReference } from "./code-reference.mjs";
import { releaseBlock } from "./release-gate.mjs";

import { createStagingOAuth, stagingOAuthReady, type OAuthBindings } from "./staging-oauth";

type Env = OAuthBindings & { RELEASE_CHANNEL: string; VERIFIED_CODE_REFERENCES?: KVNamespace; CAD_VIEWER_EXPORT_ENABLED?: string };

const VERSION = "1.0.0-staging.1";
const VIEWER_URI = "ui://consultx/simulation-v1.html";
const VIEWER_MIME = "text/html;profile=mcp-app";
const THREE_ORIGIN = "https://cdn.jsdelivr.net";
const viewerToolMetadata = { ui: { resourceUri: VIEWER_URI } };
const responseHeaders = { "cache-control": "no-store", "x-content-type-options": "nosniff" };

function result(value: Record<string, unknown>) {
  return {
    content: [{ type: "text" as const, text: JSON.stringify(value) }],
    structuredContent: value,
    ...(value.error ? { isError: true } : {})
  };
}

function createServer(referenceStore: KVNamespace | undefined, origin: string, cad: ReturnType<typeof cadAccess> = null, viewerExport = false) {
  async function withReference(
    calculated: Record<string, unknown>,
    reference: z.output<typeof codeReferenceSchema> | undefined
  ) {
    const evidence = await getCodeReference(referenceStore, reference);
    return result({
      ...calculated,
      visualization_url: new URL("/simulation", origin).href,
      code_reference: evidence,
      ...(evidence.status === "VERIFIED_REFERENCE_LOCATED" ? {
        reference_status: "Verified source locator found. Project applicability and compliance require engineering review."
      } : {})
    });
  }

  const server = new McpServer({ name: "consultx-engineering", version: VERSION });

  server.registerResource("consultx-simulation", VIEWER_URI, { mimeType: VIEWER_MIME }, async () => ({
    contents: [{
      uri: VIEWER_URI,
      mimeType: VIEWER_MIME,
      text: simulationHtml,
      _meta: { ui: { prefersBorder: true, csp: { resourceDomains: [THREE_ORIGIN] } } }
    }]
  }));

  if (cad) {
    const id = z.string().regex(/^[a-f0-9]{32}$/);
    const page = z.number().int().min(1).max(500);
    const coord = z.number().min(-10000000).max(10000000);
    const point = z.tuple([coord,coord]);
    const anchor = z.strictObject({ start:point,end:point,known_mm:z.number().min(0.01).max(10000000),
      role:z.enum(["fit","check"]), evidence:z.string().min(1).max(160) });
    const ops: Record<string, Record<string, z.ZodType>> = {
      pdf_inventory:{page}, pdf_note:{page,note:z.string().min(1).max(500)},
      pdf_to_dxf:{page,anchors:z.array(anchor).max(12).optional()},
      ...(viewerExport ? {pdf_to_viewer:{page,anchors:z.array(anchor).min(3).max(12)}} : {}),
      dxf_inspect:{}, dxf_edit_line:{handle:z.string().regex(/^[a-fA-F0-9]{1,16}$/), endpoint:z.tuple([coord,coord,coord])}
    };
    if (viewerExport) {
      server.registerTool("consultx_get_viewer_model", {
        _meta: viewerToolMetadata,
        description:"Retrieve an existing authorized candidate CAD viewer artifact. No design approval or classification.",
        inputSchema:z.strictObject({project_id:id,artifact_id:id}),
        annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false}
      }, async (job) => {
        const value=await cad("viewer_model",job);
        if(value.error) return result(value);
        return {content:[{type:"text",text:"Authorized candidate CAD geometry; engineering review required."}],structuredContent:value};
      });
    }
    for (const [op, fields] of Object.entries(ops)) {
      server.registerTool("consultx_"+op, {
        description: op === "pdf_to_viewer" ? "Export unclassified CAD LINE geometry from a registered vector PDF to metric viewer JSON. Requires at least two fit anchors and an independent check. Calibration remains a candidate; no design approval." : op+" on a registered project file. Creates a review artifact. Use confirmed coordinates only. Scale requires independent verification.",
        inputSchema:z.strictObject({project_id:id,file_id:id,request_id:id,options:z.strictObject(fields)}),
        annotations:{readOnlyHint:false,destructiveHint:false,openWorldHint:false}
      }, async (job) => result(await cad(op,job)));
    }
  }
  server.registerTool("calculate_water_storage", {
    _meta: viewerToolMetadata,
    description: "Calculate theoretical usable water volume from a supplied constant total flow and duration. Does not determine code-required flow, duration, or gross tank size.",
    inputSchema: z.strictObject({
      flow_lpm: z.number().min(0.01).max(1_000_000),
      duration_min: z.number().min(0.01).max(1440),
      code_reference: codeReferenceSchema.optional()
    })
  }, ({ code_reference, ...args }) => withReference(calculateWaterStorage(args), code_reference));

  server.registerTool("calculate_density_area_flow", {
    _meta: viewerToolMetadata,
    description: "Calculate density times area as a preliminary theoretical flow. Does not determine code density, remote area, sprinkler demand, or hose allowance.",
    inputSchema: z.strictObject({
      density_mm_min: z.number().min(0.01).max(100),
      area_m2: z.number().min(0.01).max(100_000),
      code_reference: codeReferenceSchema.optional()
    })
  }, ({ code_reference, ...args }) => withReference(calculateDensityAreaFlow(args), code_reference));

  server.registerTool("calculate_pipe_friction", {
    _meta: viewerToolMetadata,
    description: `Estimate steady water friction loss in a straight full pipe using SI Hazen-Williams. The tool rejects velocities above ${MAX_PIPE_VELOCITY_M_S} m/s as an operating limit. Low Reynolds numbers trigger a model applicability warning. Excludes fittings, elevation, valves, pump selection and network calculations.`,
    inputSchema: z.strictObject({
      flow_lpm: z.number().min(0.01).max(100_000),
      length_m: z.number().min(0.01).max(10_000),
      diameter_mm: z.number().min(10).max(2000),
      c_factor: z.number().min(50).max(160),
      code_reference: codeReferenceSchema.optional()
    })
  }, ({ code_reference, ...args }) => withReference(calculatePipeFriction(args), code_reference));

  return server;
}

function mcpHandler(request: Request, env: Env, ctx: ExecutionContext) {
  const handler = createMcpHandler(() => createServer(env.VERIFIED_CODE_REFERENCES, new URL(request.url).origin, stagingOAuthReady(env, new URL(request.url).origin) ? cadAccess(env, ctx) : null, env.CAD_VIEWER_EXPORT_ENABLED === "true"), {
    route: "/mcp",
    legacy: "stateless",
    responseMode: "auto"
  });
  return handler(request, env, ctx);
}

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    const oauthReady = stagingOAuthReady(env, url.origin);
    const block = oauthReady ? null : releaseBlock(env.RELEASE_CHANNEL, url.hostname);
    if (request.method === "GET" && url.pathname === "/simulation" &&
        (oauthReady || (env.RELEASE_CHANNEL === "local" && block === null))) {
      return new Response(simulationHtml, { headers: {
        ...responseHeaders,
        "content-type": "text/html; charset=utf-8",
        "content-security-policy": "default-src 'none'; script-src 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"
      } });
    }
    if (request.method === "GET" && url.pathname === "/health") {
      return Response.json({
        service: "ConsultX Engineering",
        version: VERSION,
        status: "ok",
        release_channel: env.RELEASE_CHANNEL,
        tools: block || oauthReady ? [] : ["calculate_water_storage", "calculate_density_area_flow", "calculate_pipe_friction"],
        approval: "NOT_APPROVED"
      }, { headers: responseHeaders });
    }
    if (request.method === "GET" && url.pathname === "/ready") {
      return Response.json({
        ready: block === null,
        ...block,
        production_gate: "BLOCKED_PENDING_OAUTH_TENANT_ISOLATION_AND_OWNER_APPROVAL"
      }, { status: block ? 503 : 200, headers: responseHeaders });
    }
    if (oauthReady) {
      const provider = createStagingOAuth<Env>(url.origin, mcpHandler, Boolean(env.CAD_SERVICE));
      return provider.fetch(request, env as Parameters<typeof provider.fetch>[1], ctx);
    }
    if (url.pathname !== "/mcp") return new Response(null, { status: 404, headers: responseHeaders });
    if (block) return Response.json(block, { status: 503, headers: responseHeaders });
    return mcpHandler(request, env, ctx);
  }
} satisfies ExportedHandler<Env>;
