import { McpServer } from "@modelcontextprotocol/server";
import { createMcpHandler } from "agents/mcp/server";
import { z } from "zod";
import {
  calculateDensityAreaFlow,
  calculatePipeFriction,
  calculateWaterStorage
} from "./calculations.mjs";
import { releaseBlock } from "./release-gate.mjs";

import { createStagingOAuth, stagingOAuthReady, type OAuthBindings } from "./staging-oauth";

type Env = OAuthBindings & { RELEASE_CHANNEL: string };

const VERSION = "1.0.0-staging.1";
const responseHeaders = { "cache-control": "no-store", "x-content-type-options": "nosniff" };

function result(value: Record<string, unknown>) {
  return {
    content: [{ type: "text" as const, text: JSON.stringify(value) }],
    structuredContent: value
  };
}

function safeCalculation(run: () => Record<string, unknown>) {
  try { return result(run()); }
  catch (error) {
    if (!(error instanceof RangeError || error instanceof TypeError)) throw error;
    return { ...result({ error: error.message, status: "INVALID_INPUT", approval: "NOT_APPROVED" }), isError: true as const };
  }
}

function createServer() {
  const server = new McpServer({ name: "consultx-engineering", version: VERSION });

  server.registerTool("calculate_water_storage", {
    description: "Calculate theoretical usable water volume from a supplied constant total flow and duration. Does not determine code-required flow, duration, or gross tank size.",
    inputSchema: {
      flow_lpm: z.number().min(0.01).max(1_000_000),
      duration_min: z.number().min(0.01).max(1440)
    }
  }, (args) => safeCalculation(() => calculateWaterStorage(args)));

  server.registerTool("calculate_density_area_flow", {
    description: "Calculate density times area as a preliminary theoretical flow. Does not determine code density, remote area, sprinkler demand, or hose allowance.",
    inputSchema: {
      density_mm_min: z.number().min(0.01).max(100),
      area_m2: z.number().min(0.01).max(100_000)
    }
  }, (args) => safeCalculation(() => calculateDensityAreaFlow(args)));

  server.registerTool("calculate_pipe_friction", {
    description: "Estimate steady water friction loss in one straight full pipe using the SI Hazen-Williams equation. Excludes fittings, elevation, valves, pump selection and network calculations. Pilot velocity must not exceed 10 m/s (not a code limit); low estimated Reynolds number is flagged.",
    inputSchema: {
      flow_lpm: z.number().min(0.01).max(100_000),
      length_m: z.number().min(0.01).max(10_000),
      diameter_mm: z.number().min(10).max(2000),
      c_factor: z.number().min(50).max(160)
    }
  }, (args) => safeCalculation(() => calculatePipeFriction(args)));

  return server;
}

const mcpHandler = createMcpHandler(createServer, {
  route: "/mcp",
  legacy: "stateless",
  responseMode: "auto"
});

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(request.url);
    const oauthReady = stagingOAuthReady(env, url.origin);
    const block = oauthReady ? null : releaseBlock(env.RELEASE_CHANNEL, url.hostname);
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
      const provider = createStagingOAuth<Env>(url.origin, mcpHandler);
      return provider.fetch(request, env as Parameters<typeof provider.fetch>[1], ctx);
    }
    if (url.pathname !== "/mcp") return new Response(null, { status: 404, headers: responseHeaders });
    if (block) return Response.json(block, { status: 503, headers: responseHeaders });
    return mcpHandler(request, env, ctx);
  }
} satisfies ExportedHandler<Env>;
