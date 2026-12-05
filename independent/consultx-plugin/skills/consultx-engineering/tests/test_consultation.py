"""Exercise the private report flow with synthetic data and no code excerpts."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from consultation import consult


class ConsultationTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        self.originals = root / "originals"
        self.originals.mkdir()
        self.corpus = root / "corpus"
        self.corpus.mkdir()
        self.original = self.originals / "synthetic.pdf"
        original = b"%PDF-1.4 synthetic identity fixture"
        self.original.write_bytes(original)
        digest = hashlib.sha256(original).hexdigest()
        quote = "Fictional provision used for software testing."
        self.entry = {
            "source": {"code": "801", "edition": "2024", "document_type": "CC",
                       "file": self.original.name, "sha256": digest,
                       "rights": "PRIVATE_USE_ALLOWED"},
            "section": "999.1", "pdf_page": 1, "printed_page": None,
            "quote": quote, "reviewed_by": "Synthetic test fixture",
            "translation_ar": "نص اصطناعي لاختبار البرمجيات",
            "conditions": ["Synthetic condition"], "exceptions": ["Synthetic exception"],
            "referrals": [], "search_terms": ["المخارج"],
        }
        self.project = {"code": "801", "edition": "2024",
                        "question": "ما متطلبات المخارج؟"}
        page = {"code": "801", "edition": "2024", "document_type": "CC",
                "original_pdf_page": 1, "source_file": self.original.name,
                "source_sha256": digest, "text": quote,
                "text_sha256": hashlib.sha256(quote.encode()).hexdigest()}
        (self.corpus / "SBC801-2024.jsonl").write_text(
            json.dumps(page) + "\n", encoding="utf-8"
        )

    def run_report(self):
        return consult(self.project, [self.entry], self.corpus, self.originals)

    def test_report_preserves_evidence_identity_and_context(self):
        result = self.run_report()
        evidence = result["evidence"][0]
        self.assertEqual(result["approval_status"], "NOT_APPROVED")
        self.assertEqual(list(result["report"]), list("ABCDEF"))
        for section in "ABC":
            self.assertEqual(result["report"][section][0]["evidence_id"],
                             evidence["evidence_id"])
        self.assertEqual(result["report"]["C"][0]["exceptions"], ["Synthetic exception"])
        self.assertIn("تصنيف الإشغال", result["report"]["F"]["information_required"])

    def test_tampered_or_missing_original_withholds_quotes(self):
        self.original.write_bytes(b"changed")
        self.assertEqual(self.run_report()["report"]["A"], [])
        self.original.unlink()
        self.assertEqual(self.run_report()["status"], "INSUFFICIENT_EVIDENCE")

    def test_conflicting_edition_withholds_quotes(self):
        self.project["question"] = "SBC 801 2018 المخارج"
        self.assertEqual(self.run_report()["report"]["A"], [])

    def test_changed_quote_withholds_evidence(self):
        self.entry["quote"] = "Invented text"
        self.assertEqual(self.run_report()["evidence"], [])
