# Executed optional engineering integrations — v1.3.0

The independent core is standard-library Python. These adapters execute in an authorized
ChatGPT/Codex cloud runtime when its Python, system tools and file execution are available.
No subscription, desktop executor, shared token, ConsultX web service, Supabase or Lovable
is needed. A skills-only host without code execution cannot run these adapters; it must
report that capability gap. Installing this ZIP does not grant new host capabilities.

## Acceptance evidence

Executed in the development cloud on 2026-11-28, Python 3.12.14. Run from repository root:

```sh
python -m unittest discover -s independent/consultx-plugin/skills/consultx-engineering/tests -p test_integrations.py -v
python -m unittest discover -s independent/consultx-plugin/skills/consultx-engineering/tests -p test_engineering.py -v
```

**14 optional integration acceptance tests passed, zero skipped; 17 original core
engineering/layout tests passed.** Synthetic fixtures contain no copyrighted code criteria.
The integrated full-suite/CI outcome is recorded in the release validation report.
Discovery alone always reports `NOT_TESTED_BY_DISCOVERY`; successful installation is
never treated as a completed acceptance test.

| Component | Executed version | Executed acceptance | Limits |
| --- | --- | --- | --- |
| IfcOpenShell | 0.9.0.post1 | IFC4 creation, hierarchy, metre units, placements, per-object review properties, reopen and actual geometry tessellation | Supplied pipe lines become rectangular `IfcBuildingElementProxy` geometry. No automatic semantic MEP, fittings, connectivity or code approval. |
| ezdxf | 1.4.5 | Independently parses the existing ASCII DXF export; metre units, entity counts and audit checked | Explicit geometry; DWG conversion and arbitrary drawing interpretation are not implemented. |
| WNTR + EPANET | 1.5.0 + EPANET 2.2 | Real binary solver on single-pipe benchmark, symmetric loop, continuity, negative-pressure and invalid-input tests | Steady-state fixed demands, reservoirs and pipes only. Adapter does not expose pumps, valves, pressure-dependent sprinkler discharge, extended-period or transients. |
| Shapely | 2.2.0 | Explicit envelope area 240 m² and internal-wall length 4 m | No inferred occupancy, exit layout, automatic travel-distance or coverage determination. |
| Trimesh | 5.2.2 | GLB creation/reopen; 3 geometries and bounding dimensions 20 × 12 × 6 m | Conceptual envelope and supplied pipe geometry; no clash/compliance result. |
| Three.js | 0.187.0 / r187 | Real bundled library under Node: ObjectLoader parse, JSON round-trip, metre metadata and bounds | Self-contained WebGL HTML generated. Browser rendering, GPU compatibility and interaction were not exercised by these Node tests; canvas/SVG fallback remains available. |
| PyMuPDF | 1.26.7 | Creates and reopens a synthetic PDF; exact page count and text retrieval; explicit page-limit rejection | Extracted text is untrusted evidence, not verified regulatory text; OCR/table interpretation still needs visual review. |
| Tesseract | 5.5.0 | Actual process OCR of synthetic English image; string 12345 recovered; language-injection rejection | Installed language data: `eng`, `osd`. Arabic OCR is unavailable until separately installed and tested. |
| SQLite FTS5 | SQLite 3.53.1 | Actual FTS virtual-table insertion/query | Knowledge-engine policy/Arabic tests are separately maintained. |
| FDS | unavailable | `command -v fds` returned no binary | No CFD solver or smoke fields generated. |
| Smokeview | unavailable | `command -v smokeview` returned no binary | No solver-result visualization executed. |
| CFAST | unavailable | `command -v cfast` returned no binary | No zone-model simulation executed. |

OpenConstructionDesign is handled by `scripts/ocd_adapter.py` and its separate tests,
not by pretending the optional Python adapters contain its external binary. Its official
release and AGPL license are independently reviewed in the OCD adapter documentation.

### Hydraulic verification

The single pipe has reservoir head 50 m, outlet elevation 2 m, demand 600 L/min
(0.01 m³/s), length 100 m, internal diameter 0.1 m and Hazen–Williams C=120.
EPANET uses the customary-unit coefficient 4.727 with diameter exponent 4.871.
Converting independently to SI yields coefficient 10.66682948893 and head loss
2.20999700535 m; expected outlet pressure head is 45.7900029947 m. The executed
EPANET result is 45.7900009155 m, within the predefined 0.0001 m tolerance.
The four-pipe symmetric loop divides 600 L/min into two 300 L/min branches;
continuity residuals are checked below 0.001 L/min in the acceptance fixture.
The adapter rejects runtime residuals exceeding 0.01 L/min.

