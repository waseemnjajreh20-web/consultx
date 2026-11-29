# Installation and host verification

## Choose the correct artifact

Use the **public plugin ZIP** from the verified GitHub Release for the portable
plugin. Keep its manifests and all contained skill resources together. Preserve
the plugin identifier `consultx-engineering` when updating an existing install.
Use the checksum file published with the release to confirm download integrity.

The public package contains instructions, calculation/retrieval resources and
metadata. It does not contain the restricted 23-document private knowledge
library. A private package requires the actual authorized source/database files
and separate integrity validation. The missing private attachment cannot be
reconstructed from its file name, audit counts or hashes.

## Install in a supported host

Use the host's supported plugin installation or GitHub marketplace interface
when available to the account. Availability and UI labels vary by host and
account; see `PACKAGING.md` for the verified format and official documentation.
A repository marketplace file supports discovery by compatible clients; it does
not publish or approve the plugin in every ChatGPT directory.

For an existing ConsultX Engineering plugin, use its supported update workflow
and retain its identity. Do not create an unrelated replacement solely to test
upload connectivity. Installation or publishing authentication may require the
account owner to complete the platform's own sign-in/approval screen. Do not
paste passwords or access tokens into a conversation.

A successful upload does not establish that every skill resource, script or
optional dependency can execute in that host. Inspect component diagnostics and
complete the checks below in the actual conversation.

## Conversation readiness checks

Ask ConsultX Engineering to report its actual capabilities, then run a small
engineering request. The agent should execute supported workflows on the
user's behalf; core use does not require the user to write code or run commands.

1. Confirm the skill is selectable/invocable and its version is v1.3.0.
2. Confirm skill-file access, document/image inspection and isolated execution
   separately. A normal conversation without execution can still provide
   evidence-limited guidance but cannot claim script execution or file export.
3. Run the metric sprinkler benchmark: K = 80 L/min/√bar and P = 2.25 bar gives
   Q = 120 L/min. Require inputs, units, method and `ENGINEER_REVIEW_REQUIRED`.
4. Generate an explicitly conceptual small layout and verify its actual exported
   files open. Unsupported exports must be reported as unavailable.
5. Request an SBC-only query. If the private corpus is absent, require a source
   gap message or analysis of an authorized supplied source, not an invented
   citation. Confirm NFPA is denied without a valid permission path.
6. Confirm a missing exact referred NFPA edition is not replaced by a newer one.
7. Confirm optional adapters disclose their runtime, version, license and
   acceptance-test status. No desktop editor or remote MCP is mandatory.

These checks establish host behavior for the tested conversation; they do not
certify source authenticity, whole-project compliance or AHJ approval.

## Private knowledge handling

Attach or expose authorized sources only through the host's approved private
file/workspace mechanism. Do not upload them to the public repository or a
public GitHub Release. Keep original source identity, document/edition, hash,
page count and extraction/index records together. Ensure output artifacts,
logs and diagnostic messages also avoid bulk protected source text.

Before declaring a private library validated, the agent must compare actual
source hashes/page counts with the register, check contiguous pages and index
integrity, and verify selected section/table/figure/exception retrieval against
original pages. Multiple editions stay separate. No current validation of the
missing 23-document collection is implied by this source release.

## Network and optional tools

Core functions have no ConsultX.app, Supabase, Lovable, paid API, shared-token
or local Desktop Executor dependency. Optional free/open integrations may need
host package installation or an available connected service; the agent must
verify the actual environment before using them. Do not activate paid hosting
or subscriptions without explicit approval.

Optional website: https://www.consultx.app/.
Source and releases: https://github.com/waseemnjajreh20-web/consultx.
