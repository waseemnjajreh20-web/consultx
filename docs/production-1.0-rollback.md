# Staging and production rollback procedure

## Before any deployment

1. Authenticate Wrangler through an owner-controlled account; never paste the
   token into chat, command arguments, repository files, or CI logs.
2. Export the current Worker configuration, bindings, routes, secrets names
   (not secret values), compatibility date, and the active deployment ID.
3. Record the Git commit and SHA-256 of the exact bundle to be deployed.
4. Deploy only `consultx-engineering-mcp-staging`; do not reuse the production
   Worker name or route.
5. Run initialize, protocol negotiation, tools/list, all three regression calls,
   invalid-input rejection, OAuth, unauthorized, cross-tenant, load, and
   recovery checks against staging.

## Rollback trigger

Rollback on any failed health/readiness check, tool regression, authentication
bypass, isolation failure, audit gap, unexpected error rate, or evidence/hash
mismatch. Stop further promotion and preserve logs and deployment identifiers.

## Staging rollback

Use Cloudflare deployment history to roll the staging Worker back to the
recorded preceding deployment. Re-run health, readiness, initialize, tools/list,
and the three calculation calls. If rollback itself fails, disable only the
staging route; do not alter production.

## Production rollback

Production promotion requires explicit owner approval after every gate passes.
If a promoted release fails, restore the recorded v1.4.0-pilot deployment by
deployment ID using Cloudflare's rollback mechanism, then verify the live
health response reports the expected version and the three baseline tools.
Do not recreate the old Worker from memory or overwrite secrets during rollback.

## Evidence to retain

Retain timestamps, old and new deployment IDs, Git SHAs, bundle SHA-256 values,
configuration export hashes, test results, reason for rollback, operator, and
post-rollback verification. Secret values and customer data must not appear in
the evidence bundle.
