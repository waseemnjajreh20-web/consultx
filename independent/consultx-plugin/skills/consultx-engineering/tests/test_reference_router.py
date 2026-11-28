import hashlib,json,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import reference_router as r
class RouterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=Path(self.tmp.name)
        self.index={"catalog":{"13":[{"code":"801","listed_edition_candidate":2019}]},"direct_referral_candidates":[
            {"code":"801","section":"903.3.1.1","standard":"13","pdf_page":1,"excerpt":"Example fixture, not actual code."}]}
        self.save()
        self.source("13",2022)
    def tearDown(self):self.tmp.cleanup()
    def save(self):
        (self.c/r.INDEX_NAME).write_text(json.dumps(self.index))
    def source(self,n,y,text="7.1.2 Test sprinkler spacing example."):
        row=dict(family="NFPA",standard=n,edition=y,source_file="fixture.pdf",source_sha256=r.SCAN72_SHA256 if n=="72" else "fixture",pdf_page=1,printed_page="test",text=text,
                 text_quality="EXTRACTED_TEXT_VISUAL_VERIFICATION_REQUIRED" if text else "IMAGE_ONLY_VISUAL_REVIEW_REQUIRED",page_kind="BODY_OR_FRONT_MATTER")
        (self.c/f"NFPA{n}-{y}.jsonl").write_text(json.dumps(row)+"\n")
    def verify_referral(self):
        text="903.3.1.1 Synthetic systems. Systems shall be designed in accordance with NFPA 13."
        row=dict(code="801",edition="2024",source_file="synthetic-sbc.pdf",original_pdf_page=1,text=text,
                 source_sha256="a"*64,text_sha256=hashlib.sha256(text.encode()).hexdigest())
        (self.c/"SBC801-2024.jsonl").write_text(json.dumps(row)+"\n")
        self.index["verified_referrals"]=[dict(code="801",section="903.3.1.1",standard="13",sbc_edition="2024",nfpa_edition=2019,
            source_file=row["source_file"],pdf_page=1,source_sha256=row["source_sha256"],text_sha256=row["text_sha256"],normative_quote=text,
            verification_status="VERIFIED_NORMATIVE_REFERRAL",reviewer="Synthetic fixture reviewer",reviewed_at="2026-11-28")]
        self.save()
    def route(self,**kw):
        return r.route("13","sprinkler spacing",corpus=self.c,**kw)
    def referral(self,**kw):
        return self.route(mode="referral",sbc_code="801",sbc_section="903.3.1.1",**kw)
    def test_default_denies(self):
        self.assertEqual(self.route()["status"],"NFPA_BLOCKED_DEFAULT_SBC_ONLY")
        self.assertFalse(self.route()["results"])
    def test_explicit_missing(self):
        self.assertEqual(self.route(mode="explicit")["status"],"NFPA_BLOCKED_NO_EXPLICIT_REQUEST")
    def test_mention_not_permission(self):
        self.assertFalse(r.explicit_request("NFPA 13","13"))
    def test_question_about_referral_not_permission(self):
        self.assertFalse(r.explicit_request("Does SBC reference NFPA 13?","13"))
    def test_negative_arabic(self):
        self.assertFalse(r.explicit_request("لا تستخدم NFPA 13","13"))
    def test_wrong_standard(self):
        self.assertFalse(r.explicit_request("Use NFPA 20","13"))
    def test_explicit_english(self):
        a=self.route(mode="explicit",user_request="Use NFPA 13 2022")
        self.assertEqual(a["status"],"RESULTS")
        self.assertEqual(a["regulatory_status"],"USER_REQUESTED_NFPA_ANALYSIS_ONLY_NOT_SBC_COMPLIANCE")
    def test_explicit_arabic(self):
        self.assertEqual(self.route(mode="explicit",user_request="احسب وفق NFPA 13")["status"],"RESULTS")
    def test_requested_year_missing(self):
        self.assertEqual(self.route(mode="explicit",user_request="Use NFPA 13 2019")["status"],"REQUESTED_EDITION_UNAVAILABLE")
    def test_requested_year_mismatch(self):
        self.assertEqual(self.route(mode="explicit",user_request="Use NFPA 13 2019",edition=2022)["status"],"REQUESTED_EDITION_MISMATCH")
    def test_referral_missing_clause(self):
        self.assertEqual(self.route(mode="referral")["status"],"SBC_CLAUSE_REQUIRED")
    def test_table_alone_not_enough(self):
        self.index["direct_referral_candidates"]=[];self.save()
        self.assertEqual(self.referral()["status"],"SBC_DIRECT_REFERRAL_NOT_ESTABLISHED")
    def test_wrong_referring_code(self):
        self.assertEqual(self.route(mode="referral",sbc_code="201",sbc_section="903.3.1.1")["status"],"SBC_DIRECT_REFERRAL_NOT_ESTABLISHED")
    def test_newer_edition_not_substituted(self):
        a=self.referral()
        self.assertEqual(a["status"],"REFERENCED_EDITION_UNAVAILABLE")
        self.assertEqual(a["required_edition_candidate"],2019)
        self.assertFalse(a["results"])
    def test_explicit_substitution_blocked(self):
        self.assertEqual(self.referral(edition=2022)["status"],"REFERENCED_EDITION_SUBSTITUTION_BLOCKED")
    def test_matched_edition_requires_scope_review(self):
        self.source("13",2019)
        self.assertEqual(self.referral()["status"],"SBC_SCOPE_AND_EDITION_REVIEW_REQUIRED")
    def test_matched_edition_retrieval(self):
        self.source("13",2019)
        self.verify_referral()
        a=self.referral(applicability_confirmed=True)
        self.assertEqual((a["status"],a["selected_edition"]),("RESULTS",2019))
    def test_conflicting_same_code_rows(self):
        self.index["catalog"]["13"].append({"code":"801","listed_edition_candidate":2013});self.save()
        self.assertEqual(self.referral()["status"],"REFERENCED_EDITION_UNRESOLVED")
    def test_page_bypass_blocked(self):
        self.assertFalse(self.route(pdf_page=1)["results"])
    def test_page_explicit(self):
        a=self.route(mode="explicit",user_request="Use NFPA 13 2022",pdf_page=1)
        self.assertEqual(a["results"][0]["pdf_page"],1)
    def test_user_prohibits_referral(self):
        self.assertEqual(self.referral(user_request="الكود السعودي فقط")["status"],"NFPA_BLOCKED_DEFAULT_SBC_ONLY")
    def test_scan_locator_no_quote(self):
        self.source("72",2022,"")
        a=r.route("72","17.7",mode="explicit",user_request="اشرح NFPA 72 2022",corpus=self.c)
        self.assertEqual(a["status"],"IMAGE_REVIEW_REQUIRED")
        self.assertEqual(a["results"][0]["pdf_page_hint"],110)
        self.assertNotIn("excerpt",a["results"][0])
    def test_other_scan_no_locator(self):
        self.source("72",2022,"")
        p=self.c/"NFPA72-2022.jsonl"
        row=json.loads(p.read_text());row["source_sha256"]="different";p.write_text(json.dumps(row)+"\n")
        a=r.route("72","17.7",mode="explicit",user_request="Use NFPA 72",corpus=self.c)
        self.assertEqual(a["status"],"IMAGE_REVIEW_REQUIRED")
        self.assertFalse(a["results"])
    def test_spaced_reference_heading(self):
        self.assertIsNotNone(r.candidate_heading("7.14.2","7.1 4.2 Egress Doors"))
    def test_annex_not_matching_body_heading(self):
        self.assertIsNone(r.candidate_heading("7.14.2","A.7.14.2 Egress Doors"))
    def test_multiple_editions_explicit_requires_selection(self):
        self.source("13",2019)
        self.assertEqual(self.route(mode="explicit",user_request="Use NFPA 13")["status"],"EDITION_SELECTION_REQUIRED")
    def test_matched_edition_is_not_latest(self):
        self.source("13",2019)
        self.verify_referral()
        result=self.referral(applicability_confirmed=True)
        self.assertEqual(result["selected_edition"],2019)
        self.assertEqual(result["available_editions"],[2019,2022])
    def test_72_2019_native_text(self):
        self.source("72",2019,"17.7 Smoke sensing fire detectors.")
        self.source("72",2022,"")
        result=r.route("72","17.7",mode="explicit",user_request="Use NFPA 72 2019",corpus=self.c)
        self.assertEqual(result["status"],"RESULTS")
        self.assertEqual(result["selected_edition"],2019)
        self.assertIn("excerpt",result["results"][0])
    def test_candidates_and_checkbox_not_normative_verification(self):
        self.source("13",2019)
        self.assertEqual(self.referral(applicability_confirmed=True)["status"],"SBC_NORMATIVE_REFERRAL_VERIFICATION_REQUIRED")
    def test_tampered_verification_cannot_authorize(self):
        self.source("13",2019);self.verify_referral()
        self.index["verified_referrals"][0]["source_sha256"]="b"*64;self.save()
        self.assertEqual(self.referral(applicability_confirmed=True)["status"],"SBC_NORMATIVE_REFERRAL_VERIFICATION_REQUIRED")
    def test_false_string_scope_cannot_authorize(self):
        self.source("13",2019);self.verify_referral()
        self.assertEqual(self.referral(applicability_confirmed="false")["status"],"SBC_SCOPE_AND_EDITION_REVIEW_REQUIRED")
    def test_invalid_review_metadata_cannot_authorize(self):
        self.source("13",2019);self.verify_referral()
        self.index["verified_referrals"][0]["reviewed_at"]="unverified";self.save()
        self.assertEqual(self.referral(applicability_confirmed=True)["status"],"SBC_NORMATIVE_REFERRAL_VERIFICATION_REQUIRED")
    def test_wrong_sbc_edition_does_not_authorize(self):
        self.source("13",2019);self.verify_referral()
        self.assertFalse(self.referral(applicability_confirmed=True,sbc_edition="2018")["results"])
    def test_nfpa_table_caption_retrieval(self):
        self.source("13",2022,"Table 7.1.2\nSYNTHETIC SPRINKLER SPACING\nExample only.")
        self.assertTrue(r.route("13","Table 7.1.2",mode="explicit",user_request="Use NFPA 13 2022",corpus=self.c)["results"])
if __name__=="__main__":unittest.main()
