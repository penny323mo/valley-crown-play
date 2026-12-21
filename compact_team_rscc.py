"""Generate exact compact Team runtime using one full immutable donor."""
import json
import re
from compact_team import SHARED,UNCHANGED,DONOR,require,pin_bytes,integrity,json_unique
from rscc_blocks import build

def derive(all_files,donor,loader, donor_source=DONOR):
    require(all(donor[k]==all_files[k] for k in SHARED),'Donor engine differs from the exact export')
    old,new=donor['index.pck'],all_files['index.pck']
    patch=build(old,new)
    require(len(patch)<len(new),'Delta is not smaller than full pack')
    p={k:pin_bytes(v) for k,v in zip(('donor','target','delta'),(old,new,patch))}
    html=all_files['index.html'].decode('utf-8','strict')
    cfg,=re.findall(r'^const GODOT_CONFIG = (\{.*\});$',html,re.M)
    j=json_unique(cfg)
    require(j['executable']=='index' and j['args']==j['persistentPaths']==j['gdextensionLibs']==[]
            and j['fileSizes']=={'index.pck':len(new),'index.wasm':len(donor['index.wasm'])}
            and set(j)=={'args','canvasResizePolicy','emscriptenPoolSize','ensureCrossOriginIsolationHeaders',
            'executable','experimentalVK','fileSizes','focusCanvas','gdextensionLibs','godotPoolSize','persistentPaths'}
            and 'const GODOT_THREADS_ENABLED = false;' in html and '<base' not in html.lower(),
            'Launcher changed beyond the exact guest export schema')
    path=f'../{donor_source}/index'
    j['executable']=path
    j['fileSizes']={path+'.wasm':len(donor['index.wasm'])}
    html=html.replace(cfg,json.dumps(j,separators=(',',':')),1)
    marker='<script src="index.js"></script>'
    require(html.count(marker)==1,'Missing exact engine script tag')
    html=html.replace(marker,
        f'<script src="{path}.js" integrity="{integrity(donor["index.js"])}"></script>\n'
        f'<script src="compact-loader.js" integrity="{integrity(loader)}"></script>')
    start=html.index('engine.startGame({')
    end=html.index('}).then(() => {',start)+2
    require(html.count('engine.startGame({')==1,'Unexpected boot paths')
    boot=(f'PackDelta.assemble({json.dumps(path+".pck")}, {json.dumps(p,separators=(",",":"))}).then(async (pack) => {{\n'
          f'            await engine.preloadFile(pack.buffer, "index.pck");\n'
          f'            await engine.init({json.dumps(path)});\n'
          f'            await engine.start({{args:["--main-pack", "index.pck"]}});\n'
          '        })')
    html=html[:start]+boot+html[end:]
    return {n:all_files[n] for n in UNCHANGED}|{'index.html':html.encode(),'compact-loader.js':loader,'pack.vcd':patch},p
