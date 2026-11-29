# SBC-first authority and NFPA decision policy (v1.3.0)

## Decision matrix
| Situation | Action |
|---|---|
| Saudi project, no explicit NFPA request | Retrieve applicable SBC first; no NFPA text by default. |
| NFPA appears in commentary, bibliography, index or reference catalog only | Not sufficient permission. Identify actual normative SBC clause. |
| Applicable SBC clause expressly refers to NFPA | Check scope, exceptions, referring code's listed edition, and amendments; retrieve only the referred edition. |
| Referring edition missing | Report exact gap; do not use newer/older NFPA as a substitute. |
| Several referring codes list different editions | Establish applicable provision/jurisdiction/AHJ; do not choose automatically. |
| User explicitly asks to use NFPA | Retrieve requested edition or identify available edition; label analysis as separate from Saudi compliance. |
| User explicitly says SBC only | Do not retrieve NFPA text; describe any referral as an unresolved dependency. |
| NFPA scan or weak text extraction | Visual source review required; never infer a requirement from a TOC or corrupt digits. |

The reference-table rows and direct-referral edges are automatically extracted
candidates, not a legal determination. Their existence does not establish
scope or adoption. Verify exact wording and exceptions in original source.
The router is a workflow guard, not an access-control or security boundary.
Do not bypass it through another search or manual reading.

## Required citation record
- Governing Saudi code, edition, document type (CC/CR), applicable clause,
  original PDF ordinal, printed page if verified, and evidence status.
- If NFPA is used: permission basis (SBC_REFERRAL or EXPLICIT_USER_REQUEST),
  referring clause and extent of incorporation, referenced edition,
  supplied edition, NFPA clause/page and source identity.
- Separate mandatory provisions from commentary, informative annexes,
  guidance, engineering assumptions, and user-requested alternate criteria.
- Check applicable amendments, errata and TIA before issuing a consequential
  result. No claim these copies are authenticated, current, or legally adopted.
- When evidence is missing or mismatched, explicitly report this; do not
  fabricate quotations or silently resolve conflicting editions.
- All consequential findings: ENGINEER_REVIEW_REQUIRED; NOT APPROVED.

## Standard-lookup cautions
The 2024 SBC reference-table candidates are not the same as the 16 NFPA
standard-edition documents supplied. The candidate index covers inspected SBC 201/801/501
NFPA table ranges and candidate direct references in SBC 201/401/501/801
page text. It is not exhaustive; 401 reference-table coverage is unverified.
A negative result is not a finding of absence. If a direct candidate exists
without a table row, verify edition from an authorized original before use.

Use the private source collection only where authorized. Protected PDF files
and extracted text must not be published publicly. No source redistribution
rights were independently verified.

## Non-normative supporting documents
The 2008 Fire Protection Handbook and 2022 Fire Inspector I Candidate
Handbook are not a third permission path to NFPA or SBC compliance.
Use only on an explicit user request for the named handbook, as dated
background/training. Never use handbook excerpts, sample exams, diagrams or
quoted standards to establish code requirements or to replace missing editions.
