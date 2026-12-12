import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from importlib.util import find_spec
from xml.etree import ElementTree as ET
from iconcraft.art import RECIPES, compose, inspect_image, panel
from iconcraft.catalog import Catalog, Problem
from iconcraft.review import compare, AXES


class Studio(TestCase):
    def setUp(self):
        self.cat = Catalog()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_layouts(self):
        for concept, terms in RECIPES.items():
            for family in ("outline", "duotone"):
                for shape in ("plain","circle","rounded"):
                    svg, ids = compose(self.cat,concept,family,"#111111","#005588",2,shape)
                    ET.fromstring(svg)
                    self.assertEqual(len(ids),len(terms))
                    self.assertIn("#005588",svg)
                    self.assertIn("#111111",svg)

    def test_reject(self):
        for color in ("red", "url(x)", "#123"):
            with self.assertRaises(Problem):
                compose(self.cat,"运输","outline",color,"#444444",2,"plain")
        with self.assertRaises(Problem):
            compose(self.cat,"运输","duotone","#111111","#222222",1.5,"plain")

    @skipUnless(find_spec("PIL"),"optional image reader")
    def test_reference(self):
        from PIL import Image
        im = Image.new("RGB",(100,100),"white")
        im.paste("#193C61",(10,10,30,30))
        p = self.root/"shot.png"
        im.save(p)
        d = inspect_image(p,(0,0,50,50))
        self.assertAlmostEqual(d["coverage"],.16)
        self.assertEqual(d["white_canvas_colors"][0],"#193C61")
        with self.assertRaises(Problem):
            inspect_image(p,(0,0,101,50))

    def test_panel(self):
        paths = []
        for i in range(2):
            out = self.root/str(i)
            paths.append(out)
            compare(self.cat,dict(schema_version=1,concepts=["运输"]),"mobile",out)
            p = out/"review.json"
            d = json.loads(p.read_bytes())
            d.update(reviewer="fixture"+str(i), observations=dict(A="a",B="b"),
                     ratings={k:dict.fromkeys(AXES,v) for k,v in zip("AB",(4,3))})
            p.write_text(json.dumps(d))
        self.assertEqual(panel(paths)["status"],"CONSENSUS")
        d["ratings"]["B"]=dict.fromkeys(AXES,5)
        p.write_text(json.dumps(d))
        self.assertEqual(panel(paths)["status"],"REVIEW")
        with self.assertRaises(Problem):
            panel(paths[:1]*2)
