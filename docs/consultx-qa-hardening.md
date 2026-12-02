# Calculator QA hardening — 2026-12-02
Stacked on draft PR #41. No deployment or merge authorized.

| Finding | Candidate change | Remaining acceptance |
|---|---|---|
| QA-001 | Independent finite numeric, required field, range and extra field validation in calculator functions; structured MCP calculation errors | CI and raw MCP local/staging negative tests, including authentication |
| QA-002 | Estimated Reynolds number using nominal water viscosity 1.004e-6 m2/s (~20 C); advisory below 4000 | Qualified review of model applicability; no assertion of validity above threshold |
| QA-003 | Explicit pilot velocity guard >10 m/s and tool description | Verify boundary over MCP; not a code limit |
| QA-004 | Advisory thresholds >10,000 m3 storage and >100,000 L/min density flow; results unchanged | Owner/engineer review of provisional thresholds |
| QA-005 | Explicit NOT_VERIFIED and empty verified references; no automatic approval | BLOCKED: authorized SBC/NFPA sources, edition/page/hash and reviewed retrieval required |

Prior live QA: 64 documented cases, including schema rejections (not proof of server validation). New unit tests exercise direct calculator functions independently of transport. Existing CI performs tests, type check and dry-run only for Worker. Do not treat test fixtures as code compliance or real engineering case evidence.

Release remains NO-GO for final engineering approval. Existing OAuth, isolation, audit, rollback, real cases and owner approval gates remain unchanged. No production or staging deployment requested.
