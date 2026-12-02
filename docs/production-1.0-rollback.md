# Staging and production rollback procedure

## Before any deployment

1. Use the owner's existing read access to the Cloudflare account containing
   `consultx-engineering-mcp`. Run read commands from `services/cloudflare-mcp`.
   `wrangler deployments status --name consultx-engineering-mcp --env production --json`
   identifies the active deployment. Capture its deployment ID, timestamp and
   **every version ID with its traffic percentage**, including a gradual rollout.
2. In a private backup directory, export the code and configuration for each
   active version by full ID. The Cloudflare API accepts
   `GET /accounts/{account_id}/workers/workers/{worker_name}/versions/{version_id}?include=modules`.
   Match the returned version ID, verify the entry point, decode the module bytes
   and record each module's name, content type and SHA-256. An unpinned export
   of the most recently uploaded script requires independent proof that the
   bytes belong to the serving version.
3. Capture the Worker settings, compatibility dates and flags, bindings,
   workers.dev status, custom domains, zone routes and schedules. Inventory
   secret binding names and confirm recovery access in the owner's secret store.
   For stateful bindings or static assets, verify the relevant resource recovery
   procedure or snapshot with its owner. Keep customer data and private exports
   in approved private storage.
4. Read the active deployment and routing configuration again. If either changed
   during capture, repeat the affected capture. Reopen the archived files,
   verify the checksums and recheck the version and traffic mapping. Record the
   SHA-256 of the verified manifest as the backup identifier. Record the candidate
   Git commit and bundle checksum separately.
5. Present the **verified backup identifier**, active version mapping and
   proposed destination `staging` / `consultx-engineering-mcp-staging` to the
   owner. Obtain explicit staging deployment approval before any upload or
   deployment. After deployment, run protocol, tool, access-control and recovery
   checks on staging. Production promotion has its own approval.

### Capture and reopen the Worker export

With an existing read credential bound to `CLOUDFLARE_API_TOKEN`, run from
`services/cloudflare-mcp`. Set `CLOUDFLARE_ACCOUNT_ID` to the account shown in
the owner's dashboard and `snapshot_path` to a new file in approved private
storage. The collector uses authenticated GET requests against Cloudflare.

```sh
python3 -B tools/worker_snapshot.py capture "$CLOUDFLARE_ACCOUNT_ID" "$snapshot_path"
```

Keep the printed `manifest_sha256` separately in the owner's private change
record. To verify the stored copy later, set `manifest_sha256` from that record
and run the following command on the retrieved file.

```sh
python3 -B tools/worker_snapshot.py verify "$CLOUDFLARE_ACCOUNT_ID" "$snapshot_path" "$manifest_sha256"
```

The file includes the Worker identity, up to ten recent deployments, each
active version's configuration and runtime modules, and two readings of
settings, workers.dev, zone routes, custom domains, cron schedules and secret
names. The manifest includes each module's byte count and SHA-256. The tool
reopens the private file and verifies its contents before returning the digest.
An offline check establishes integrity relative to the digest held by the
owner. Keep the capture's authenticated origin with the change record.

Before accepting the backup for deployment approval, inspect the recorded
bindings, version features and Worker references. For anything the service
uses outside this file, record the applicable backup or recovery evidence,
including secret-store access, data, assets, external triggers or dependent
services. Record the matching Git source revision if independently established.
Direct export by the owner is also supported by the procedure above.

## Rollback trigger

Rollback on any failed health/readiness check, tool regression, authentication
bypass, isolation failure, audit gap, unexpected error rate, or evidence/hash
mismatch. Stop further promotion and preserve logs and deployment identifiers.

## Staging rollback

For an approved staging recovery with a previous single version, target its
recorded **version ID** on the staging Worker. Confirm the resulting active
version and traffic, then check health, expected readiness and access policy.
When staging first launches, a previous staging version may be unavailable.
Agree on a staging-only recovery action for that first deployment.

## Production rollback

Production recovery requires authorization for that action. For a recorded
single-version deployment, Wrangler takes the **Worker version ID** as its
argument. A rollback creates a new deployment that sends 100% of traffic to
that version. For a recorded split, restoring the original state requires a
deployment with the captured version IDs and their original weights.

Confirm the versions still exist and their bindings and schema migrations
remain compatible. Restore separately changed routes, triggers or backing data
through their own approved procedures. Verify the new deployment ID, version
weights, health and three baseline calculations after recovery.
[Cloudflare rollback behavior](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/)

## Evidence to retain

Retain timestamps, old and new deployment IDs, Git SHAs, bundle SHA-256 values,
configuration export hashes, test results, reason for rollback, operator, and
post-rollback verification. Secret values and customer data must not appear in
the evidence bundle.
