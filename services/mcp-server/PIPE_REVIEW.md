# Staging pipe review

Use `createVerifiedPipeReview` from `verified-pipe-review.mjs` inside the private
service after project authorization. This change registers no route or MCP tool.
The lower-level calculation module accepts dependency injection for testing.
Never expose its adapter argument through a request.

The host supplies the staging channel, the authorized projectId, an installed
Ed25519 public KeyObject, and two asynchronous readers scoped to that project.
Do not load these dependencies from the drawing, tool arguments or model.

* readSource receives projectId and id. Resolve an opaque file ID through
  authorized immutable storage and return its raw Buffer.
* readAttestation receives projectId, inputHash and modelHash. Return the
  currently valid reviewer record from controlled storage, or null if revoked.
  Its payload is a UTF-8 JSON string. Its signature is a 64-byte Buffer over
  the exact UTF-8 payload. The signing key belongs to the independent reviewer.

The payload binds purpose `consultx/staging/pipe-review/v1`, projectId,
issuedAt and expiresAt in Unix milliseconds, status VERIFIED, sourceHash
(the reviewed job inputHash), modelHash (SHA-256 of the exact JSON.stringify
model), and sources (id, sha256, handles). Source order is immaterial. Each
source gate G01 through G07 needs a PASS entry in gates and a SHA-256 digest
in evidenceHashes under the full key from cad-release-gate.mjs. All hashes
use lowercase hex. The reviewer must inspect the supporting records before
signing. The adapter checks the signed claims and rehashes the drawings.
It cannot independently establish that the reviewer's engineering conclusions
or the referenced supporting records are correct.

The service must supply the authorized source list and job inputHash.
Each pipe needs a unique id, sourceId, source handles, material, internal
diameter in mm, positive flow in L/min, Hazen-Williams C and a route of XYZ
vertices in metres. No default elevation or nominal-to-internal diameter
conversion is applied. See the synthetic test for field names.

The calculated head loss uses 10.67 L (Q/C)^1.852 / d^4.8704 in SI.
Only distributed water friction is included. Elevation change is reported
separately. Fittings, pressure-dependent demand, network balancing and pump
selection are outside this preview. Every return path keeps finalDelivery false.
Separate trusted export, CAD reopening and professional approval remain required.

Run `node --test staged-pipe-review.test.mjs verified-pipe-review.test.mjs`
from this directory. All test keys are ephemeral.
