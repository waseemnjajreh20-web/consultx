export function isProductionBlocked(releaseChannel) {
  return releaseChannel === "production";
}

export function productionBlockedResponse() {
  return Response.json({
    error: "PRODUCTION_GATE_BLOCKED",
    required: [
      "oauth_2_1_login_and_consent",
      "tenant_and_project_isolation",
      "rate_limiting_and_durable_audit",
      "negative_authorization_tests",
      "rollback_evidence",
      "three_independent_engineering_cases",
      "owner_approval"
    ]
  }, {
    status: 503,
    headers: { "cache-control": "no-store", "x-content-type-options": "nosniff" }
  });
}
