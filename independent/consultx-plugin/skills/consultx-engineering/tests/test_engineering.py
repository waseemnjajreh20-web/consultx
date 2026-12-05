import sys, unittest, math, tempfile, json
from importlib.util import find_spec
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
@unittest.skipUnless(find_spec("wntr"), "optional WNTR unavailable")
class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.nodes = [
            dict(id="supply", elevation_m=10, demand_lpm=25),
            dict(id="outlet", elevation_m=15, demand_lpm=600),
        ]
        self.pipe = {"from": "supply", "to": "outlet", "length_m": 100,
                     "inside_diameter_mm": 100, "hazen_williams_c": 120}

    def test_parallel_paths_match_independent_equal_head_solution(self):
        reversed_pipe = {**self.pipe, "from": "outlet", "to": "supply", "length_m": 200}
        result = e.network("supply", 5, self.nodes, [self.pipe, reversed_pipe])
        first = 600 / (1 + 2 ** (-1 / 1.852))
        self.assertAlmostEqual(result["pipes"][0]["flow_lpm"], first, delta=0.05)
        self.assertAlmostEqual(result["pipes"][1]["flow_lpm"], first - 600, delta=0.05)
        self.assertAlmostEqual(result["source_flow_lpm"], 625, delta=0.05)
        expected = e.segment(100, 100, first, 120, 5, 5)["outlet_pressure_bar"]
        self.assertAlmostEqual(result["nodes"][1]["pressure_bar"], expected, delta=0.003)
        self.assertEqual(result["approval"], "NOT_APPROVED")

    def test_branch_flows_and_outlet_pressure_match_tree(self):
        nodes, pipes = EngineeringTests().tree_fixture()
        epanet = e.network("a", 5, nodes, pipes)
        tree = e.tree("a", 5, nodes, pipes)
        for actual, expected in zip(epanet["pipes"], tree["pipes"], strict=True):
            self.assertAlmostEqual(actual["flow_lpm"], expected["flow_lpm"], delta=0.05)
        for actual, expected in zip(epanet["nodes"], tree["nodes"], strict=True):
            self.assertAlmostEqual(actual["pressure_bar"], expected["pressure_bar"], delta=0.003)

    def test_three_junction_ring_preserves_flow_on_series_path(self):
        nodes = self.nodes + [dict(id="mid", elevation_m=12, demand_lpm=0)]
        pipes = [self.pipe, {**self.pipe, "to": "mid"}, {**self.pipe, "from": "mid"}]
        result = e.network("supply", 5, nodes, pipes)
        direct = 600 / (1 + 2 ** (-1 / 1.852))
        for edge, expected in zip(result["pipes"], (direct, 600 - direct, 600 - direct), strict=True):
            self.assertAlmostEqual(edge["flow_lpm"], expected, delta=0.05)

    def test_negative_pressure_is_flagged(self):
        result = e.network("supply", 0.1, self.nodes, [self.pipe])
        self.assertLess(result["nodes"][1]["pressure_bar"], 0)
        self.assertTrue(any("Negative calculated pressure" in warning for warning in result["warnings"]))

    def test_zero_demand_returns_static_head(self):
        nodes = [{**node, "demand_lpm": 0} for node in self.nodes]
        result = e.network("supply", 5, nodes, [self.pipe])
        self.assertAlmostEqual(result["pipes"][0]["flow_lpm"], 0, delta=0.05)
        self.assertAlmostEqual(result["nodes"][1]["pressure_bar"], 5 - 5 * e.BAR_PER_M, delta=0.003)

    def test_disconnected_network_is_rejected(self):
        nodes = self.nodes + [dict(id="isolated", elevation_m=0, demand_lpm=100)]
        with self.assertRaisesRegex(ValueError, "Disconnected"):
            e.network("supply", 5, nodes, [self.pipe, self.pipe])

    def test_partial_delivery_matches_pressure_curve_and_head_loss(self):
        self.nodes[0]["demand_lpm"] = 0
        thresholds = dict(minimum_pressure_bar=0.2, full_demand_pressure_bar=1.2)
        # Half the requested flow needs one quarter of the pressure interval.
        expected_outlet = 0.45
        loss = e.segment(100, 100, 300, 120, 5, 5)
        inlet = expected_outlet + loss["friction_loss_bar"] + loss["elevation_loss_bar"]
        result = e.network("supply", inlet, self.nodes, [self.pipe], pressure_demand=thresholds)
        outlet = result["nodes"][1]
        self.assertAlmostEqual(outlet["pressure_bar"], expected_outlet, delta=0.003)
        self.assertAlmostEqual(outlet["delivered_lpm"], 300, delta=0.3)
        self.assertAlmostEqual(outlet["shortfall_lpm"], 300, delta=0.3)
        self.assertAlmostEqual(result["source_flow_lpm"], outlet["delivered_lpm"], delta=0.05)
        self.assertTrue(any("falls short" in warning for warning in result["warnings"]))

    def test_full_and_zero_delivery(self):
        self.nodes[0]["demand_lpm"] = 0
        thresholds = dict(minimum_pressure_bar=0.2, full_demand_pressure_bar=1.2)
        for inlet, expected in [(5, 600), (0.6, 0)]:
            with self.subTest(inlet=inlet):
                result = e.network("supply", inlet, self.nodes, [self.pipe], pressure_demand=thresholds)
                self.assertAlmostEqual(result["nodes"][1]["delivered_lpm"], expected, delta=0.05)

    def test_invalid_thresholds_and_source_demand_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Full demand pressure"):
            e.network("supply", 5, self.nodes, [self.pipe],
                      pressure_demand=dict(minimum_pressure_bar=0.3, full_demand_pressure_bar=0.2))
        with self.assertRaisesRegex(ValueError, "zero demand"):
            e.network("supply", 5, self.nodes, [self.pipe],
                      pressure_demand=dict(minimum_pressure_bar=0.2, full_demand_pressure_bar=1.2))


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
