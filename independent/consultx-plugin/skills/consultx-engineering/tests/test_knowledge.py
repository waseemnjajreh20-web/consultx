import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import knowledge as k
class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.dir=Path(self.temp.name)
        for code in ["201","801"]:
            (self.dir/f"SBC{code}.jsonl").write_text(json.dumps(dict(code=code,edition="2024",source_file="fixture.pdf",file_page=1,original_pdf_page=1,printed_page=1,text="Table 1004.5\nMAXIMUM FLOOR AREA ALLOWANCES PER OCCUPANT\nOccupant load mercantile\n909.20.5 Stairway pressurization"))+"\n")
    def tearDown(self): self.temp.cleanup()
    def test_occupant_route(self):
        self.assertEqual(k.search("الحمل الإشغالي لمحل تجاري",corpus=self.dir)["code_filter"],"201")
    def test_exact(self):
        r=k.search("SBC 801 909.20.5",corpus=self.dir)
        self.assertEqual(r["results"][0]["exact_reference_anchors"],["909.20.5"])
    def test_table(self):
        r=k.search("SBC 201 Table 1004.5",corpus=self.dir)
        self.assertEqual(r["results"][0]["exact_reference_anchors"],["1004.5"])
    def test_missing(self):
        self.assertEqual(k.search("SBC 201 903.2",corpus=self.dir)["status"],"NO_MATCH")
    def test_no_corpus(self):
        self.assertEqual(k.search("sprinkler",corpus=self.dir/"missing")["status"],"CORPUS_NOT_AVAILABLE")
    def test_unsupported_language_terms(self):
        self.assertEqual(k.search("اختبار",corpus=self.dir)["status"],"QUERY_NEEDS_TERMS")
    def test_bad_limit(self):
        with self.assertRaises(ValueError): k.search("sprinkler",limit=100,corpus=self.dir)
    def test_anchor_not_subsection(self):
        self.assertIsNone(k.reference_anchor("903.2","903.2.1 This is not the exact clause"))
    def test_page_provenance(self):
        r=k.search("SBC 201 Table 1004.5",corpus=self.dir)["results"][0]
        self.assertEqual((r["source_file"],r["file_page"],r["printed_page"]),("fixture.pdf",1,1))
    def test_electrical_reference(self):
        row=dict(code="401",edition="2024",source_file="electrical.pdf",file_page=43,original_pdf_page=43,printed_page=5,text="12-2.2.1 Nature of current: ac and/or dc.")
        (self.dir/"SBC401.jsonl").write_text(json.dumps(row)+"\n")
        result=k.search("SBC 401 12-2.2.1",corpus=self.dir)
        self.assertEqual(result["results"][0]["printed_page"],5)
    def test_arabic_digits(self):
        r=k.search("SBC ٨٠١ ٩٠٩.٢٠.٥",corpus=self.dir)
        self.assertEqual(r["results"][0]["exact_reference_anchors"],["909.20.5"])
    def test_table_mention_not_caption(self):
        self.assertIsNone(k.reference_anchor("1004.5","Table 1004.5 establishes a factor.","table"))
    def test_page_lookup(self):
        self.assertEqual(k.page("201",1,self.dir)["results"][0]["original_pdf_page"],1)
    def test_guide_only_topic(self):
        row=dict(code="EDU",edition="2022",source_file="guide.pdf",file_page=15,original_pdf_page=15,printed_page=14,text="garbled not evidence",topic_hint="Means of egress / سبل الهروب")
        (self.dir/"EDU.jsonl").write_text(json.dumps(row)+"\n")
        r=k.search("دليل مباني التعليم سبل الهروب",corpus=self.dir)
        self.assertEqual(r["results"][0]["evidence_status"],"GUIDE_TOPIC_ONLY_VISUAL_REVIEW_REQUIRED")
        self.assertNotIn("garbled",r["results"][0]["excerpt"])
    def test_standard_missing(self):
        self.assertEqual(k.standard_catalog("13",self.dir)["status"],"NO_MATCH")
    def test_no_false_nfpa_fulltext(self):
        r=k.standard_catalog("13",self.dir)
        self.assertIn("not NFPA full text",r["warning"])
    def test_multiple_explicit_codes(self):
        self.assertIsNone(k.search("SBC 201 SBC 801 occupant load",corpus=self.dir)["code_filter"])
if __name__=="__main__":unittest.main()
