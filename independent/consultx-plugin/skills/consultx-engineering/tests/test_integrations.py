"""Acceptance checks on synthetic geometry, text and hydraulic fixtures only."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import integrations as i
import layout

FIXTURE=dict(width_m=20,depth_m=12,height_m=6,walls=[[[10,0],[10,4]]],
             pipes=[[[1,6,5.5],[19,6,5.5]],[[5,5,1],[5,5,5]]],sprinklers=[[5,6,5.5]])

class CapabilityTests(unittest.TestCase):
    def test_sqlite_fts5_executes(self):
        self.assertEqual(i.capabilities()['sqlite-fts5']['acceptance'],'EXECUTED_SMOKE_TEST')
    def test_reports_optional_dependencies_honestly(self):
        c=i.capabilities()
        self.assertEqual(c['ifcopenshell']['acceptance'],'NOT_TESTED_BY_DISCOVERY')
        for binary in ('fds','smokeview','cfast'):
            self.assertEqual(c[binary]['status'],'AVAILABLE' if shutil.which(binary) else 'UNAVAILABLE')

@unittest.skipUnless(importlib.util.find_spec('wntr'),'optional WNTR unavailable')
class HydraulicAcceptance(unittest.TestCase):
    def fixture(self):
        return [dict(id='R',head_m=50),dict(id='J',elevation_m=2,demand_lpm=600)], [dict(id='P',**{'from':'R','to':'J'},length_m=100,inside_diameter_mm=100,hazen_williams_c=120)]
    def test_epanet_single_pipe_independent_si_benchmark(self):
        # EPANET uses 4.727, Q in ft³/s and D in feet, exponent 4.871.
        # Independent conversion gives 10.66682948893 in SI and 2.209997m.
        # Core preliminary formula rounds D exponent to 4.87 (2.20557m).
        nodes,pipes=self.fixture();r=i.hydraulic_network(nodes,pipes)
        self.assertAlmostEqual(r['flow_lpm']['P'],600,delta=.001)
        self.assertAlmostEqual(r['pressure_m']['J'],50-2-2.209997,delta=.0001)
        self.assertLess(abs(r['continuity_residual_lpm']['J']),.001)
        self.assertEqual(r['approval'],'ENGINEER_REVIEW_REQUIRED')
    def test_symmetric_loop_and_continuity(self):
        nodes=[dict(id='R',head_m=50),dict(id='A',elevation_m=0,demand_lpm=0),dict(id='B',elevation_m=0,demand_lpm=0),dict(id='J',elevation_m=0,demand_lpm=600)]
        pipes=[dict(id=str(k),**{'from':a,'to':b},length_m=100,inside_diameter_mm=100,hazen_williams_c=120) for k,(a,b) in enumerate([('R','A'),('A','J'),('R','B'),('B','J')])]
        r=i.hydraulic_network(nodes,pipes)
        for flow in r['flow_lpm'].values():self.assertAlmostEqual(flow,300,delta=.002)
        self.assertLess(max(abs(v) for v in r['continuity_residual_lpm'].values()),.001)
    def test_reject_injection_nonfinite_disconnected(self):
        for bad in ('x; RUN','R\n[END]',True):
            n,p=self.fixture();n[0]['id']=bad
            with self.assertRaises(ValueError):i.hydraulic_network(n,p)
        n,p=self.fixture();p[0]['length_m']=float('nan')
        with self.assertRaises(ValueError):i.hydraulic_network(n,p)
        n,p=self.fixture();n.append(dict(id='D',elevation_m=0,demand_lpm=1))
        with self.assertRaises(ValueError):i.hydraulic_network(n,p)
    def test_negative_pressure_is_flagged(self):
        n,p=self.fixture();p[0]['inside_diameter_mm']=25
        r=i.hydraulic_network(n,p)
        self.assertLess(r['pressure_m']['J'],0)
        self.assertTrue(any('infeasible' in w for w in r['warnings']))

class ExportAcceptance(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('ezdxf'),'optional ezdxf unavailable')
    def test_dxf_independent_parser_units_entities(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'drawing.dxf';path.write_text(layout.dxf(layout.model(FIXTURE)))
            result=i.inspect_dxf(path)
            self.assertEqual(result['counts']['LINE'],7)
            self.assertEqual(result['counts']['CIRCLE'],1)
            self.assertEqual(result['audit_errors'],0)
    @unittest.skipUnless(importlib.util.find_spec('ifcopenshell'),'optional IfcOpenShell unavailable')
    def test_ifc_roundtrip_units_placement_geometry(self):
        import ifcopenshell
        import ifcopenshell.geom
        import ifcopenshell.util.placement
        import ifcopenshell.util.unit
        import ifcopenshell.util.element
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'draft.ifc';r=i.export_ifc(FIXTURE,path)
            self.assertEqual(r['proxies'],2)
            f=ifcopenshell.open(str(path));self.assertEqual(f.schema,'IFC4')
            self.assertEqual(ifcopenshell.util.unit.calculate_unit_scale(f),1)
            objects=f.by_type('IfcBuildingElementProxy');self.assertEqual(len(objects),2)
            self.assertEqual(ifcopenshell.util.element.get_psets(objects[0])['ConsultXStatus']['Approval'],'ENGINEER_REVIEW_REQUIRED')
            matrix=ifcopenshell.util.placement.get_local_placement(objects[0].ObjectPlacement)
            self.assertEqual(list(matrix[:3,3]),[1,6,5.5])
            settings=ifcopenshell.geom.settings()
            for obj in objects:
                shape=ifcopenshell.geom.create_shape(settings,obj)
                self.assertGreater(len(shape.geometry.verts),0)
            self.assertEqual(len(f.by_type('IfcBuildingStorey')),1)
    @unittest.skipUnless(importlib.util.find_spec('trimesh'),'optional Trimesh unavailable')
    def test_glb_roundtrip_extents_and_units(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'draft.glb';r=i.export_glb(FIXTURE,path)
            self.assertEqual(path.read_bytes()[:4],b'glTF')
            self.assertEqual(r['geometry_count'],3)
            for actual,expected in zip(r['bounds'][1],[20,12,6]):self.assertAlmostEqual(actual,expected,places=4)
            self.assertEqual(r['units'],'m')
    @unittest.skipUnless(importlib.util.find_spec('shapely'),'optional Shapely unavailable')
    def test_shapely_explicit_plan(self):
        r=i.plan_geometry(FIXTURE)
        self.assertEqual(r['floor_area_m2'],240)
        self.assertEqual(r['interior_wall_length_m'],4)

class DocumentAcceptance(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('fitz'),'optional PyMuPDF unavailable')
    def test_pdf_page_and_text_roundtrip(self):
        import fitz
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'synthetic.pdf';doc=fitz.open();page=doc.new_page();page.insert_text((72,72),'CONSULTX SYNTHETIC 12345');doc.save(path);doc.close()
            r=i.extract_pdf(path);self.assertEqual(r['page_count'],1)
            self.assertIn('SYNTHETIC 12345',r['pages'][0]['text'])
            with self.assertRaises(ValueError):i.extract_pdf(path,max_pages=0)
    @unittest.skipUnless(shutil.which('tesseract'),'Tesseract unavailable')
    def test_actual_ocr_synthetic_image(self):
        from PIL import Image,ImageDraw,ImageFont
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'synthetic.png';image=Image.new('RGB',(1100,140),'white')
            font=ImageFont.truetype('DejaVuSans.ttf',48);ImageDraw.Draw(image).text((25,35),'CONSULTX TEST 12345',font=font,fill='black');image.save(path)
            r=i.ocr_image(path);self.assertIn('CONSULTX TEST 12345',r['text'])
            with self.assertRaises(ValueError):i.ocr_image(path,language='eng;cat /etc/passwd')


@unittest.skipUnless(shutil.which('node'),'Node unavailable for Three.js acceptance')
class ThreeAcceptance(unittest.TestCase):
    def test_real_threejs_objectloader_roundtrip(self):
        proc=subprocess.run(['node',str(Path(__file__).with_name('test_threejs.cjs'))],
                            input=json.dumps(i.threejs_scene(FIXTURE)),text=True,capture_output=True,check=True)
        r=json.loads(proc.stdout)
        self.assertEqual(r['max'],[20,12,6]);self.assertEqual(r['units'],'m')
    def test_self_contained_html_and_numeric_validation(self):
        text=i.threejs_html(FIXTURE)
        self.assertIn('new THREE.ObjectLoader()',text)
        self.assertIn('WebGL unavailable',text)
        self.assertNotIn('<script src=',text)
        with self.assertRaises(ValueError):i.threejs_scene(dict(FIXTURE,width_m=float('inf')))

if __name__=='__main__':unittest.main()
