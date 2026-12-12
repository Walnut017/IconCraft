import itertools
import re
import unittest
from xml.etree import ElementTree as ET

from iconcraft.catalog import Catalog
from iconcraft.components.textbox import textbox
from iconcraft.layouts.composer import layout
from iconcraft.styles.geometry import normalize_stroke_width
from iconcraft.styles.icon_renderer import Canvas
from iconcraft.styles.presets import STYLES, ICONS, BOXES, LAYOUTS
from iconcraft.studio import TOPOLOGIES
from iconcraft.tokens.color import contrast_ratio
from iconcraft.tokens.gradients import min_gradient_contrast
from iconcraft.tokens.palettes import PALETTES, ramp


class DesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog()

    def test_matrix(self):
        count = 0
        for style, icon, variant, kind in itertools.product(STYLES, ICONS, BOXES, LAYOUTS):
            c = Canvas(self.cat, style)
            item = dict(label="负荷监测", description="逐小时对照", icon="lucide/target")
            items = [dict(item,metric="24") if kind=="kpi-strip" else item]*2
            w,h,body = layout(c,dict(title="能量管理",layout=kind,items=items,icon_style=icon))
            body += textbox(c,item,variant,36,h,w-72,192,icon)
            root = ET.fromstring(c.finish(w,h+224,body))
            ids = [node.get("id") for node in root.iter() if "id" in node.attrib]
            self.assertEqual(len(ids),len(set(ids)))
            words = "".join(root.itertext())
            self.assertEqual(words.count("负荷监测"),3)
            self.assertEqual(words.count("逐小时对照"),1 if kind=="floating-kit" else 3)
            self.assertNotIn("…",words)
            self.assertGreaterEqual(contrast_ratio(c.bg,c.ink),4.5)
            count += 1
        self.assertEqual(count,2304)

    def test_gradient_and_weight(self):
        for pal in PALETTES:
            for white in (True,False):
                self.assertGreaterEqual(min_gradient_contrast(*ramp(pal,white)),4.5)
        for size in (17,36,46,92,120):
            svg = normalize_stroke_width(self.cat.assets["outline/truck"].svg,24,size)
            weight = float(re.search('stroke-width="([0-9.]+)"',svg)[1])
            self.assertAlmostEqual(weight*size/24,2,delta=.099)

    def test_topologies(self):
        for kind,n in itertools.product(TOPOLOGIES,(2,3,4)):
            c = Canvas(self.cat,STYLES[0])
            c.finish(160,160,c.combine(["lucide/rocket"]*n,kind))

    def test_overflow(self):
        c = Canvas(self.cat,STYLES[0])
        with self.assertRaises(ValueError):
            textbox(c,dict(label="标题"*80),BOXES[0],0,0,500)
