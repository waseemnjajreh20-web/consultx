"""Copyright-free retrieval, index and evidence regression fixtures."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import knowledge as k


class RetrievalIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=Path(self.tmp.name)
        self.text='903.2 Synthetic sprinkler provision. See Section 904.1.\nException: Synthetic exemption.\n❖ Synthetic commentary only.\n904.1 Synthetic secondary provision.\nFigure 904.1\nSYNTHETIC LAYOUT\n'
        self.row=dict(code='801',edition='2024',source_file='synthetic.pdf',original_pdf_page=1,file_page=1,
                      document_type='CC',source_sha256='a'*64,text=self.text,
                      text_sha256=hashlib.sha256(self.text.encode()).hexdigest())
        self.write(self.row)

    def tearDown(self): self.tmp.cleanup()
    def write(self,row):
        (self.c/f"SBC801-{row['edition']}.jsonl").write_text(json.dumps(row)+'\n')
    def test_multiple_sbc_editions_never_mix(self):
        older={**self.row,'edition':'2018','text':'903.2 Older synthetic sprinkler provision.'}
        older['text_sha256']=hashlib.sha256(older['text'].encode()).hexdigest()
        self.write(older)
        self.assertEqual(k.search('SBC 801 903.2',corpus=self.c,edition='2018')['results'][0]['edition'],'2018')
        self.assertEqual(k.search('SBC 801 903.2',corpus=self.c)['results'][0]['edition'],'2024')
        self.assertEqual(k.search('SBC 801 903.2',corpus=self.c,edition='2021')['status'],'CORPUS_NOT_AVAILABLE')
    def test_explicit_sbc_query_year_never_silently_substituted(self):
        self.assertEqual(k.search('SBC 801 2018 903.2',corpus=self.c)['status'],'CORPUS_NOT_AVAILABLE')
        self.assertEqual(k.search('SBC 801 2018 903.2',corpus=self.c,edition='2024')['status'],'REQUESTED_EDITION_MISMATCH')
        self.assertEqual(k.search('Compare SBC 801 2018 and 2024',corpus=self.c)['status'],'EDITION_SELECTION_REQUIRED')
        self.assertEqual(k.requested_edition('SBC 801 references NFPA 13 2019'),(None,None))
    def test_qualified_and_legacy_file_are_not_double_counted(self):
        (self.c/'SBC801.jsonl').write_text(json.dumps(self.row)+'\n')
        self.assertEqual(k.search('sprinkler',corpus=self.c)['pages_searched'],1)
    def test_page_tamper_fails_closed(self):
        self.write({**self.row,'text':self.text+'tamper'})
        with self.assertRaisesRegex(ValueError,'hash mismatch'): k.search('sprinkler',corpus=self.c)
    def test_exact_quote_not_a_fabricated_paraphrase(self):
        self.assertEqual(k.verify_quote(self.row,'Synthetic sprinkler provision.','a'*64)['status'],'EXACT_EXTRACTION_QUOTE_MATCHED')
        self.assertEqual(k.verify_quote(self.row,'Sprinklers are always mandatory.','a'*64)['status'],'QUOTE_NOT_VERIFIED')
        self.assertEqual(k.verify_quote(self.row,'Synthetic sprinkler provision.','b'*64)['status'],'QUOTE_NOT_VERIFIED')
        self.assertEqual(k.verify_quote({**self.row,'text_sha256':None},'Synthetic sprinkler provision.','a'*64)['status'],'QUOTE_NOT_VERIFIED')
    def test_quote_missing_or_malformed_citation_metadata_fails_closed(self):
        for change in ({'source_file':None},{'original_pdf_page':None},{'edition':None},{'source_sha256':None}):
            self.assertEqual(k.verify_quote({**self.row,**change},'Synthetic sprinkler provision.','a'*64)['status'],'QUOTE_NOT_VERIFIED')
    def test_commentary_never_becomes_verified_requirement(self):
        result=k.search('903.2',code='801',corpus=self.c)['results'][0]
        self.assertEqual(result['content_classification'],'MIXED_PROVISION_COMMENTARY_REVIEW_REQUIRED')
        self.assertEqual(result['quotation_status'],'UNVERIFIED_EXTRACTION_CANDIDATE')
        self.assertTrue(result['exception_candidates'])
    def test_arabic_exception_and_figure_retrieval(self):
        self.assertTrue(k.search('استثناء الرشاشات',corpus=self.c)['results'])
        self.assertTrue(k.search('SBC 801 الشكل 904.1',corpus=self.c)['results'])
    def test_cross_reference_exact_edition(self):
        result=k.resolve_cross_references('801','903.2',self.c)
        self.assertEqual(result['results'][0]['reference'],'904.1')
        self.assertEqual(result['results'][0]['status'],'RESOLVED_CANDIDATE')
    def test_sqlite_fts_actual_build_arabic_and_stale_detection(self):
        self.assertEqual(k.build_search_index(self.c)['pages_indexed'],1)
        self.assertEqual(k.fts_search('رشاشات',corpus=self.c)['status'],'RESULTS')
        changed={**self.row,'text':'903.2 Changed synthetic source.'}
        changed['text_sha256']=hashlib.sha256(changed['text'].encode()).hexdigest()
        self.write(changed)
        self.assertEqual(k.fts_search('sprinkler',corpus=self.c)['status'],'INDEX_STALE_REBUILD_REQUIRED')
    def test_fts_query_syntax_is_data(self):
        k.build_search_index(self.c)
        self.assertEqual(k.fts_search('sprinkler OR (malformed: NEAR(',corpus=self.c)['status'],'RESULTS')
    def test_private_index_cannot_escape_corpus(self):
        with self.assertRaisesRegex(ValueError,'must remain'): k.build_search_index(self.c,self.c.parent/'public.sqlite3')

if __name__=='__main__': unittest.main()
