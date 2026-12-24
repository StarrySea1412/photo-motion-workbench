import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from PIL import Image
import pypdf,io
for name,f in [('Text','msyh.ttc'),('Heavy','msyhbd.ttc'),('Display','STSONG.TTF'),('Num','georgia.ttf')]:
    metrics.registerFont(TTFont(name,str(FONT/f),subfontIndex=0))
w,h=A4
c=canvas.Canvas(str(PAPER),pagesize=A4,pageCompression=1,invariant=1)
c.setTitle('微动工坊 | 商品短片项目简报');c.setAuthor('微动工坊');c.setSubject('从商品照片到手持短片')
green='#194c3c';ink='#1d352c';gray='#526358';line='#cdd3c8';brown='#974725';cream='#faf9f5'
def rect(x,y,a,b,fill):
    c.setFillColor(HexColor(fill));c.rect(x,h-y-b,a,b,stroke=0,fill=1)
def put(x,y,t,size=10,face='Text',col=ink,right=False,maxw=None):
    length=metrics.stringWidth(t,face,size)
    if maxw is not None:assert length<=maxw,(t,round(length,1),maxw)
    assert x+length<=w if not right else x-length>=0
    c.setFillColor(HexColor(col));c.setFont(face,size)
    (c.drawRightString if right else c.drawString)(x,h-y,t)
def rule(y,x=35,xx=w-35):
    c.setLineWidth(.6);c.setStrokeColor(HexColor(line));c.line(x,h-y,xx,h-y)
def pic(src,x,y,ww,hh):
    if isinstance(src,Path):src=Image.open(src).convert('RGB')
    buf=io.BytesIO();src.thumbnail((round(ww*4.2),round(hh*4.2)),Image.Resampling.LANCZOS);src.save(buf,format='JPEG',quality=94,optimize=True);buf.seek(0)
    c.drawImage(ImageReader(buf),x,h-y-hh,width=ww,height=hh)
def para(y,rows,x=35,sz=10.5,le=18,col=gray,mx=526):
    for i,r in enumerate(rows):put(x,y+i*le,r,sz,col=col,maxw=mx)
rect(0,0,w,h,cream)
put(35,36,'微动工坊',13,'Heavy',green)
put(w-35,36,'项目简报     /     2026.12',9.5,'Text',gray,True);rule(50)
put(34,93,'从商品照片到手持短片',30,'Display',ink)
para(119,['把佩戴图和动作分开准备，让相近构图的商品共用一段示范。先看清动作与商品，再决定是否批量。'],sz=10.3)
margin=35; gap=6; ww=(w-70-4*gap)/5;hh=ww*4/3
for i,(k,tag) in enumerate([('ring0','橙花戒指'),('ring93','佩戴'),('ring172','单品'),('ring294','放杯'),('oil155','身体油')]):
    x=margin+(ww+gap)*i
    pic(W/(k+'.jpg'),x,141,ww,hh)
    put(x+2,292,tag,9,'Heavy',green)
    if i in (0,4):put(x+ww-1,292,'全片 10 秒' if i==0 else '全片 6 秒',8,'Text',gray,True)
rule(307)
put(35,334,'两条样片，两个验收重点',15,'Heavy',ink)
put(35,365,'01    戒指有没有留在画面里？',11.5,'Heavy',brown)
para(386,['在两条举杯原片的 3.38 秒处，花饰比开头分别上移约 10 和 324 像素。第一条主要是人低头。','成片选第二条，杯沿到嘴边时切入佩戴与静物近景，保留五片花瓣、白色花心和橄榄绿戒圈。'],sz=10.2)
put(35,438,'02    容量字样还能读清吗？',11.5,'Heavy',brown)
para(461,['用瓶身上方两行文字跟踪位置，按商品照片','修复三行字。对照同一帧，50 mL 恢复可读。','复核覆盖原片 189 帧，只验证了这一款瓶身。'],sz=10,mx=235,le=17)
im=Image.open(ROOT/'开源验证'/'对照抽帧.jpg').convert('RGB')
for j,(yy,name) in enumerate([(167,'修复前'),(495,'修复后')]):
    x=287+j*140
    pic(im.crop((534,yy,1160,yy+256)),x,444,130,53.2)
    put(x,512,name,9,'Text',gray)
rule(531)
put(35,560,'批量时，先验证一款',15,'Heavy',ink)
for i,(num,ttl,txts) in enumerate([('01','按构图分组',['按左右手和拍摄角度分组，','每组用一段授权动作示范。']),('02','生成任务配置',['每张图配彩色动作和轮廓两种','输入，校验文件、帧率与连线。']),('03','逐项复核',['先看手指、饰品和包装文字，','再统计每条合格片的总成本。'])]):
    x=35+i*178
    put(x,587,num,11,'Num',brown);put(x+23,587,ttl,11,'Heavy',green)
    para(607,txts,x=x,sz=9.7,le=16,mx=166)
rect(35,651,w-70,93,'#e8eee6')
put(49,675,'验收范围',11,'Heavy',green)
para(696,['本机已验证两张图片共用一段动作，输出四份配置。8 项配对测试通过，含错接图片、帧率和缺项检查。','样片动作来自此前的智谱 CogVideoX-Flash，首饰近景使用静态图运镜。Wan-Animate-2 与 Wan VACE','仅完成工作流和输入检查，还没有在同款素材上验证出片效果或单位成本。'],x=49,sz=9.4,le=16,col=ink,mx=w-99)
put(35,774,'演示顺序',10,'Heavy',green)
put(98,774,'先播放 26 秒横版演示，再打开离线展示页，切换原图、对照与批量流程。',9.8,'Text',gray)
rule(792)
put(35,813,'虚构商品与人物   /   AI 生成素材   /   本机剪辑与原创配乐',8.7,'Text',gray)
put(w-35,813,'1 / 1',9,'Num',gray,True)
c.showPage();c.save()
pdf=pypdf.PdfReader(str(PAPER));assert len(pdf.pages)==1
s=pdf.pages[0].extract_text()
for term in ['微动工坊','从商品照片到手持短片','50 mL','批量时','8 项配对测试通过','Wan-Animate-2','189 帧']:assert term in s,term
print('PDF chars',len(s),'bytes',PAPER.stat().st_size)
