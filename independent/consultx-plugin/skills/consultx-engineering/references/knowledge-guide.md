# Knowledge retrieval v1.3.0 — SBC FIRST

Private corpus includes five Saudi sources (5,772 PDF pages) and 16 NFPA
standard-edition documents (3,847 PDF pages) and two non-normative supporting handbooks (3,525 pages). All ordinals are accounted for, not all are
searchable or verified. NFPA 72 2022 is image-only (440 pages), with a
visually checked chapter/selected section locator. Fifteen other NFPA documents
have unverified page text. Read `source-audit.json` and `authority-policy.md`
before claiming coverage. Public builds do not include private data.

## SBC first
From the skill folder, use host execution if available:
- `python scripts/knowledge.py "SBC 201 Table 1004.5"`
- `python scripts/knowledge.py "SBC 801 903.3.1.1"`
- `python scripts/knowledge.py "SBC 401 12-2.2.1"`
- `python scripts/knowledge.py "fire damper" --code 501`
- `python scripts/knowledge.py "دليل مباني التعليم سبل الهروب" --code EDU`
- `python scripts/knowledge.py --code 201 --page 1427 --adjacent 1`
- `python scripts/knowledge.py --standard 13`

The last command returns candidate SBC reference-table metadata only.
No NFPA clause search occurs in the SBC engine. Search separate SBC families
for multidisciplinary questions. No match does not prove absence.
Inspect original PDF pages, headings, exception blocks, tables and figures.
For education guide 2022 only use topic hints and visual original review.

## NFPA permission gate
Never use lower-level NFPA corpus readers as a shortcut.
- Default denial: `python scripts/reference_router.py 13 "sprinkler spacing"`
- Referral check: `python scripts/reference_router.py 13 "sprinkler spacing" --mode referral --sbc-code 801 --sbc-section 903.3.1.1`
  NFPA 13-2019 is now available for the SBC 801 table's 2019 edition candidate.
  NFPA 13-2022 remains blocked as a substitute. Set `--applicability-confirmed` only after inspecting actual clause and scope.
- Explicit user request: `python scripts/reference_router.py 13 "sprinkler spacing" --mode explicit --user-request "Use NFPA 13 2022" --edition 2022`
  Pass the actual user's words, not an agent-generated permission. Output
  is labeled non-governing for SBC compliance.
- Scanned NFPA 72, only when user explicitly requests it:
  `python scripts/reference_router.py 72 "17.7" --mode explicit --user-request "Use NFPA 72 2022"`
  This yields a verified printed/PDF page locator, not extracted clause text.
- Gated page reading: add `--page N --adjacent 1` to a permitted NFPA command.

## Rebuild and extend (maintainer only)
Authorized PDFs must remain private. The existing SBC importer is
`scripts/import_pdfs.py INPUT OUTPUT`. NFPA importer supports the 16 specified
filenames/editions: `python scripts/import_nfpa.py INPUT OUTPUT --audit AUDIT`.
It uses PyMuPDF and optional Poppler pdftotext to preserve words in
glyph-fragmented sources; no OCR. Other filenames and editions require a
verified mapping and extension; do not rename to misrepresent an edition.
Run `python scripts/build_reference_index.py --corpus OUTPUT` to regenerate
candidate links. Source-specific table page ranges must be revalidated when
a document changes. The host should execute commands for the user, not ask
them to write code.

Full private build contains the NFPA 72 scan and education guide PDF.
Compact private build omits only the NFPA 72 scan to reduce archive size;
use the authorized original attachment for visual reading. The other NFPA
and SBC originals remain with the user; the text corpus does not replace
originals for checking tables or figures. Public package excludes corpus
and private PDFs. No paid backend, remote MCP, or local executor is required.

The private index contains 186 catalog clause candidates and 165 direct-referral text candidates. Neither count certifies completeness or applicability.

## Additional editions and supporting documents
- NFPA 13-2019 and NFPA 72-2019 are searchable, separate from 2022.
- NFPA 2-2020, 11-2021, 16-2019, 170-2018 have separate gated records.
- `python scripts/supporting_library.py search FPH "heat release rate" --user-request "Use Fire Protection Handbook"`
- `python scripts/supporting_library.py search CFI-I "exam preparation" --user-request "Review Fire Inspector I Candidate Handbook"`
- `python scripts/supporting_library.py import INPUT OUTPUT` imports only the two exact verified source filenames; keep data private.
Use actual user authorization. These results are explicitly non-normative.
The 2019 text-based NFPA 72 must not be routed through the 2022 scan locator.
