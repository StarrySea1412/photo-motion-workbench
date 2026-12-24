from pathlib import Path
import os,sys,subprocess as sp, json,math
W=Path(__file__).resolve().parent
BASE=W.parent
ROOT=BASE
LAB=ROOT
S=LAB/'示例'
R=ROOT/'开源验证'
OUT=ROOT/'本机复核'
CLIENT=OUT/'01_客户成片'
PITCH=OUT/'02_项目汇报'
TECH=OUT/'03_技术验收'
for p in [W,CLIENT,PITCH,TECH]:p.mkdir(parents=True,exist_ok=True)
RING=CLIENT/'01_窗边的橙花.mp4'
OIL=CLIENT/'02_树影里的身体油.mp4'
PAPER=PITCH/'01_微动工坊_项目简报.pdf'
SHOW=PITCH/'02_微动工坊_离线演示.html'
DEMO=PITCH/'03_微动工坊_演示短片.mp4'
FONT=Path('C:/Windows/Fonts')
F=Path(os.environ.get('FFMPEG') or 'ffmpeg')
PROBE=Path(os.environ.get('FFPROBE') or 'ffprobe')
def run(args,**kwargs):return sp.run([str(v) for v in args],check=True,**kwargs)
