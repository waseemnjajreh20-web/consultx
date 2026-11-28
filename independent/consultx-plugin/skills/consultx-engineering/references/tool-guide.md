# Bundled computational resources

These resources are for the agent to execute in the host's supported isolated
execution environment. The end user should describe the task and provide
inputs/evidence; do not ask them to write code or run terminal commands. If
resource access or execution is unavailable, report the specific limitation.
No mandatory local executor, remote MCP or paid service is needed for core use.

## Preliminary calculations

From the skill directory, `python scripts/engineering.py input.json result.json`
accepts `{"operation": "...", "inputs": {...}}`. Inspect the current script
before using optional extensions. The core operations are:

| Operation | Inputs and scope |
|---|---|
| `segment` | `length_m`, `inside_diameter_mm`, `flow_lpm`, `hazen_williams_c`, optional `elevation_rise_m`, `inlet_pressure_bar`, `equivalent_length_m`; one Hazen–Williams fixed-flow segment |
| `sprinkler` | `k_metric` in L/min/√bar, `pressure_bar`; Q = K√P, no inferred listing/code criteria |
| `demand` | `density_lpm_m2`, `design_area_m2`, `additional_flow_lpm`, `duration_min`; preliminary volume only |
| `tree` | `source`, `inlet_pressure_bar`, `nodes`, `pipes`; connected directed rooted tree with fixed demands |

A node is `{id, elevation_m, demand_lpm}`. A pipe is
`{from, to, length_m, inside_diameter_mm, hazen_williams_c, equivalent_length_m?}`.
Edges run away from the source. No loops, pressure-dependent discharge, pump
curves or automatic remote-area selection are implied. Negative pressure
means the assumed demand is infeasible; do not present it as an accepted
operating state. All consequential results require engineer review.

Benchmark: `{"operation":"sprinkler","inputs":{"k_metric":80,"pressure_bar":2.25}}`
returns 120 L/min. Cross-check units and a separate numerical method before
reliance. Exact input files remain with exported results.

## Conceptual drawing and model generation

`python scripts/layout.py model-input.json output-directory` accepts explicit
rectangular dimensions and coordinate arrays. Units are metres; x/y are the
plan axes and z is height above the floor. A wall is two 2D endpoints, a pipe
is two 3D endpoints and a sprinkler is one 3D point. Empty arrays are allowed.
The baseline exports `layout.svg`, `layout.dxf`, `viewer.html` and `model.json`.

The layout is explicit geometry, not automatic CAD reconstruction or a
code-derived sprinkler design. Dimensions must be calibrated or labeled
assumptions. The standalone baseline viewer uses no network library; it
supports orbit, zoom, layer visibility and browser PNG export. The baseline
DXF contains basic metre-unit entities, not native BIM/OCD semantics.

SVG is a plan projection; vertical pipe segments can overlap in plan. No
openings, obstructions, coverage, spacing, pressures or code requirements are
inferred. Validate SVG XML, JSON and DXF read-back; inspect HTML syntax and
browser behavior separately when those tools exist. Do not claim interactive
browser acceptance from syntax checks alone.

## Original example inputs

`assets/examples/layout-input.json` is an original arbitrary 20 × 12 × 6 m
conceptual model. `assets/examples/hydraulic-input.json` is an original
three-node fixed-demand tree, with total supplied demand 240 L/min. Neither
fixture encodes governing design criteria, real project data or a published
code extract.

The agent can execute these from the skill directory:

```text
python scripts/engineering.py assets/examples/hydraulic-input.json hydraulic-result.json
python scripts/layout.py assets/examples/layout-input.json draft-output
```

Read the outputs, verify units/topology and independently check calculations.
For deliverables, retain the example designation and
`ENGINEER_REVIEW_REQUIRED`; do not represent the arbitrary layout as compliant.

## Implemented optional adapter entry points

`scripts/integrations.py` provides these commands when dependencies are
available. Run `status` first and inspect the current command help:

```text
python scripts/integrations.py status
python scripts/integrations.py hydraulics network.json network-result.json
python scripts/integrations.py dxf-inspect draft-output/layout.dxf
python scripts/integrations.py ifc draft-output/model.json conceptual.ifc
python scripts/integrations.py glb draft-output/model.json conceptual.glb
python scripts/integrations.py geometry draft-output/model.json geometry-result.json
python scripts/integrations.py pdf authorized-drawing.pdf drawing-text.json
python scripts/integrations.py ocr authorized-image.png ocr-result.json
python scripts/integrations.py threejs draft-output/model.json viewer-threejs.html
```

Hydraulic network input follows this adapter's contract, not automatically the
core calculation wrapper. The IFC adapter exports supplied pipe segments as
conceptual rectangular proxies, not a complete semantic fire-protection model.
Inspect source contracts and documented round-trip limits before delivery.
The separate Three.js export is distinct from the dependency-free baseline
viewer. PDF/OCR output remains unverified extraction until checked against the
original page, especially for regulatory numerical requirements.

## Optional integration routing

Inspect the adapters actually present under `scripts/` and their current help
or function contracts. Probe availability, license and version; then execute a
small acceptance test. An installed dependency is not proof of adapter success.
Refer to repository-level `INTEGRATIONS.md` and `OCD.md` for the recorded runtime
scope, acceptance evidence and limitations of the current release.

- A tested network solver may handle a problem beyond the tree calculator;
  preserve solver version, units, residual/convergence and scenario controls.
- CAD/BIM and mesh exports need read-back and scale/semantic checks. A
  geometry-only model is conceptual, not a coordinated approved BIM model.
- PDF extraction and OCR require original-page verification for requirements.
- FDS, Smokeview or CFAST availability must be observed. Generating an input
  deck is not execution of the solver or validation of fire/smoke predictions.
- A live OpenConstructionDesign adapter must discover its actual schemas,
  inspect units/context, create isolated drafts and validate export fidelity.
  The optional headless/cloud path must not impose a desktop prerequisite.

Tests under `tests/` are software regression and acceptance cases. They do not
certify engineering design, source authenticity or marketplace acceptance.
