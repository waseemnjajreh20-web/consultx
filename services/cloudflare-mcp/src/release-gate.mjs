const productionRequirements = [
  "oauth_2_1_login_and_consent",
  "tenant_and_project_isolation",
  "rate_limiting_and_durable_audit",
  "negative_authorization_tests",
  "rollback_evidence",
  "three_independent_engineering_cases",
  "owner_approval"
];

const loopbackHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);

export function releaseBlock(channel, hostname) {
  if (channel === "local" && loopbackHosts.has(hostname)) return null;
  if (channel === "production") {
    return { error: "PRODUCTION_GATE_BLOCKED", required: productionRequirements };
  }
  if (channel === "staging") return { error: "STAGING_OAUTH_NOT_CONFIGURED" };
  return { error: "RELEASE_CHANNEL_BLOCKED" };
}
