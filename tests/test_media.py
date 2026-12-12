from unittest import TestCase, skipUnless, mock
from importlib.util import find_spec
from tempfile import TemporaryDirectory
from pathlib import Path
from io import BytesIO
import json
from iconcraft.catalog import DATA, Catalog, FAMILIES
from iconcraft.media import raster, paint
from iconcraft.pipeline import render


@skipUnless(find_spec("pptx") and find_spec("resvg_py"), "optional media wheels")
class Media(TestCase):
    def test_128_icons(self):
        from PIL import Image
        for item in Catalog().icons.values():
            img = Image.open(BytesIO(raster(paint(item,"#164D82"),128)))
            self.assertEqual(img.size,(128,128))
            self.assertTrue(img.getbbox(), item.id)

    def test_geometry_and_slide(self):
        from pptx import Presentation
        from PIL import Image, ImageChops
        brief = json.loads((DATA.parent/"examples/brief.json").read_bytes())
        for family in FAMILIES:
            with TemporaryDirectory() as t, mock.patch("socket.socket",side_effect=AssertionError):
                dest = Path(t)/"out"
                render(Catalog(),dict(brief,family=family),dest,True)
                with Image.open(dest/"preview.png") as img:
                    for i in range(4):
                        strip = img.crop((int((32+i*240)*1440/1024),214,
                                          int((272+i*240)*1440/1024),280)).convert("RGB")
                        bounds = ImageChops.difference(strip,Image.new("RGB",strip.size,"white")).getbbox()
                        self.assertTrue(bounds)
                        self.assertGreater(bounds[0],88)
                        self.assertLess(bounds[2],250)
                slide = Presentation(dest/"slides.pptx").slides[0]
                self.assertEqual(sum(s.shape_type==13 for s in slide.shapes),4)
                self.assertEqual(sum(s.has_text_frame for s in slide.shapes),5)
                html = (dest/"wechat.html").read_text("utf8")
                self.assertEqual(html.count("data:image/png;base64,"),4)
                self.assertNotIn("https://",html)
