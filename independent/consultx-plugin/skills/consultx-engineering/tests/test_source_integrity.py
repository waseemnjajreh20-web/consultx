"""Synthetic, copyright-free PDF fixtures for source provenance and integrity."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import import_pdfs as sbc
import import_nfpa as nfpa
try:
    import fitz
except ImportError:
    fitz=None

@unittest.skipUnless(fitz is not None, 'PyMuPDF required for PDF source acceptance')
class SourceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.src=self.root/'sources';self.src.mkdir()
        self.out=self.root/'corpus'
    def tearDown(self):
        self.temp.cleanup()
    def pdf(self,name,pages=2):
        p=self.src/name
        with fitz.open() as doc:
            for i in range(pages):
                page=doc.new_page()
                page.insert_text((72,72),f'Synthetic fixture source page {i+1}. Not code text.')
            doc.save(p)
        return p
    def test_source_hash_and_page_coverage(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        audit=sbc.build(self.src,self.out)
        result=sbc.audit_sources(audit,self.src,self.out)
        self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['validated_sources'],1)
        self.assertEqual(result['results'][0]['indexed_page_count'],2)
    def test_source_hash_mismatch_fails(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        audit=sbc.build(self.src,self.out)
        audit[0]['sha256']='0'*64
        result=sbc.audit_sources(audit,self.src,self.out)
        self.assertIn('SOURCE_HASH_MISMATCH',result['results'][0]['errors'])
    def test_corrupt_page_text_fails(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        audit=sbc.build(self.src,self.out)
        p=self.out/audit[0]['corpus_file']
        rows=[json.loads(l) for l in p.read_text().splitlines()]
        rows[0]['text']='Tampered content'
        p.write_text('\n'.join(json.dumps(r) for r in rows)+'\n')
        result=sbc.audit_sources(audit,self.src,self.out)
        self.assertIn('PAGE_TEXT_HASH_MISMATCH',result['results'][0]['errors'])
    def test_consistent_fabricated_text_hash_still_fails_source_recheck(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        audit=sbc.build(self.src,self.out)
        p=self.out/audit[0]['corpus_file']
        rows=[json.loads(l) for l in p.read_text().splitlines()]
        rows[0]['text']='Fabricated quotation with a consistent hash'
        rows[0]['text_sha256']=sbc.text_digest(rows[0]['text'])
        p.write_text('\n'.join(json.dumps(r) for r in rows)+'\n')
        self.assertIn('SOURCE_TEXT_MISMATCH',sbc.audit_sources(audit,self.src,self.out)['results'][0]['errors'])
    def test_duplicate_or_missing_index_page_fails(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        audit=sbc.build(self.src,self.out)
        p=self.out/audit[0]['corpus_file']
        rows=p.read_text().splitlines()
        p.write_text(rows[0]+'\n'+rows[0]+'\n')
        self.assertIn('CORPUS_PAGE_COVERAGE_MISMATCH',sbc.audit_sources(audit,self.src,self.out)['results'][0]['errors'])
    def test_missing_private_documents_never_pass(self):
        register=Path(__file__).resolve().parents[1]/'references/source-audit.json'
        result=sbc.audit_sources(register,self.src,self.out)
        self.assertEqual(result['declared_sources'],23)
        self.assertEqual(result['validated_sources'],0)
        self.assertEqual(result['status'],'INCOMPLETE')
        self.assertTrue(all(r['status']=='SOURCE_NOT_AVAILABLE' for r in result['results']))
    def test_multiple_sbc_editions_preserved(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        self.pdf('SBC 801 2018 - fixture.pdf',1)
        audit=sbc.build(self.src,self.out)
        self.assertEqual({r['edition'] for r in audit},{'2018','2024'})
        self.assertTrue((self.out/'SBC801-2018.jsonl').is_file())
        self.assertTrue((self.out/'SBC801-2024.jsonl').is_file())
        self.assertEqual(sbc.audit_sources(audit,self.src,self.out)['status'],'PASS')
    def test_ambiguous_edition_rejected(self):
        self.pdf('SBC 801 2018-2024 - fixture.pdf')
        with self.assertRaisesRegex(ValueError,'Ambiguous edition'):
            sbc.build(self.src,self.out)
    def test_filename_requires_explicit_sbc_edition(self):
        self.pdf('SBC 801 - fixture.pdf')
        with self.assertRaisesRegex(ValueError,'Explicit source edition'):
            sbc.build(self.src,self.out)
    def test_legacy_split_page_ranges_are_not_editions(self):
        self.pdf("SBC 801-CC-2024-2001-2002.pdf")
        audit=sbc.build(self.src,self.out)
        self.assertEqual(audit[0]["edition"],"2024")
        self.assertEqual(audit[0]["gap_before"],(1,2000))
        self.assertEqual(sbc.audit_sources(audit,self.src,self.out)["status"],"PASS")
    def test_sbc_labels_edition_specific(self):
        self.assertEqual(sbc.page_label('801','SBC 801-CC-2018\n42\n','2018'),42)
        self.assertIsNone(sbc.page_label('801','SBC 801-CC-2018\n42\n','2024'))
    def test_nfpa_import_provenance_and_edition_isolation(self):
        self.pdf('NFPA 13 _2019_.pdf')
        self.pdf('NFPA 13-2022.pdf',1)
        audit=nfpa.build(self.src,self.out)
        self.assertEqual({r['edition'] for r in audit},{2019,2022})
        self.assertEqual(sbc.audit_sources(audit,self.src,self.out)['status'],'PASS')
        for entry in audit:
            rows=[json.loads(l) for l in (self.out/f"NFPA13-{entry['edition']}.jsonl").read_text().splitlines()]
            self.assertEqual(rows[0]['source_sha256'],entry['sha256'])
            self.assertEqual(rows[0]['text_sha256'],sbc.text_digest(rows[0]['text']))
    def test_extra_undeclared_corpus_source_rejected(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        audit=sbc.build(self.src,self.out)
        p=self.out/audit[0]['corpus_file']
        row=json.loads(p.read_text().splitlines()[0])
        row['source_file']='Undeclared NFPA source.pdf'
        with p.open('a') as stream:stream.write(json.dumps(row)+'\n')
        result=sbc.audit_sources(audit,self.src,self.out)
        self.assertEqual(result['status'],'FAIL')
        self.assertIn('UNDECLARED_OR_MISPLACED_CORPUS_SOURCE',result['results'][0]['errors'])
    def test_declared_source_in_other_corpus_still_rejected(self):
        self.pdf('SBC 801 2024 - fixture.pdf')
        self.pdf('NFPA 13 _2019_.pdf')
        audit=sbc.build(self.src,self.out)+nfpa.build(self.src,self.out)
        source=self.out/'NFPA13-2019.jsonl'
        foreign=json.loads(source.read_text().splitlines()[0])
        target=self.out/'SBC801-2024.jsonl'
        with target.open('a') as stream:stream.write(json.dumps(foreign)+'\n')
        result=sbc.audit_sources(audit,self.src,self.out)
        self.assertEqual(result['status'],'FAIL')
        self.assertIn('UNDECLARED_OR_MISPLACED_CORPUS_SOURCE',result['results'][0]['errors'])
    def test_declared_split_sources_share_same_family_corpus(self):
        self.pdf('SBC 801-CC-2024-1-2.pdf')
        self.pdf('SBC 801-CC-2024-3-4.pdf')
        audit=sbc.build(self.src,self.out)
        self.assertEqual(len(audit),2)
        self.assertEqual(sbc.audit_sources(audit,self.src,self.out)['status'],'PASS')
    def test_register_path_traversal_rejected(self):
        result=sbc.audit_sources([{'file':'../secret.pdf','edition':'2024'}],self.src,self.out)
        self.assertEqual(result['results'][0]['status'],'UNSAFE_SOURCE_PATH')

if __name__=='__main__':
    unittest.main()
