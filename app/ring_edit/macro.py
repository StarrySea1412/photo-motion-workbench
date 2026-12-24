from lower_render import *
from PIL import Image,ImageFont,ImageDraw
def macro(full):
    a=Image.new('RGB',(1088,1200),'#f8f5ed')
    d=ImageDraw.Draw(a)
    font=ImageFont.truetype('msyhbd.ttc',32)
    for x,txt,col in [(270,'放杯原片','#795a45'),(818,'修复花瓣与绿珠','#2a503e')]:
        d.text((x,34),txt,font=font,fill=col,anchor='mm')
    frame=cv.cvtColor(np.asarray(a),cv.COLOR_RGB2BGR)
    for k,(raw,finished) in enumerate(zip(read(DOWN),read(full,70,259),strict=True)):
        x,y=map(float,pb[k,4:]);y-=12;x+=5
        for im,left in [(raw,0),(finished,548)]:
            frame[74:794,left:left+540]=cv.resize(im,(540,720),interpolation=cv.INTER_AREA)
            tile=cv.getRectSubPix(im,(228,168),(x,y))
            frame[802:,left:left+540]=cv.resize(tile,(540,398),interpolation=cv.INTER_CUBIC)
        yield frame
