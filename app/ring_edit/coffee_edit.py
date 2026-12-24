"""11-second editorial cut. Time base follows the motion source rather than dropping frames."""
from lower_render import *
import lighting as li
from PIL import Image,ImageFont,ImageDraw,ImageFilter
import math
def smalltype():
    layer=Image.new('RGBA',(752,150))
    try:face=ImageFont.truetype('STSONG.TTF',51)
    except OSError:face=ImageFont.truetype('simsun.ttc',51)
    f=ImageDraw.Draw(layer)
    f.text((376,76),'橙花与橄榄绿',anchor='mm',font=face,stroke_width=3,stroke_fill=(30,17,6,163),fill=(34,22,13,210))
    layer=layer.filter(ImageFilter.GaussianBlur(6))
    f=ImageDraw.Draw(layer)
    f.text((376,74),'橙花与橄榄绿',anchor='mm',font=face,stroke_width=1,stroke_fill=(255,251,237,231),fill=(255,254,249,255))
    return np.float32(layer)
def images(FULL):
    # An uninterrupted reach, two cutaways while the cup rests, a full return to the table.
    for im in read(FULL,0,89):yield im
    cap=smalltype()
    for idx,(length,file,focus,radii) in enumerate([(82,'橙花戒指_03_单品静物.png',(.46,.50),(.42,.22)),(76,'橙花戒指_02_手部近景.png',(.563,.465),(.19,.16))]):
        li.cv.setNumThreads(4)
        shot=li.Light(s/file,focus,radii,idx)
        for i in range(length):
            im=shot.frame(i/(length-1.))
            li.put(im,li.ai,1180,743)
            if idx==0:li.put(im,cap,946,104,smoothstep(i,1,12)*(1-smoothstep(i,65,78)))
            yield im
    yield from read(FULL,99,259)
def edit(FULL,FILM,score):
    cmd=[ffmpeg(),'-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','960x1280','-r','37','-i','pipe:0','-i',str(score),'-map','0:v:0','-map','1:a:0','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-threads','5','-preset','fast','-crf','14','-c:a','aac','-b:a','192k','-movflags','+faststart',str(FILM)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i,im in enumerate(images(FULL)):
            if i in [0,89,171,247]:print('cut',i,flush=True)
            p.stdin.write(im.tobytes())
        assert i==406
    finally:
        p.stdin.close();assert p.wait(timeout=45)==0
