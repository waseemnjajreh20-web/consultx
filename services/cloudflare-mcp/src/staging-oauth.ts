import OAuthProvider, {
  AuthorizationError,
  authorizationErrorRedirect,
  insufficientScope,
  type OAuthHelpers,
  type OAuthResourceContext
} from "@cloudflare/workers-oauth-provider";
import { createRemoteJWKSet, jwtVerify } from "jose";

export type OAuthBindings = {
  CAD_SERVICE?: Fetcher;
  OAUTH_KV?: KVNamespace;
  OAUTH_ORIGIN?: string;
  GOOGLE_CLIENT_ID?: string;
  GOOGLE_CLIENT_SECRET?: string;
  GOOGLE_TEST_EMAIL?: string;
};

type OAuthEnv = OAuthBindings & { OAUTH_PROVIDER: OAuthHelpers };
type Identity = { email?: string };
const drawings = "mcp:drawings";
const scope = "mcp:calculations";
const googleKeys = createRemoteJWKSet(new URL("https://www.googleapis.com/oauth2/v3/certs"));

export function stagingOAuthReady(env: OAuthBindings & { RELEASE_CHANNEL: string }, origin: string) {
  return env.RELEASE_CHANNEL === "staging" && origin === env.OAUTH_ORIGIN &&
    Boolean(env.OAUTH_KV && env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET && env.GOOGLE_TEST_EMAIL);
}

function allowedEmail(email: unknown, env: OAuthBindings) {
  return typeof email === "string" && email.toLowerCase() === env.GOOGLE_TEST_EMAIL?.trim().toLowerCase();
}

function chatgptRedirect(value: unknown) {
  return typeof value === "string" &&
    /^https:\/\/chatgpt\.com\/(?:connector_platform_oauth_redirect|connector\/oauth\/[\w-]+)$/.test(value);
}

function redirect(location: string, headers: Headers) {
  headers.set("location", location);
  return new Response(null, { status: 302, headers });
}

function authorizationFailed(message = "ConsultX Staging could not authorize this request. Start a new connection in ChatGPT.") {
  return new Response(message, {
    status: 400,
    headers: { "cache-control": "no-store", "content-type": "text/plain; charset=utf-8" }
  });
}

