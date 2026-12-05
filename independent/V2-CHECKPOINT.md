# ConsultX v2 development checkpoint

## Baseline and provenance

The development base is `ac2c70add02254b0f2b6d82c4f600e45f2ded059` (v1.3.0 Independent Edition). The v1.4.1 bundles are separate release artifacts. Their source build commit is unproven. No git tag matching v1.4.1 was listed by the remote.

| Artifact | SHA-256 |
| --- | --- |
| Claude cloud connector 1.4.1 | `5ed3a05fc14ccbdc8c87f7c0f3d05d980aeb71d47c1e680b902572d077686d57` |
| Public release 1.4.1 | `ab61b4ff1c78b6629e9466b3eb1cca04c9a7dfa648d352c21fe13860d02c084c` |
| Private release 1.4.1 | `c80b1d169f6383410c0e17937a1746ef812a387fc1289239dce6b9b753b7cb2e` |
| CAD/PDF private preview MCPB | `4540c3ea610907baee7f99c43194fb346a0fc084b88a736bdfb373b6913ea722` |
| V55 QA evidence | `9bd67651ba83ead834949a7dc714c811e7b6d2872c51959383eae850d181427e` |
| v1.3.0 public rebuild (two identical clean-source builds on Windows) | `8c6b3831f3a16aee9e7fc90223f29a97efcf9b292e7d0018cbd89abd2e1429bc` |

The 1.4.1 Claude connector configures the public HTTP MCP endpoint. The live connected ConsultX Engineering tools returned 750 L/min for 5 mm/min × 150 m², 45 m³ for 750 L/min × 60 min, and 1.6686609402632937 m of straight-pipe head loss for 750 L/min, 50 m, 100 mm internal diameter and C=120. Independent formula evaluation agreed. The connector invocation does not establish Claude or ChatGPT Web acceptance.

The CAD/PDF preview requires Windows, Python 3.13 and a private workbench. The V55 QA record reports five local tool calls and two negative checks, with external Claude bridge unverified. The offline transfer ZIP and its nested runtime ZIP do not match the V55 source digest listed in the evidence. Preserve the fixtures and locate the exact recorded source before treating the run as reproducible.

Two tracked environment files exist at the base. A limited history check of those paths for common credential signatures returned no matches. A full secret scan is outstanding. No credential values were displayed. The production endpoint, remote branch and submitted artifacts were left untouched.

## Private consultation prototype

Run from the repository root. Keep the project, reviewed excerpts, corpus, source PDFs and report in an authorized private workspace.

```powershell
python independent/consultx-plugin/skills/consultx-engineering/scripts/consultation.py --project PROJECT.json --reviewed-excerpts REVIEWED.json --corpus CORPUS_DIR --originals PDF_DIR
```

The project JSON requires `question`, `code` (201, 401, 501 or 801 as a string), and the exact governing `edition`. It can include `occupancy`, `description` and `authority`. The reviewed excerpts JSON is an array managed by the source reviewer. Each entry requires:

- `source` with `code`, `edition`, `document_type` (CC or CR), `file` as indexed, `sha256` of the PDF and `rights` set to `PRIVATE_USE_ALLOWED`.
- `section`, `pdf_page` (1-based), `printed_page` (nullable), `reviewed_by`, exact `quote` and `translation_ar`.
- Arrays `search_terms`, `conditions`, `exceptions`, and `referrals`. Include Arabic and English search terms for the reviewed provision. Empty conditions or exceptions are reviewer assertions.

Reviewers must compare the clause and its context to the original page and confirm the quote is normative before adding it. The CLI treats this register as trusted reviewer input. It verifies original file and indexed page identity and exact quotation, but does not visually verify the PDF or authenticate the reviewer. Use the existing knowledge and referral scripts to identify candidates for review. The report preserves evidence IDs, leaves applicability and referrals pending and does not determine engineering compliance.

## Checks and gates

- Run `python independent/build_release.py --output <scratch>/baseline.zip` from a clean archive of the base and compare the resulting hash across builds.
- Run `python -m unittest discover -s independent/consultx-plugin/skills/consultx-engineering/tests`. At this checkpoint 119 passed and 2 optional integrations skipped (Tesseract and IfcOpenShell). The baseline had two SQLite cleanup errors on Windows, fixed by explicitly closing both connections.
- Run `python -m unittest discover -s independent/tests`. Baseline packaging tests had eight passes and one environment error because the Windows process lacks symbolic-link privileges. The test remains in place.
- Prototype passes synthetic positive and negative cases. Production knowledge acceptance is blocked pending authorized original SBC PDFs, clause review, confirmed usage rights and the expert-reviewed acceptance set. The private bundle contains indexed SBC records for all four families, which do not substitute for original PDFs.
- Private ChatGPT Web access and public/private user isolation remain unverified. Stage on a separate service with two synthetic identities before adding restricted content. The report does not include validated project classification, hydraulic or simulation results.
- Local rollback uses `git revert` on the development commit. The baseline bundle can be rebuilt from the base commit. The private consultation script and synthetic test are outside the public release whitelist.

