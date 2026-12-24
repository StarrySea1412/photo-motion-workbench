"""Create locally reviewable image briefs and reference sheets. No calls to image providers."""
from __future__ import annotations
import csv, io, json
from pathlib import Path
import cv2 as cv
from PIL import Image,ImageOps,ImageDraw
from assets import clean, text, pick, guard, csv_file, json_file, MAX_BATCH
from engine import font

ANGLES={
 'cover':('局部穿搭','人物的上半身局部入镜，脸可自然裁切。让商品靠近视觉中心，手部动作松弛。用服装颜色和商品形成对比，体现整体搭配。'),
 'detail':('手部近景','镜头靠近手和商品，焦点在商品正面或花瓣边缘。皮肤纹理自然、手指结构准确。保留真实尺寸感与清晰的关键细节，背景轻微虚化。'),
 'still':('单品静物','无人出镜。取景略微俯拍，将唯一一件商品自然放在场景中的平面上，比例可信，接触投影真实。只留一件虚化的日常道具，不遮挡商品。')
}
VIDEO_PROMPT='固定机位，单个慢动作。原图中握着商品的手腕轻轻向左转动一点，让一条窄窄的窗光从商品边缘自然滑过，然后停稳。始终保持商品正面清晰，保持包装轮廓、所有文字和手指数量及抓握位置不变。背景保持原样，不开盖，不挤压，不加字幕，不切镜。'
PRESETS={
 'ring':dict(name='橙花串珠戒指',feature='仅一枚，五片橙色半透明玻璃花瓣，花心一颗奶白珍珠，戒圈为单排橄榄绿色小圆珠。若有商品图，以实物细节为准',place='只在右手中指根部佩戴这一枚戒指，其他手指不戴首饰，花朵朝镜头，手指自然搭在咖啡杯侧面',scene='窗边咖啡馆，浅色木桌与白瓷杯，午后柔和侧光，奶白针织上衣'),
 'oil':dict(name='琥珀色身体油',feature='一瓶长方形琥珀玻璃身体油，香槟金圆柱瓶盖，正面小字、容量和比例严格对应商品图',place='一只手从侧后轻握，拇指停在侧边，保持瓶盖、瓶底与正面文字完整清楚',scene='秋日庭院，暗色石板路上散落银杏叶，暖色斑驳光，米白针织袖口'),
 'custom':dict(name='',feature='',place='',scene='')
}
def pil(lib,key):
    return Image.fromarray(cv.cvtColor(lib.read(key),cv.COLOR_BGR2RGB))
def save_ref(im,file):
    im.thumbnail((2304,2304),Image.Resampling.LANCZOS)
    for q in (95,90,84,75):
        im.save(file,quality=q,subsampling=0)
        if file.stat().st_size<=5_000_000:return
    raise ValueError('参考图压缩后仍超过 5 MB，请缩小图片。')

