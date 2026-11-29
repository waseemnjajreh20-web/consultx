# Bundled computational resources

Run scripts yourself using the host's available isolated code execution. Do not
ask the end user to write commands. These commands are for the agent, not
installation instructions. If execution or skill resource access is unavailable,
report it and use transparent manual methods or host-generated equivalents.

`python scripts/engineering.py input.json result.json` accepts a JSON object
with `operation` and `inputs`. Four operations:

- `segment`: length_m, inside_diameter_mm, flow_lpm, hazen_williams_c,
  elevation_rise_m (default 0), inlet_pressure_bar (default 0),
  equivalent_length_m (default 0).
- `sprinkler`: k_metric (L/min/sqrt(bar)), pressure_bar (gauge).
- `demand`: density_lpm_m2, design_area_m2, additional_flow_lpm, duration_min.
- `tree`: source (node ID), inlet_pressure_bar, nodes (array of
  {id,elevation_m,demand_lpm}), pipes (array of
  {from,to,length_m,inside_diameter_mm,hazen_williams_c,equivalent_length_m?}).
  Edges must be directed away from root. No loops, pump curve, automatic design
  area selection, or pressure-dependent flow. Negative pressure is a warning,
  not a valid operating state.

Example:
```json
{"operation":"sprinkler","inputs":{"k_metric":80,"pressure_bar":2.25}}
```
Expected flow: 120 L/min.

`python scripts/layout.py model-input.json output-directory` exports four
files: layout.svg, layout.dxf, viewer.html, model.json. Supply calibrated or
explicitly assumed dimensions. Coordinates are metres, x/y plan, z height
above floor. Each wall is a pair of 2D endpoints, each pipe a pair of 3D
endpoints, each sprinkler a 3D point. Empty arrays allowed. Example:
```json
{
  "width_m": 20, "depth_m": 12, "height_m": 6,
  "walls": [[[10,0],[10,4]]],
  "pipes": [[[1,6,5.5],[19,6,5.5]]],
  "sprinklers": [[5,6,5.5],[10,6,5.5],[15,6,5.5]]
}
```
This example is arbitrary geometry, NOT a code-derived sprinkler design.
Viewer supports orbit, zoom, layer visibility and PNG export in a browser.
DXF has metre units and basic entities, not native BIM or OCD semantics.
SVG is a plan projection; vertical pipes may overlap in plan. No openings,
obstructions, coverage or hydraulic pressure data are inferred. No files
are sent to any network service by these scripts.

Before delivery validate SVG XML, DXF structure and read-back where a
compatible parser is available, and JSON. Check the HTML script syntax and
browser behavior when browser tooling exists. Do not claim a browser test if
only syntax was checked.

Reference tests: `python -m unittest discover -s tests -v` from the skill
directory. Tests are unit/fixture checks, not professional certification.