## Follow-up checkpoint: private access and CAD recheck

The loopback harness demonstrates the private consultation interface over real local HTTP with synthetic identities. It binds to `127.0.0.1` only. The hosted service and ChatGPT Web integration remain separate acceptance gates.

```powershell
python independent/consultx-plugin/skills/consultx-engineering/scripts/private_consultation_http.py --grants GRANTS.json --projects PROJECTS.json --reviewed-excerpts REVIEWED.json --corpus CORPUS_DIR --originals PDF_DIR
```

- `PROJECTS.json` maps a project ID to server-owned project settings. Use the same project fields as the CLI, omitting the request question. `GRANTS.json` maps SHA-256 digests of independently generated 32-byte URL-safe tokens to lists of allowed project IDs. Keep both files outside Git and use synthetic projects for this harness.
- Send `POST /consult` with an Authorization bearer header and JSON containing only `project_id` and `question`. Project edition comes from the server. Responses use `Cache-Control: no-store`. The handler does not log request content or tokens. Use `401` for invalid credentials, `404` for inaccessible or unknown projects, `400` for invalid fields, and `413` for oversize requests.
- Four integration tests use real local HTTP with two identities. They cover retrieval, anonymous and invalid access, cross-project denial, attempts to override edition or supply identity, and an oversized request. The test harness shares the reviewed reference library across projects. Project metadata is scoped by the grant.
- Before remote deployment, connect using the existing staging OAuth design and a separate protected storage backend. Hosted identity, revocation, audit and retention, and live ChatGPT Web authorization remain unverified. The local bearer harness is for testing only.

The private MCPB was re-run via Python stdio on the supplied demo PDF and DXF. Five positive calls and two rejections passed. PDF annotation and both generated DXFs reopened. Source DXF units were mm, the rebuilt drawing without anchors was correctly marked unscaled, and the requested LINE endpoint was verified by handle in the edited copy. Both original file hashes remained unchanged. The CAD staging branch expects a separate private R01 worker and an upstream authenticated principal. The MCPB provides its own stdio adapter and embedded engine, so it is reassessed here as a local component. Hosted CAD staging and calibration with independently verified anchors remain open.

The updated Python skill suite ran 125 tests, with 123 passed and two optional integrations skipped. The separate symbolic-link packaging test is still constrained by Windows privileges.

## Follow-up checkpoint: steady hydraulic networks

The engineering CLI accepts a new `network` operation. It uses the same source, inlet pressure, node and pipe fields as `tree`, accepts connected rings and parallel pipes, and uses each input pipe orientation as the sign convention for reported flow. It uses the pinned optional WNTR integration and EPANET 2.2 with Hazen–Williams, a single fixed source head, fixed demands and a steady-state run. Working files are isolated in a temporary directory. The existing `tree`, `segment`, `sprinkler` and `demand` operations remain available.

The result reports pressures in bar, signed flows in L/min, head differences in metres and a maximum mass-balance residual in L/min. It rejects disconnected input and failed or non-finite solutions and checks the residual against 0.05 L/min. Negative calculated pressure is flagged. The result is preliminary and carries `ENGINEER_REVIEW_REQUIRED` and `NOT_APPROVED`.

The local acceptance tests exercise an asymmetric parallel loop against the analytical equal-head split, a branch against the independent existing tree calculation, zero-demand static head, negative pressure, and a disconnected case. Comparison tolerances are 0.05 L/min and 0.003 bar. This checkpoint supplies a local CLI run and test evidence. A cloud worker run, pump curves, pressure-dependent sprinkler discharge and code acceptance remain separate.

Set `inputs.pressure_demand` to an object with `minimum_pressure_bar` and `full_demand_pressure_bar` to enable EPANET pressure-dependent demand. Below the minimum pressure, delivery tends to zero. Above the full-demand threshold, delivery equals the entered demand. Between them, delivery follows EPANET's square-root relationship. The source demand must be zero in this mode. Omitting this option preserves the fixed-demand calculation and its existing node fields.

The pressure-dependent result adds `delivered_lpm` and `shortfall_lpm` per node and checks mass balance using delivered flow. Tests cover full, partial and zero delivery, invalid thresholds and invalid source demand. The partial-delivery fixture uses a predetermined flow and the pressure curve plus a separate pipe loss calculation to determine the reference supply pressure. This model uses user-supplied thresholds for junction demands. It does not select code pressures or simulate sprinkler K-factor discharge.