def reference(lib,key,model,file):
    item=pil(lib,key)
    if not model:return save_ref(item,file)
    board=Image.new('RGB',(2048,1392),'#f1eee8')
    dr=ImageDraw.Draw(board)
    for x,img,label in [(0,pil(lib,model),'A    /    人物与造型'),(1024,item,'B    /    商品实物')]:
        dr.text((x+44,46),label,font=font(32),fill='#2c271e',anchor='lm')
        pic=ImageOps.contain(img,(980,1272),Image.Resampling.LANCZOS)
        board.paste(pic,(x+(1024-pic.width)//2,88+(1272-pic.height)//2))
    dr.line((1024,32,1024,1360),fill='#cac1b1',width=2)
    save_ref(board,file)

def prompt(row,angle,has_photo,dual):
    if dual:
        ref='参考板左侧 A 仅确定同一位成年人物的外貌、发型和服装。右侧 B 仅确定这件商品的外观、印刷、材质和精确数量。忽略板的分栏、字母、底色和构图。'
    elif has_photo:ref='参考照片只用于确认商品。忠实保留外观、包装字形、颜色、纹理、尺寸比例、零件和数量。'
    else:ref='这是一张虚构商品的试拍概念图。'
    use=row['place'] if angle!='still' else '商品独立放置，保持正面朝向镜头，不出现手和人物。'
    return '\n'.join(x for x in [
        '只输出一张竖版 3:4 生活方式摄影，像手机自然抓拍。画面完整，不拼图，无分栏。',
        ref,
        '主体为'+row['name']+'。'+row['feature'],
        ANGLES[angle][1],use,row['scene'],row.get('extra',''),
        '商品只有一件，保留原始颜色和所有标志，避免虚构其他品牌或改写规格。用自然真实的阴影，左上预留适量背景。画面中不加贴纸、标题、边框或额外文字。'
    ] if x)

FIELDS=['图片文件名','商品名称','固定商品特征','拿取或佩戴方式','场景与光线','补充要求']
META=['file','name','feature','place','scene','extra']

def table(source):
    stream=io.StringIO(source.lstrip('\ufeff'),newline='')
    reader=csv.DictReader(stream)
    guard(reader.fieldnames and set(FIELDS[:2]).issubset(reader.fieldnames),'商品表至少需要「图片文件名」「商品名称」两列。请用页面提供的模板。')
    rows=[];seen=set()
    for item in reader:
        if not any(item.values()):continue
        r={key:text(item[name],600) for key,name in zip(META,FIELDS) if name in item}
        guard(r.get('file') and r.get('name'),'请填写每行的图片文件名和商品名称。')
        key=r['file'].casefold()
        guard(key not in seen,'商品表中存在重复文件名，请检查 '+r['file'][:70])
        seen.add(key);rows.append(r)
    guard(1<=len(rows)<=MAX_BATCH,'商品表需要 1 至 120 个有效数据行。')
    return rows

def image_plan(lib,params,folder):
    items=params.get('items',[])
    guard(1<=len(items)<=MAX_BATCH,'请先准备商品资料。')
    model=params.get('model')
    if model:lib.path(model)
    angles=list(dict.fromkeys(pick(a,ANGLES) for a in params.get('angles',list(ANGLES))))
    guard(angles,'至少保留一个镜头。')
    tasks=[]; files=[]; rows=[['编号','商品','镜头','参考图','提示词','人工检查']]
    meta=[FIELDS]
    for i,r in enumerate(items,1):
        key=r.get('id')
        guard(not model or key,'要使用人物参考图，请同时导入商品图。')
        row={k:text(r.get(k),600) for k in ('name','feature','place','scene','extra')}
        filename=json.loads(lib.path(key,'.json').read_text('utf8'))['name'] if key else ''
        meta.append([filename,*[row[k] for k in META[1:]]])
        guard(row['name'] and (row['feature'] or key),'请填商品名称，并补充外观特征或商品图。')
        prefix=f"{i:03d}_"+clean(row['name'],20)
        product=folder/(prefix+'_商品.jpg')
        board=folder/(prefix+'_人物与商品.jpg')
        if key:
            reference(lib,key,None,product)
            files.append(product.name)
            if model and any(a!='still' for a in angles):
                guard(model!=key,'人物图和商品图相同，请更换人物图或移除人物参考。')
                reference(lib,key,model,board)
                files.append(board.name)
        for angle in angles:
            dual=bool(model and angle!='still')
            ref=(board if dual else product).name if key else ''
            prompt_text=prompt(row,angle,bool(key),dual)
            label=ANGLES[angle][0]
            name=prefix+'_'+label
            note='核对颜色、轮廓、材质、数量、印字、容量、手指和佩戴位置'
            rows.append([len(tasks)+1,row['name'],label,ref,prompt_text,note])
            tasks.append(dict(name=name,prompt=prompt_text,reference=ref,angle=angle,sku=row['name']))
            txt=folder/(name+'.txt')
            txt.write_text(prompt_text,encoding='utf8')
            files.append(txt.name)
    csv_file(folder/'镜头清单.csv',rows)
    files.insert(0,'镜头清单.csv')
    if any(x[0] for x in meta[1:]):
        csv_file(folder/'商品资料.csv',meta)
        files.insert(1,'商品资料.csv')
    return dict(kind='image',tasks=tasks,files=files)
def video_plan(lib,params,folder):
    key=params.get('id')
    name='首帧'
    reference(lib,key,None,folder/(name+'.jpg'))
    q=text(params.get('prompt') or VIDEO_PROMPT,1800)
    guard(q and len(q.encode('utf-16-le'))<=1024,'请将动作提示词控制在 512 字内。')
    (folder/'动作提示词.txt').write_text(q,encoding='utf8')
    return dict(kind='video',tasks=[dict(name='手持动作',prompt=q,reference=name+'.jpg',sku=lib.title(key))],files=[name+'.jpg','动作提示词.txt'])
