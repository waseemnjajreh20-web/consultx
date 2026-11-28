# Knowledge retrieval v1.3.0 — SBC first

## Actual source availability

This public source package contains retrieval code and supplied historical
metadata, not the private knowledge database. The private v1.3.0 ZIP was not
attached to this development task. Source metadata declares 23 documents:
five Saudi sources, 16 NFPA standard-edition documents and two supporting
handbooks. Declared page totals are not current validation evidence.

`source-audit.json` and `validation.json` preserve the supplied audit record.
Do not report their counts, source hashes, past tests, image-only status or
retrieval examples as independently verified for the current release. A missing
corpus must produce an explicit unavailable/gap result, not a fabricated answer.

Public releases exclude restricted PDF files, full extracted text, corpora and
private indexes. User-authorized private sources belong in a separate private
workspace. Check hashes, actual PDF page counts, contiguous page ordinals,
document/edition identity, text quality, index integrity and selected retrieval
against the authorized originals. Source authenticity, adoption and
redistribution permission require separate evidence.

## SBC search workflow

The following commands are agent resources for supported host execution. The
user should describe their engineering request; do not ask them to run a
terminal or write code. From the skill directory:

```text
python scripts/knowledge.py "SBC 201 Table 1004.5"
python scripts/knowledge.py "SBC 801 903.3.1.1"
python scripts/knowledge.py "SBC 401 12-2.2.1"
python scripts/knowledge.py "fire damper" --code 501
python scripts/knowledge.py "دليل مباني التعليم سبل الهروب" --code EDU
python scripts/knowledge.py --code 201 --page 1427 --adjacent 1
python scripts/knowledge.py --standard 13
```

Additional implemented controls:

```text
python scripts/knowledge.py "fire damper" --code 501 --edition 2024
python scripts/knowledge.py --build-fts
python scripts/knowledge.py "fire damper" --code 501 --edition 2024 --fts
python scripts/knowledge.py --cross-references 903.3.1.1 --code 801 --edition 2024
```

`--edition` selects exact SBC editions. SQLite FTS5 indexing creates
`search-private.sqlite3` inside the private corpus: keep this file private too.
The FTS path treats bilingual query tokens as literal search data. Cross-reference
results remain same-edition candidates and need original-source verification.

These commands require an accessible authorized corpus. The last command looks
up candidate SBC referenced-standard metadata; it does not authorize retrieval
of NFPA text. Verify the script's current `--help` before selecting optional
flags. Search each relevant code family separately, in Arabic and English where
useful. Exact section/table/figure IDs take precedence over topical similarity.

For each hit retrieve parent context, exceptions, definitions, table notes and
same-edition cross-references. A negative search result does not prove absence.
Reference headings and extracted links are candidates, not verified normative
boundaries. Verify original pages before using numerical limits or quotations.
An education guide, commentary passage or handbook is not governing code.

## NFPA permission gate

Use `reference_router.py`; do not bypass it through lower-level corpus readers
or another tool. The default is denial. Preserve the actual user's intent.

```text
python scripts/reference_router.py 13 "sprinkler spacing"
python scripts/reference_router.py 13 "sprinkler spacing" --mode referral --sbc-code 801 --sbc-section 903.3.1.1 --sbc-edition 2024
python scripts/reference_router.py 13 "sprinkler spacing" --mode explicit --user-request "Use NFPA 13 2022" --edition 2022
```

The example user request is an example only; pass the user's actual words.
Referral mode requires a separately reviewed `verified_referrals` record,
not merely candidate links. The record retains `code`, `section`, `standard`,
`sbc_edition`, `nfpa_edition`, `source_file`, `pdf_page`, `source_sha256`,
`text_sha256`, `normative_quote`, `verification_status` set to
`VERIFIED_NORMATIVE_REFERRAL`, `reviewer` and `reviewed_at`. Confirm the actual
normative clause, scope and exceptions before `--applicability-confirmed`.
An applicable normative SBC referral must identify the actual clause, referring
code edition, referred NFPA edition, scope and exceptions. Do not set an
applicability confirmation merely because a candidate edge exists. If the
referenced edition is missing, block the affected compliance conclusion. Keep
2019 and 2022 records separate; never substitute editions automatically.

Explicitly requested NFPA analysis remains separate from Saudi compliance. A
TOC/scan locator supplies location only, not verified clause text. Verify the
original page and its edition before quoting it. A handbook quotation does
not authorize retrieving or applying an otherwise unauthorized NFPA standard.

## Supporting handbooks

Supporting-library retrieval requires an explicit request for the named source:

```text
python scripts/supporting_library.py search FPH "heat release rate" --user-request "Use Fire Protection Handbook"
python scripts/supporting_library.py search CFI-I "exam preparation" --user-request "Review Fire Inspector I Candidate Handbook"
```

These examples also require an authorized accessible corpus and the actual
user's request. The 2008 Fire Protection Handbook and 2022 Fire Inspector I
Candidate Handbook are dated non-normative background/training. They cannot
fill missing SBC requirements, establish current certification eligibility,
or replace the exact referenced standard edition.

## Private import and index maintenance

Use authorized originals only. Existing import entry points are
`import_pdfs.py INPUT OUTPUT`, `import_nfpa.py INPUT OUTPUT --audit AUDIT` and
`supporting_library.py import INPUT OUTPUT`. Inspect current help/contracts
before execution. Exact source filename/edition mappings matter; do not rename
a file to misrepresent its edition. Preserve every source independently.

An actual register check is available through:

```text
python scripts/import_pdfs.py /authorized/pdfs /private/corpus --verify-register references/source-audit.json
```

Exit status 2 with `INCOMPLETE` or `FAIL` means the collection must not be
reported validated. Preserve diagnostics without exposing protected page text.

`build_reference_index.py --corpus OUTPUT --edition YYYY` rebuilds candidate
referral links for the selected edition. The existing 2024 reference-table page
mappings are not silently reused for other code editions; a new year requires
reviewed mapping.
Revalidate source-specific table ranges and clause contexts after a source
changes. Do not create invented edges to bypass a missing referral. Test
reference resolution for cycles, missing targets and edition conflicts.

A complete private validation record should identify source hashes, actual
pages, index schema/version, integrity checks, retrieved page/section examples,
visual source checks and remaining gaps. Synthetic fixture tests demonstrate
code behavior; they do not validate the unavailable 23-document library.

## Evidence contract

Keep document, edition, filename, content hash, section/table/figure, PDF ordinal,
printed page if verified, source class, extraction quality, applicability and
verification status with every material result. Use null for unknown metadata.
`verify_quote(record, quote, expected_source_sha256)` checks that a quote is
an exact extraction substring and that expected source/text hashes agree. This
checks extraction consistency, not normative status or original-page accuracy.
Mark paraphrases as paraphrases; quote only short verified excerpts. Fragmented
OCR, unverified digit extraction and scan locators cannot support numerical
requirements. All consequential conclusions require `ENGINEER_REVIEW_REQUIRED`.
