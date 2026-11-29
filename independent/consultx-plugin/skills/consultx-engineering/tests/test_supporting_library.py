import json,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import supporting_library as h
import knowledge
class SupportingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.c=Path(self.tmp.name)
        for key,(year,name,title,role) in h.SOURCES.items():
            row=dict(family="SUPPORTING",source_id=key,edition=year,source_file=name,pdf_page=1,role=role,text="Fire inspection heat release rate example training.")
            (self.c/f"{key}-{year}.jsonl").write_text(json.dumps(row)+"\n")
    def tearDown(self):self.tmp.cleanup()
    def test_no_default_access(self):
        self.assertEqual(h.search("FPH","heat release rate","Find Saudi code",self.c)["status"],"BLOCKED_NO_EXPLICIT_SUPPORTING_SOURCE_REQUEST")
    def test_page_bypass_denied(self):
        self.assertFalse(h.search("FPH","","",self.c,pdf_page=1)["results"])
    def test_explicit_named_request(self):
        a=h.search("FPH","heat release rate","Use Fire Protection Handbook",self.c)
        self.assertEqual(a["status"],"RESULTS")
        self.assertEqual(a["regulatory_status"],"NON_NORMATIVE_NOT_SBC_COMPLIANCE")
    def test_cfi_training_only(self):
        a=h.search("CFI-I","inspection","Review Fire Inspector I Candidate Handbook",self.c)
        self.assertEqual(a["role"],"CERTIFICATION_AND_TRAINING_ONLY")
        self.assertEqual(a["status"],"RESULTS")
    def test_wrong_source_denied(self):
        self.assertFalse(h.allowed("FPH","Review Fire Inspector I Candidate Handbook"))
    def test_arabic_denial(self):
        self.assertFalse(h.allowed("FPH","استخدم Fire Protection Handbook، الكود السعودي فقط"))
    def test_sbc_excludes_handbooks(self):
        self.assertEqual(list(knowledge.evidence_pages(self.c)),[])
if __name__=="__main__":unittest.main()