async function authorize(request: Request, env: OAuthEnv) {
  const url = new URL(request.url);
  const oauth = env.OAUTH_PROVIDER;
  const callback = new URL("/oauth/google/callback", env.OAUTH_ORIGIN).href;

  try {
    if (url.pathname === "/authorize" && request.method === "GET") {
      const clientId = url.searchParams.get("client_id") ?? "";
      if (!/^[\w-]+$|^https:\/\/chatgpt\.com\/oauth\/(?:[\w-]+\/)?client\.json$/.test(clientId)) {
        return authorizationFailed();
      }
      const auth = await oauth.parseAuthRequest(request);
      if (!chatgptRedirect(auth.redirectUri) || auth.codeChallengeMethod !== "S256" || !auth.codeChallenge ||
          auth.scope.some((requested) => requested !== scope && !(requested === drawings && env.CAD_SERVICE && auth.scope.includes(scope)))) return authorizationFailed();

      const consent = await oauth.beginConsent(auth);
      consent.headers.set("content-type", "text/html; charset=utf-8");
      // Chromium checks form-action on redirect destinations as well as the POST target.
      consent.headers.set("content-security-policy",
        "default-src 'none'; frame-ancestors 'none'; form-action 'self' https://accounts.google.com https://chatgpt.com; base-uri 'none'");
      const handle = consent.handle.replace(/[^\w-]/g, (character) => "&#" + character.charCodeAt(0) + ";");
      return new Response(`<!doctype html><html lang="en"><meta charset="utf-8"><title>ConsultX Staging</title>
        <h1>Connect ChatGPT to ConsultX Staging</h1>
        <p>Allow ChatGPT to run the three preliminary water and pipe calculations using your authorized Google test account?</p>
        <form action="/authorize" method="post">
        ${auth.scope.includes(drawings) ? '<label><input type="checkbox" name="drawings" value="yes">Also allow reading registered drawings and creating edited copies in your authorized projects.</label>' : ""}
          <input type="hidden" name="handle" value="${handle}">
          <button type="submit" name="decision" value="allow">Allow and sign in with Google</button>
          <button type="submit" name="decision" value="deny">Deny</button>
        </form></html>`, { headers: consent.headers });
    }

    if (url.pathname === "/authorize" && request.method === "POST") {
      const form = await request.formData();
      const handle = form.get("handle");
      if (typeof handle !== "string" || !handle) {
        return authorizationFailed("ConsultX Staging approval was incomplete. Start a new connection in ChatGPT.");
      }
      if (form.get("decision") === "deny") {
        const denied = await oauth.denyConsent(request, handle);
        return new Response(null, { status: 302, headers: denied.headers });
      }
      if (form.get("decision") !== "allow") return authorizationFailed();

      const allowDrawings = Boolean(env.CAD_SERVICE && form.get("drawings") === "yes");
      const approved = await oauth.approveConsent(request, handle, { scope: allowDrawings ? [scope, drawings] : [scope] });
      if (allowDrawings && !approved.request.scope.includes(drawings)) return authorizationFailed();
      const verifier = crypto.randomUUID() + crypto.randomUUID();
      const nonce = crypto.randomUUID();
      const upstream = await oauth.beginUpstream(approved.request, {
        data: { verifier, nonce, allowDrawings },
        headers: approved.headers
      });
      const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
      const challenge = btoa(String.fromCharCode(...new Uint8Array(hash))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
      const google = new URL("https://accounts.google.com/o/oauth2/v2/auth");
      google.search = new URLSearchParams({
        client_id: env.GOOGLE_CLIENT_ID!, redirect_uri: callback, response_type: "code",
        scope: "openid email", state: upstream.state, nonce,
        code_challenge: challenge, code_challenge_method: "S256", prompt: "select_account"
      }).toString();
      return redirect(google.href, upstream.headers);
    }

    if (url.pathname === "/oauth/google/callback" && request.method === "GET") {
      const upstream = await oauth.finishUpstream<{ verifier: string; nonce: string; allowDrawings?: boolean }>(request);
      const deny = () => redirect(authorizationErrorRedirect(upstream.request, "access_denied"), upstream.headers);
      const code = url.searchParams.get("code");
      if (!code || url.searchParams.has("error")) return deny();

      const token = await fetch("https://oauth2.googleapis.com/token", {
        method: "POST",
        body: new URLSearchParams({
          code, client_id: env.GOOGLE_CLIENT_ID!, client_secret: env.GOOGLE_CLIENT_SECRET!,
          code_verifier: upstream.data.verifier, redirect_uri: callback, grant_type: "authorization_code"
        })
      });
      if (!token.ok) return deny();
      const body = await token.json<{ id_token?: string }>();
      if (!body.id_token) return deny();
      const { payload } = await jwtVerify(body.id_token, googleKeys, {
        issuer: ["https://accounts.google.com", "accounts.google.com"],
        audience: env.GOOGLE_CLIENT_ID,
        algorithms: ["RS256"],
        requiredClaims: ["exp", "iat", "sub", "nonce"]
      });
      if (payload.nonce !== upstream.data.nonce || payload.email_verified !== true ||
          !allowedEmail(payload.email, env) || !payload.sub) return deny();

      const completed = await oauth.completeAuthorization({
        request: upstream.request, userId: payload.sub, metadata: {},
        scope: env.CAD_SERVICE && upstream.data.allowDrawings === true && upstream.request.scope.includes(drawings) ? [scope, drawings] : [scope], props: { email: payload.email }
      });
      return redirect(completed.redirectTo, upstream.headers);
    }
    return new Response(null, { status: 404 });
  } catch (error) {
    const callback = url.pathname === "/oauth/google/callback";
    if (error instanceof AuthorizationError) {
      if (error.description.startsWith("This authorization was not started in this browser") ||
          error.description.startsWith("This authorization belongs to a different browser session")) {
        const step = callback ? "Google callback" : "ConsultX Staging approval";
        return authorizationFailed(`${step} lost its browser session. Restart Connect from ChatGPT in one browser tab with cookies enabled.`);
      }
      if (error.description.startsWith("This authorization expired or was already used")) {
        return authorizationFailed("This connection attempt expired or was already used. Start a new connection in ChatGPT.");
      }
    }
    if (callback) {
      return authorizationFailed("ConsultX Staging could not finish verifying the Google sign-in. Reconnect from ChatGPT using your approved Google test account.");
    }
    return authorizationFailed();
  }
}

export function createStagingOAuth<Env extends OAuthBindings>(
  origin: string,
  mcp: (request: Request, env: Env, ctx: ExecutionContext) => Promise<Response>,
  enableDrawings = false
) {
  return new OAuthProvider<Env & OAuthEnv>({
    apiRoute: "/mcp",
    apiHandler: {
      fetch(request, env, ctx) {
        if (new URL(request.url).pathname !== "/mcp") return new Response(null, { status: 404 });
        const { auth, props } = ctx as OAuthResourceContext<Identity>;
        if (!auth.scope.includes(scope) || !allowedEmail(props.email, env)) return insufficientScope(auth, [scope]);
        return mcp(request, env, ctx);
      }
    },
    defaultHandler: { fetch: authorize },
    authorizeEndpoint: "/authorize",
    tokenEndpoint: "/oauth/token",
    clientRegistrationEndpoint: "/oauth/register",
    clientIdMetadataDocumentEnabled: true,
    clientRegistrationCallback({ clientMetadata }) {
      const redirects = clientMetadata.redirect_uris;
      if (!Array.isArray(redirects) || !redirects.length || !redirects.every(chatgptRedirect)) {
        return { description: "Only ChatGPT redirects are supported." };
      }
    },
    resourceMetadata: { resource: origin + "/mcp", authorization_servers: [origin] },
    requiredScopes: [scope],
    scopesSupported: enableDrawings ? [scope, drawings] : [scope],
    accessTokenTTL: 900,
    refreshTokenTTL: 86400
  });
}