The existing preliminary single-segment formula retains its rounded diameter
exponent 4.87 and SI coefficient 10.67 (2.20557 m for this benchmark), preserving
its established API and tests. Its roughly 0.2% difference in friction loss is
an empirical-coefficient convention difference, not evidence of exact equivalence.
Neither model verifies design criteria, remote area selection, sprinkler listings,
minimum pressures or an entire fire-protection design.

Every engineering result/export carries `ENGINEER_REVIEW_REQUIRED`. Negative
fixed-demand pressures are flagged as infeasible. All inputs require finite numeric
values with named SI units. Hydraulic identifiers are bounded ASCII identifiers,
networks must be connected, and OCR uses an argument array without a shell,
with file-size, pixel-count, language and execution-time limits.

## Usage

Cloud executors can install `independent/requirements-integrations.txt`; Python wheels,
large solver binaries and dependency directories are excluded from the public plugin.
Tesseract is a separate OS package. `six` is explicitly included because this WNTR
version imports it without declaring a dependency. Users of ordinary ChatGPT
conversations are never asked to install desktop software.

From `independent/consultx-plugin/skills/consultx-engineering/`:

```sh
python scripts/integrations.py status
python scripts/integrations.py hydraulics examples/hydraulic-network.json result.json
python scripts/layout.py examples/concept-layout.json output
python scripts/integrations.py dxf-inspect output/layout.dxf audit.json
python scripts/integrations.py ifc examples/concept-layout.json concept.ifc
python scripts/integrations.py glb examples/concept-layout.json concept.glb
python scripts/integrations.py threejs examples/concept-layout.json viewer.html
python scripts/integrations.py geometry examples/concept-layout.json geometry.json
python scripts/integrations.py pdf authorized-input.pdf extracted.json
python scripts/integrations.py ocr authorized-image.png ocr.json
```

`hydraulics` input names explicitly state units. Reservoir nodes use `head_m`;
junction nodes use `elevation_m` and `demand_lpm`. Pipe fields are `id`, `from`,
`to`, `length_m`, `inside_diameter_mm`, `hazen_williams_c`. No hidden code default
criterion is applied. Examples are conceptual, not a recommended design.

## License review and distribution boundaries

| Dependency | License checked from installed metadata / upstream | Distribution decision |
| --- | --- | --- |
| [IfcOpenShell](https://github.com/IfcOpenShell/IfcOpenShell) | LGPL-3.0-or-later | External optional dependency; not bundled. Review linking/distribution obligations before downstream redistribution. |
| [ezdxf](https://github.com/mozman/ezdxf) | MIT | External optional dependency. |
| [WNTR](https://github.com/USEPA/WNTR) | Revised BSD / BSD-3-Clause | External optional dependency. Bundled upstream EPANET runtime is exercised via WNTR; no binary copied into the plugin. |
| [Shapely](https://github.com/shapely/shapely) | BSD-3-Clause | External optional dependency. |
| [Trimesh](https://github.com/mikedh/trimesh) | MIT | External optional dependency. |
| [Three.js](https://github.com/mrdoob/three.js) | MIT | Version 0.187.0 minified bundle included with `assets/vendor/THREE-LICENSE.txt`. |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | AGPL-3.0-or-later or commercial | External optional dependency, no proprietary license purchased. AGPL/source and network-use obligations must be assessed for any deployed combined service. The public plugin does not redistribute PyMuPDF. |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) | Apache-2.0 | External executable; no binary or language data bundled. |
| [SQLite](https://www.sqlite.org/copyright.html) | Public domain | Used through Python's standard library. |

The Three.js bundle was generated from the official npm `three@0.187.0` package
using `esbuild@0.28.2`, command `esbuild three/build/three.module.js --bundle
--minify --format=iife --global-name=THREE`; the original MIT notice is retained.
No OpenConstructionDesign, FDS, Smokeview, CFAST or proprietary source binary
is redistributed. No license assessment here grants rights to third-party
SBC/NFPA documents, which remain separately restricted.
