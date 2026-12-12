"""Rebuild the four review boards with the production SVG renderer."""
import sys
from pathlib import Path
from io import BytesIO
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from iconcraft.art import compose
from iconcraft.catalog import Catalog
from iconcraft.styles.icon_renderer import Canvas,text,rect
from iconcraft.styles.presets import STYLES,ICONS,BOXES
from iconcraft.components.textbox import textbox
from iconcraft.layouts.composer import layout
from iconcraft.media import raster

OUT=ROOT/"build/gate_m2"
cat=Catalog()


def board(name,rows):
    width=1920
    imgs=[Image.open(BytesIO(raster(svg,width))).convert("RGB") for svg in rows]
    result=Image.new("RGB",(width,sum(im.height for im in imgs)))
    y=0
    for im in imgs:
        result.paste(im,(0,y))
        y+=im.height
    result.save(OUT/(name+".png"))


def matrix():
    c=Canvas(cat,STYLES[0])
    body=text(40,59,"图标风格对照",28,c.ink,700)
    for i,title in enumerate("极简线性 渐变描边 柔彩双色 渐变徽章 玻璃胶囊 浅色底板 贴纸轮廓 杂志墨印".split()):
        body+=text(263+i*141,58,title,19,c.ink,600)
    rows=[c.finish(1380,92,body)]
    for style in STYLES:
        c=Canvas(cat,style)
        body=text(40,58,style,21,c.ink,700)+text(40,84,c.palette,15,c.ink)
        for i,k in enumerate(ICONS):
            body+=c.icon("duotone/truck" if i==2 else "lucide/truck",261+i*141,22,80,k,3)
        rows.append(c.finish(1380,124,body))
    board("01_style_matrix",rows)


def boxes():
    rows=[]
    for i,(title,copy,icon,pal) in enumerate([
        ("从一条曲线读懂用电高峰","把一天的电量按小时展开，傍晚的第二个高峰就显现出来了。","chart-line","royal"),
        ("先看负荷，再看电量","负荷反映某一时刻用了多大的功率，电量记录一段时间内用了多少电。","search","glacier"),
        ("虚拟电厂如何响应调度","平台把分散的储能设备、充电桩和可调负荷组织起来，统一响应电网指令。","layers","midnight-violet"),
        ("核对数据口径","比较两条曲线之前，先确认采样间隔和统计范围一致。","target","terracotta"),
        ("留白也在传递信息","把相邻的数据点稍稍拉开，读者才看得见趋势转折的地方。","sparkles","terracotta"),
        ("一天的用电节奏","逐小时对照发电与用电曲线，找到错峰空间。","compass","warm-amber")]):
        c=Canvas(cat,STYLES[0],pal)
        item=dict(label=title,description=copy,icon="lucide/"+icon,metric="24 h" if i==5 else "")
        rows.append(c.finish(1024,224,textbox(c,item,BOXES[i],32,16,960)))
    board("02_gradient_textboxes",rows)


def layouts():
    items=[dict(label=a,description=b,icon="lucide/"+d) for a,b,d in [
        ("定义图标的任务","先明确读者要看懂的动作，再决定画面中该保留哪些细节。","compass"),
        ("检索候选","从业务词出发，寻找熟悉的视觉隐喻。","search"),
        ("统一线宽","用最终尺寸校正主图与辅图。","layers"),
        ("检查对比","在浅底、深底分别核对可读性。","target"),
        ("缩小预览","回到实际阅读尺寸检查细节。","sparkles")]]
    rows=[]
    for i,(title,kind,content) in enumerate([
        ("一枚图标的五次判断","bento",items),
        ("从筛选到交付","process-flow",items[1:]),
        ("两种线宽策略","split-compare",[dict(label="固定源文件线宽",description="图标缩小，线条也随之变细。"),dict(label="按显示尺寸校正",description="主图与辅图保持相同的视觉粗细。")]),
        ("离线素材与设计选项","kpi-strip",[dict(metric=m,label=l,icon=t["icon"]) for m,l,t in zip([str(len(cat.assets)),"08","06"],["本地图标","主题预设","版式选择"],items)])]):
        c=Canvas(cat,STYLES[[0,1,2,3][i]])
        rows.append(c.finish(*layout(c,dict(title=title,layout=kind,items=content,card_elevation=i==0,header=["number","icon","rules","folio"][i]))))
    board("03_layouts_bento_vs_flow",rows)


def before_after():
    c=Canvas(cat,STYLES[0])
    body=text(42,65,"着色与线宽校正",33,c.ink,700)
    for i,(version,note) in enumerate([("v0.3","首条路径着色，描边随尺寸缩放"),("M2","保留完整轮廓，主辅图等线宽")]):
        x=272+i*436
        body+=rect(x-34,105,407,570,"#FFFFFF",22)+text(x,159,version,26,c.ink,700)+text(x,194,note,19,c.ink)
        for j,(q,file) in enumerate([("货车","truck"),("数字档案治理","archive")]):
            y=224+j*225
            if not i:
                body+=text(42,y+102,q,24,c.ink,600)
                svg=(ROOT/"examples/baseline"/(file+".svg")).read_text("utf8")
            else:
                svg=compose(cat,file if j==0 else q,"outline","#193C61","#B14726",2,"plain")[0]
            body+=f'<g transform="translate({x+72} {y}) scale(1.2)">'+svg.split(">",1)[1].split("</svg>")[0]+"</g>"
    board("04_before_after_truck_and_archive",[c.finish(1120,720,body)])


if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    matrix()
    boxes()
    layouts()
    before_after()
    (OUT/"ATTRIBUTION.md").write_text("\n\n".join(cat.notices.values()),encoding="utf8")
