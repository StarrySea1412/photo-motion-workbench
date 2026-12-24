"""Assemble and validate one self-contained offline edition from the live gallery."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

import base64, re, zipfile, io, hashlib
G=LAB/'展厅';U=LAB/'app'/'static'
html=(U/'showcase.html').read_text('utf-8-sig')
css=(U/'showcase.css').read_text('utf-8-sig')
js=(U/'showcase.js').read_text('utf-8-sig')
assets={}
for item in sorted(G.iterdir()):
    assert item.is_file()
    mime={'.mp4':'video/mp4','.jpg':'image/jpeg','.zip':'application/zip'}[item.suffix]
    assets[item.name]='data:'+mime+';base64,'+base64.b64encode(item.read_bytes()).decode('ascii')
assert len(assets)==22
html=html.replace('<link rel="stylesheet" href="/showcase.css">','''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<style>'''+css+'</style>').replace('<script src="/showcase.js"></script>','<script>'+js+'</script>')
html=re.sub(r'<div id="actions" hidden>.*?</div>','<div id="actions" hidden></div>',html)
html=re.sub(r'<div id="liveLinks">.*?</div>','<div id="liveLinks" hidden></div>',html)
assert not re.search(r'(src|href)="(?!#)|https?:|fetch\(|XMLHttpRequest|WebSocket|localhost|[A-Za-z]:[\\/]Users[\\/]',html)
strdata=json.dumps(assets,ensure_ascii=False,separators=(',',':'))
html=html.replace('type="application/json">{}</script>','type="application/json">'+strdata+'</script>')
SHOW.write_text(html,encoding='utf8')
page=SHOW.read_text('utf8')
data=json.loads(page.split('type="application/json">')[1].split('</script>')[0])
assert data.keys()==assets.keys()
for f,src in data.items():
    raw=base64.b64decode(src.split(',')[1],validate=True)
    assert raw==(G/f).read_bytes()
    if f.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:assert z.testzip() is None and 'motion_inputs.json' in z.namelist()
print('Offline checked',SHOW.stat().st_size,len(data),'files')
