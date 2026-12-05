"""Build a preliminary consultation from individually reviewed SBC excerpts."""
import argparse
import hashlib
import json
from pathlib import Path

from knowledge import evidence_pages, normalized, requested_edition, selected_edition, verify_quote

SBC_CODES = {"201", "401", "501", "801"}


def reviewed_evidence(entry, corpus, originals):
    source = entry["source"]
    code = source["code"]
    edition = selected_edition(code, source["edition"])
    if code not in SBC_CODES or not entry["section"].strip():
        raise ValueError("An SBC source and section are required")
    if source["document_type"] not in {"CC", "CR"}:
        raise ValueError("Expected an SBC CC or CR document")
    if source["rights"] != "PRIVATE_USE_ALLOWED" or not entry["reviewed_by"].strip():
        raise ValueError("Source rights and named visual review are required")

    original = (originals / source["file"]).resolve()
    if not original.is_relative_to(originals.resolve()) or original.suffix.lower() != ".pdf":
        raise ValueError("Source PDF must be inside the authorized originals directory")
    if not original.is_file():
        return None
    with original.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != source["sha256"]:
        return None

    pages = [
        page for page in evidence_pages(corpus, code, edition)
        if page["original_pdf_page"] == entry["pdf_page"]
        and page.get("source_file") == source["file"]
        and page.get("document_type") == source["document_type"]
    ]
    if len(pages) != 1:
        return None
    match = verify_quote(pages[0], entry["quote"], digest)
    if match["status"] != "EXACT_EXTRACTION_QUOTE_MATCHED":
        return None
    identity = [code, edition, digest, entry["pdf_page"], entry["section"], match["quote_start"]]
    return {
        "evidence_id": hashlib.sha256(json.dumps(identity).encode()).hexdigest(),
        "source": source,
        "section": entry["section"],
        "pdf_page": entry["pdf_page"],
        "printed_page": entry["printed_page"],
        "classification": "NORMATIVE_REVIEW_ATTESTED",
        "reviewed_by": entry["reviewed_by"],
        "quote": entry["quote"],
        "translation_ar": entry["translation_ar"],
        "conditions": entry["conditions"],
        "exceptions": entry["exceptions"],
        "referrals": entry["referrals"],
    }


def consult(project, entries, corpus, originals):
    question = project["question"]
    code = project["code"]
    edition = project["edition"]
    if code not in SBC_CODES or not normalized(question) or len(question) > 4000:
        raise ValueError("A question and an SBC source family are required")
    if edition is None:
        raise ValueError("Set the applicable project edition explicitly")
    edition = selected_edition(code, edition)

    evidence = []
    gaps = [
        label for key, label in (
            ("occupancy", "تصنيف الإشغال"),
            ("description", "وصف المبنى"),
        ) if not project.get(key)
    ]
    _, edition_error = requested_edition(question, edition)
    if edition_error:
        gaps.append(edition_error)
    else:
        for entry in entries:
            source = entry["source"]
            if source["code"] != code or str(source["edition"]) != edition:
                continue
            if not any(normalized(term) and normalized(term) in normalized(question)
                       for term in [entry["section"], *entry["search_terms"]]):
                continue
            item = reviewed_evidence(entry, corpus, originals)
            if item:
                evidence.append(item)
            else:
                gaps.append(f"تعذر التحقق من أصل الدليل للمادة {entry['section']}")
    if not evidence:
        gaps.append("لا يتوفر دليل مطابق تمت مراجعته")
    return {
        "project": project,
        "review_status": "ENGINEER_REVIEW_REQUIRED",
        "approval_status": "NOT_APPROVED",
        "status": "EVIDENCE_AVAILABLE" if evidence else "INSUFFICIENT_EVIDENCE",
        "evidence": evidence,
        "report": {
            "A": [{"evidence_id": e["evidence_id"], "quote": e["quote"]} for e in evidence],
            "B": [{"evidence_id": e["evidence_id"], "translation_ar": e["translation_ar"]}
                  for e in evidence],
            "C": [{"evidence_id": e["evidence_id"], "conditions": e["conditions"],
                   "exceptions": e["exceptions"], "applicability": "PENDING_ENGINEER_REVIEW"}
                  for e in evidence],
            "D": [],
            "E": ["راجع انطباق الشروط والاستثناءات على بيانات المشروع"] if evidence else [],
            "F": {"information_required": gaps, "authority": project.get("authority"),
                  "referrals_pending": [r for e in evidence for r in e["referrals"]]},
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--reviewed-excerpts", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--originals", type=Path, required=True)
    args = parser.parse_args()
    project = json.loads(args.project.read_text(encoding="utf-8"))
    entries = json.loads(args.reviewed_excerpts.read_text(encoding="utf-8"))
    print(json.dumps(consult(project, entries, args.corpus, args.originals),
                     ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
