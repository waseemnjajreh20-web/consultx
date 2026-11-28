# SBC-first authority and NFPA decision policy — v1.3.0

The Saudi Building Code is the primary governing technical reference for Saudi
projects, subject to applicable laws, adoption instruments, local amendments
and established AHJ/project conditions. Determine the actual adopted edition;
publication date alone does not establish adoption.

| Situation | Required action |
|---|---|
| Saudi project without explicit NFPA request | Retrieve applicable SBC first; deny NFPA text by default. |
| NFPA appears only in commentary, bibliography, catalog or reference table | Locate an actual applicable normative SBC referral; the mention alone is insufficient. |
| Applicable normative SBC provision expressly refers to NFPA | Verify clause, scope, exceptions, referring code edition and exact referenced edition before retrieval. |
| Referred edition missing or unverified | Report the exact gap; never substitute another edition automatically. |
| Different SBC provisions/codes reference different editions | Resolve applicability and AHJ basis; preserve editions separately. |
| User expressly requests NFPA analysis | Respect the requested standard/edition; label separate from Saudi compliance. |
| User says SBC only, merely mentions NFPA or asks whether SBC refers to it | Do not treat this as NFPA authorization. |
| Image-only, corrupt OCR or TOC locator | Inspect authorized original pages; infer no requirements or quotations from locators. |
| Handbook or education guide supplies similar guidance | Keep non-normative; do not use it to replace missing code or editions. |

## Permission paths

`SBC_REFERRAL` requires an applicable normative provision that explicitly refers
to the standard. Preserve the exact referral chain and scope. A candidate index
is only a search aid. Confirm the original wording, boundaries and exceptions
before attesting applicability. Further NFPA-to-NFPA references also need a
verified incorporation basis and exact edition; no automatic traversal.

`EXPLICIT_USER_REQUEST` requires the actual user's express NFPA request. Preserve
its words and scope. If the edition is ambiguous, identify the available choice
or seek clarification before consequential use. This permission does not make
NFPA the governing reference for Saudi compliance. Do not rewrite a user's
message to manufacture authorization. There is no third automatic path.

The router is a workflow guard, not an authorization or file-security boundary.
Do not bypass it through direct readers or alternate tools. Keep source files
private using actual storage/access controls. Missing coverage and negative
searches remain unresolved; they are not findings that no requirement exists.

## Citation and classification requirements

Retain governing Saudi code, exact edition and document type (CC/CR), clause,
PDF ordinal, printed page if verified, source hash, verification status and
applicability. NFPA results additionally require the permission basis,
referring clause and scope where applicable, referenced/requested edition,
retrieved edition, NFPA clause/page and source identity.

Classify mandatory provisions separately from commentary, informative annexes,
figures, guidance, engineering assumptions and user-requested alternate criteria.
Verify tables, figures, signs, units, exceptions and relevant errata/TIA against
authorized originals. Never invent quotations or resolve an edition conflict
silently. Use null for unknown metadata and label paraphrases explicitly.

## Available evidence in this source release

The separate private knowledge ZIP was not attached to this development task.
The overlay's `source-audit.json` and `validation.json` are retained supplied
historical metadata. They do not prove current access, full coverage, source
hash/page-count verification, legal adoption or redistribution rights for the
23 declared sources. Exact private-library validation remains pending access
to authorized originals and database files.

Restricted PDFs and full extracted text must stay out of public repositories,
release packages, logs and external transfers unless redistribution permission
covering that material has been established. Access permission alone is not
redistribution permission.

## Non-normative supporting documents

The Fire Protection Handbook (20th edition, 2008) and Fire Inspector I Candidate
Handbook (2022) are dated engineering background/training. Retrieve only on an
explicit user request for the named source. Their quoted standards, examples
and diagrams cannot establish governing requirements, replace a missing
referred edition or create a new NFPA authorization path.

Apply `ENGINEER_REVIEW_REQUIRED` and `NOT_APPROVED` to consequential advisory
findings. A passing retrieval guard, calculation or package test does not
certify engineering compliance or AHJ acceptance.
