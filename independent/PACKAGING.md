# ConsultX Engineering packaging and distribution

Checked 2026-11-28 against the [official OpenAI packaging documentation](https://developers.openai.com/plugins/build/plugins), [submission requirements](https://developers.openai.com/plugins/deploy/submission), [submission errors](https://developers.openai.com/plugins/deploy/submission-errors), and [GitHub workspace import documentation](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github).

## Implemented package

`consultx-plugin/plugin.json` uses Agent Plugins 1.0 and retains `consultx-engineering` at version `1.3.0`. The compatibility manifest is synchronized. The package contains one immediately discoverable skill, original workflows, scripts, tests, examples, an icon and the MIT Three.js asset/license. There is no MCP server, account binding, token, Desktop Executor or external runtime endpoint. The website is optional product information.

The repository catalog is `.agents/plugins/marketplace.json`. Its source is `./independent/consultx-plugin`, resolved relative to the repository root. This is a Git-backed catalog, distinct from public directory approval. Workspace admins can import the repository URL with Path empty, then inspect import results. That operation requires the intended workspace's administrator and GitHub authorization; repository write access alone is insufficient. Workspace policies are configured separately from catalog hints.

The overlay's `Engineering` category was invalid and is now `Productivity`. Its first prompt had 143 characters; the public submission limit is 128. Only that prompt was shortened. The array type, prompt order and other two prompt values are preserved. Existing publisher metadata is retained without claiming verified developer status.

## Executed acceptance

- JSON/YAML parsing and portable JSON Schema validation passed against the official schema downloaded on the check date. Its SHA-256 is `0a4aad95ce337878ad38802ebf0daa3fde76abe3f65400c86bcbb1ec0b3ab883`; CI pins it and reports schema changes rather than accepting them silently.
- Nine packaging/security regression tests passed: identity/prompt checks, deterministic ZIPs, restricted-file exclusion, private-library refusal, tamper detection, traversal refusal, symlink refusal, credential pattern checks and workflow contracts.
- Codex CLI `0.172.0-alpha.2` accepted the marketplace and installed `consultx-engineering@consultx-engineering` version `1.3.0`. Its listing returned `installed: true` and `enabled: true`. This proves local Codex ingestion; it does not prove a ChatGPT conversation invoked the new skill.
- The CLI's remote global catalog lookup returned HTTP 451 with `no_biscuit_no_service`. No successful global directory acceptance or ChatGPT invocation is asserted.

## Public release boundary

`python independent/build_release.py` produces a reproducible public archive and SHA-256 sidecar. Every shipped path is explicitly allowlisted. Unknown files, source PDFs, extracted JSONL text, databases, corpus/private folders, secrets and caches are excluded. Symlinks are refused. Historical `references/validation.json` is retained as supplied evidence in source, but excluded from public packages because its original corpus tests were not executable without the missing private input.

The archive has one `consultx-engineering/` root. `PACKAGE-MANIFEST.json` records the version, public classification and the exact content hash of each member. Validation checks size limits before decompression, canonical paths, CRCs, manifest identity, exact file inventory and all hashes. The GitHub Release must publish only the `*-public.zip` and matching checksum; never attach a private archive to this public repository.

## Private edition gate

The supplied overlay includes a register declaring 23 original documents, but the private knowledge ZIP was not attached successfully. A manifest is not the source material. No complete private edition has been built or verified.

A future authorized private build uses `build_release.py --private-sources SOURCE_DIR --private-corpus CORPUS_DIR --output OUTSIDE_REPOSITORY-private.zip`. The builder requires all 23 source hashes, PDF page counts, complete source page ordinals, edition/family metadata, page-text hashes and source-text re-extraction to pass. It refuses missing or altered inputs. The output must be outside the public repository, includes protected sources and extracted pages for authorized private use, and has no GitHub Actions upload path. Passing integrity does not establish OCR quality, legal applicability or redistribution permission.

## CI and version management

The validation workflow runs on pull requests, development/main pushes and manual dispatch. It validates the pinned official schema, marketplace, engineering/source-policy regressions, packaging/security regressions, optional installed engines, OCR/Three.js exports, source-integrity fixtures, static security findings, dependency vulnerabilities and the existing web application build. Third-party Actions are pinned to full commit SHAs.

`consultx-release.yml` verifies the tag matches the portable manifest, reruns regressions and produces public-only release artifacts. It does not upload private knowledge or autonomously certify engineering readiness. The release publisher separately verifies the uploaded asset digest. Before a new release, change both manifests together and update release notes; a mismatched tag fails validation.

## Public directory submission gaps

A valid ZIP and GitHub Release do not confer public directory approval. Public submission still requires the chosen verified developer identity, publisher-confirmed privacy/terms/support pages, reviewed listing metadata and the portal's actual acceptance results. None is invented here. An administrator import or explicit directory submission must be verified in its intended account before claiming success. Core calculations run in a supported ChatGPT cloud execution environment; availability of execution is controlled by that conversation's host.
