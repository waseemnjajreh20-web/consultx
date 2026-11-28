import sys, unittest, math, tempfile, json
from pathlib import Path
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import engineering as e
import layout as l

class EngineeringTests(unittest.TestCase):
    def test_sprinkler(self):
        self.assertEqual(e.sprinkler(80,2.25)["flow_lpm"],120)
    def test_demand(self):
        r=e.demand(5,200,500,60)
        self.assertEqual(r["total_flow_lpm"],1500)
        self.assertEqual(r["usable_volume_m3"],90)
    def test_segment_zero_flow(self):
        r=e.segment(100,100,0,120,10,5)
        self.assertEqual(r["friction_head_m"],0)
        self.assertAlmostEqual(r["outlet_pressure_bar"],4.019335)
    def test_segment_reference(self):
        r=e.segment(100,100,600,120,0,5)
        self.assertAlmostEqual(r["friction_head_m"],2.20557,places=4)
        self.assertAlmostEqual(r["velocity_m_s"],1.27323954,places=7)
    def test_equivalent_length(self):
        self.assertAlmostEqual(e.segment(100,100,600,120,equivalent_length_m=100)["friction_head_m"],2*e.segment(100,100,600,120)["friction_head_m"])
    def test_invalid_inputs(self):
        for invalid in (0,-1,float("nan"),float("inf"),True,"80"):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError): e.sprinkler(invalid,2)
    def test_negative_pressure(self):
        self.assertLess(e.segment(100,25,600,120,0,1)["outlet_pressure_bar"],0)
    def tree_fixture(self):
        nodes=[dict(id="a",elevation_m=0,demand_lpm=0),dict(id="b",elevation_m=2,demand_lpm=100),dict(id="c",elevation_m=2,demand_lpm=200)]
        pipes=[{"from":"a","to":"b","length_m":20,"inside_diameter_mm":100,"hazen_williams_c":120},{"from":"b","to":"c","length_m":20,"inside_diameter_mm":100,"hazen_williams_c":120}]
        return nodes,pipes
    def test_tree_continuity(self):
        n,p=self.tree_fixture()
        r=e.tree("a",5,n,p)
        self.assertEqual(r["source_flow_lpm"],300)
        self.assertEqual([x["flow_lpm"] for x in r["pipes"]],[300,200])
        self.assertGreater(r["nodes"][1]["pressure_bar"],r["nodes"][2]["pressure_bar"])
    def test_tree_pressure(self):
        n,p=self.tree_fixture()
        r=e.tree("a",5,n,p)
        b=e.segment(20,100,300,120,2,5)["outlet_pressure_bar"]
        c=e.segment(20,100,200,120,0,b)["outlet_pressure_bar"]
        self.assertAlmostEqual(r["nodes"][2]["pressure_bar"],c)
    def test_tree_reject_cycle(self):
        n,p=self.tree_fixture();p[0]["from"]="c"
        with self.assertRaises(ValueError):e.tree("a",5,n,p)
    def test_tree_reject_duplicate(self):
        n,p=self.tree_fixture();n[2]["id"]="b"
        with self.assertRaises(ValueError):e.tree("a",5,n,p)
class LayoutTests(unittest.TestCase):
    def fixture(self):
        return dict(width_m=20,depth_m=12,height_m=6,walls=[[[10,0],[10,4]]],pipes=[[[1,6,5.5],[19,6,5.5]]],sprinklers=[[5,6,5.5],[10,6,5.5]])
    def test_svg(self):
        tree=ET.fromstring(l.svg(l.model(self.fixture())))
        self.assertTrue(tree.tag.endswith("svg"))
        self.assertEqual(len(tree.findall("{http://www.w3.org/2000/svg}circle")),2)
    def test_dxf(self):
        t=l.dxf(l.model(self.fixture()))
        self.assertIn("$INSUNITS\n70\n6",t)
        self.assertTrue(t.endswith("0\nEOF\n"))
        self.assertEqual(t.count("\nCIRCLE\n"),2)
    def test_html(self):
        t=l.html(l.model(self.fixture()))
        self.assertNotIn("__MODEL__",t)
        self.assertIn("Export PNG",t)
        self.assertIn("ENGINEER_REVIEW_REQUIRED",t)
        self.assertNotIn("https://",t)
    def test_bad_geometry(self):
        d=self.fixture();d["sprinklers"]=[[100,0,0]]
        with self.assertRaises(ValueError):l.model(d)
    def test_zero_segment(self):
        d=self.fixture();d["pipes"]=[[[1,1,1],[1,1,1]]]
        with self.assertRaises(ValueError):l.model(d)
    def test_export(self):
        with tempfile.TemporaryDirectory() as td:
            l.export(self.fixture(),td)
            self.assertEqual({p.name for p in Path(td).iterdir()},{"layout.svg","layout.dxf","viewer.html","model.json"})
            self.assertEqual(json.loads((Path(td)/"model.json").read_text())["width_m"],20)
if __name__=="__main__":unittest.main()
