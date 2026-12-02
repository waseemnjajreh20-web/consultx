# Production 1.0 capability matrix

Status date: 2026-12-02. All engineering output remains
`ENGINEER_REVIEW_REQUIRED` and `NOT_APPROVED`.

| Capability | Evidence | Current release state |
|---|---|---|
| Remote MCP initialize/list/call | Live production baseline and local official SDK v2 round trip | Staging candidate verified; production remains v1.4.0-pilot |
| Water storage calculation | Live call and regression test | Working, preliminary SI calculation |
| Density-area flow | Live call and regression test | Working, preliminary SI calculation |
| Single-pipe friction | Live call and regression test | Working, preliminary SI calculation |
| Plugin packaging | Official Agent Plugins schema passed in CI | Public v1.3.0 package verified; private package unavailable |
| MCP bridge | 24 tests on Node 20 and 22 | Integration candidate; not the production transport |
| DXF | ezdxf 1.4.5 synthetic export audit | Limited explicit geometry; no general drawing interpretation |
| DWG | No converter or real acceptance evidence | Blocked/unavailable |
| PDF | PyMuPDF synthetic extraction tests | Extraction only; evidence remains untrusted until reviewed |
| OCR | Tesseract English fixture | English only; Arabic unavailable |
| IFC/BIM | IfcOpenShell IFC4 create/reopen/tessellate fixture | Conceptual proxies; no verified MEP connectivity |
| Hydraulic network | WNTR/EPANET 2.2 benchmark and loop tests | Fixed-demand reservoir/pipe networks only |
| Pumps, valves, sprinkler discharge | No accepted adapter | Unavailable |
| Geometry | Shapely explicit area/length fixtures | Measured supplied geometry only |
| GLB/3D | Trimesh and Three.js Node fixtures | Conceptual visualization; browser/GPU unverified |
| FDS/Smokeview | Binaries unavailable | Unavailable; no results may be claimed |
| CFAST | Binary unavailable | Unavailable; no results may be claimed |
| SBC/NFPA private retrieval | Source register only; source files absent | Blocked; zero current private sources verified |
| OAuth 2.1 login/consent | No selected real identity provider | Blocked |
| Tenant/project isolation | No deployed identity-backed storage evidence | Blocked |
| Rate limiting/durable audit | Not implemented in staging candidate | Blocked |
| Three real engineering cases | 0/3 owner-supplied cases accepted | Blocked |

Synthetic fixtures prove software behavior only. They do not prove suitability
for a building, regulatory compliance, solver validity outside the tested scope,
or acceptance by a qualified engineer or authority having jurisdiction.
