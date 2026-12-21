"""Deterministic, additive Pages staging for the exact Realm clean-grove build."""
from base64 import b64encode
import io
import json
from pathlib import Path
import re
import stat
import tempfile
import zipfile
from preview import (FILES,LIMIT_SITE,LIMIT_ZIP,LIMIT_UNPACK,RECEIPT,SHA,
    load_preview_pins,manifest_bytes,received_archive,require,sha,json_unique,
    stable_snapshot,validate_pin,verify_index,verify_smoke)

SOURCE='95e237d3e393930bf755ea3cffd02127e1b98dd1'
DONOR='9340ed70824b2e5291823f0a3c4303e97beaa5d7'
SOURCE_RUN=50730642370
SOURCE_ARTIFACT=17408901484
RAW_SHA='ebeb9501ac2b251e4297f7bc3a06ea19ac493d5fed638488e6367ea7d9f3f73b'
PIN=Path('compact-realm95.json')
PIN_SHA='6fc20bbbaf493f89b34fcc3f5946839caa95acbd42b8b22e734ece6f4a4ec063'
SHARED={'index.js','index.wasm','index.audio.position.worklet.js','index.audio.worklet.js'}
UNCHANGED=FILES-SHARED-{'index.pck','index.html'}
PHYSICAL=UNCHANGED|{'index.html','compact-loader.js','pack.vcd'}
RETAINED_TOTAL=886_056_733
RETAINED_N=346

def get_pin():
    require(PIN.is_file() and not PIN.is_symlink() and PIN.stat().st_size < 32_000,'Exact compact pin is required')
    data=PIN.read_bytes()
    require(sha(data)==PIN_SHA,"Unrecognized compact pin")
    p=json_unique(data)
    require(type(p) is dict and set(p)=={'logical','physical','donor','delta','terminal'},'Invalid compact pin shape')
    require(p['donor']==DONOR and set(p['physical'])==PHYSICAL,'Invalid compact output inventory')
    for n,v in p['physical'].items():
        require(set(v)=={'bytes','sha256'} and type(v['bytes']) is int and v['bytes']>0
                and SHA.fullmatch(v['sha256']),'Invalid physical file: '+n)
    q=p['logical']
    validate_pin(q)
    require('kind' not in q and (q['source_commit'],q['workflow_run_id'],q['source_artifact_id'],q['source_artifact_sha256'])
            ==(SOURCE,SOURCE_RUN,SOURCE_ARTIFACT,RAW_SHA),'Different clean Realm source')
    t=p['terminal']
    require(type(t) is dict and set(t)=={'receipt_sha256','source_archive_sha256','receipt_utf8'}
            and SHA.fullmatch(t['receipt_sha256']) and t['source_archive_sha256']==RAW_SHA
            and type(t['receipt_utf8']) is str,'Missing separately reviewed terminal evidence')
    raw=t['receipt_utf8'].encode()
    require(0<len(raw)<8_000 and sha(raw)==t['receipt_sha256'],'Retained exact terminal receipt changed')
    verify_terminal(raw,q)
    return p

def verify_terminal(raw,q):
    r=json_unique(raw)
    require(r['sourceCommit']==SOURCE and r['archiveSHA256']==RAW_SHA and r['viewport']==[844,390]
            and r['idbOpens']==0 and r['servedSha256']=={k:q['files_sha256'][k] for k in ('index.pck','index.js','index.html','index.wasm')}
            and r['scope']=='unchanged clean 2-player Realm ZIP bytes, SwiftShader, no test observer, no iPhone/public claim'
            and r['terminal']=='natural canvas result; read winner and reason from result PNG, not from this script'
            and r['restart']=='real tap on first result button, same opening visible without reload'
            and r['canvas']['result']['lowerGold']>285 and r['canvas']['result']['flatCard']>0.9
            and r['canvas']['result']['leftButtonRatio']>0.75 and r['canvas']['result']['rightButtonRatio']>0.75
            and r['canvas']['rematch']['openingSceneDiff']<0.24 and r['canvas']['rematch']['openingDockDiff']<0.26,
            'Wrong separate clean terminal evidence')

def manifest(p):
    data={'kind':'realm-compact-v1','source_commit':SOURCE,'donor_source_commit':DONOR,
          'raw_ci_artifact_sha256':p['logical']['source_artifact_sha256'],
          'clean_files_sha256':p['logical']['files_sha256'],
          'served_files':p['physical'],'pack_checks':p['delta'],'terminal_evidence':{k:v for k,v in p['terminal'].items() if k!='receipt_utf8'},
          'label':'Guest preview; progression is not saved; not tested on physical iPhone.'}
    return (json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()

def compact_inventory(p):
    return {f'preview/{SOURCE}/'+n:v['sha256'] for n,v in p['physical'].items()}|{f'preview/{SOURCE}/PREVIEW_MANIFEST.json':sha(manifest(p))}

def retained_snapshot(root,chain):
    snap=stable_snapshot(root)
    stable=json_unique(Path('stable-before-files.json').read_bytes())['files']
    require(len(stable)==52 and len(chain)==14,'Wrong retained chain')
    expected={n:(v['bytes'],v['sha256']) for n,v in stable.items()}
    for q in chain:
        route=f"preview/{q['source_commit']}/"
        require(q['source_commit']!=SOURCE,'New route collides with retained chain')
        for n,h in q['files_sha256'].items():
            require(route+n in snap and snap[route+n][1]==h,'Retained runtime changed '+route+n)
            expected[route+n]=snap[route+n]
        raw=manifest_bytes(q)
        expected[route+'PREVIEW_MANIFEST.json']=(len(raw),sha(raw))
    require(snap==expected and len(snap)==RETAINED_N and sum(v[0] for v in snap.values())==RETAINED_TOTAL,
            'Old immutable stage paths or bytes differ')
    return snap

def archive(data,q):
    require(isinstance(data,bytes) and len(data)<=LIMIT_ZIP and sha(data)==q['archive_sha256'],'Wrong reviewed full seed archive')
    wanted={f'production/{n}' for n in FILES}|{RECEIPT}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rows=z.infolist()
        require(len(rows)==len(wanted) and {x.filename for x in rows}==wanted
                and sum(x.file_size for x in rows)<=LIMIT_UNPACK,'Wrong clean seed members')
        for x in rows:
            require(x.orig_filename==x.filename and not x.is_dir() and not (x.flag_bits&1)
                    and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG),'Unsafe clean seed member')
        all_files={n:z.read('production/'+n) for n in FILES}
        receipt=verify_smoke(z.read(RECEIPT),q)
    require(all(len(b)==receipt['productionFiles'][n]['bytes'] and sha(b)==q['files_sha256'][n]
                for n,b in all_files.items()),'Clean original file pin mismatch')
    verify_index(all_files['index.html'])
    return all_files

def pin_bytes(b):return {'bytes':len(b),'sha256':sha(b)}
def integrity(b):return 'sha256-'+b64encode(bytes.fromhex(sha(b))).decode('ascii')

def derive(all_files,donor,loader):
    from compact_delta import build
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
    path=f'../{DONOR}/index'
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

def stage_compact(root, fetch=received_archive):
    root=Path(root)
    chain=load_preview_pins()
    before=retained_snapshot(root,chain)
    p=get_pin()
    q=p['logical']
    dest=root/'preview'/SOURCE
    require(not dest.exists() and not dest.is_symlink(),'Compact route already exists')
    old=root/'preview'/DONOR
    donor={n:(old/n).read_bytes() for n in SHARED|{'index.pck'}}
    loader=Path('compact-loader.js').read_bytes()
    cooked,info=derive(archive(fetch(q['archive_url']),q),donor,loader)
    require({n:pin_bytes(b) for n,b in cooked.items()}==p['physical'] and info==p['delta'],
            'Deterministic served bytes or reconstruction pins differ')
    cooked['PREVIEW_MANIFEST.json']=manifest(p)
    require(RETAINED_TOTAL+sum(map(len,cooked.values()))<LIMIT_SITE,'Compact will exceed locked Pages cap')
    with tempfile.TemporaryDirectory(prefix='compact-realm-',dir=root.parent) as tmp:
        stage=Path(tmp)/SOURCE
        stage.mkdir()
        for n,content in sorted(cooked.items()):
            f=stage/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(content)
        require(stable_snapshot(root)==before and not dest.exists() and not dest.is_symlink(),'Retained stage changed during candidate staging')
        stage.rename(dest)
    expected=before|{f'preview/{SOURCE}/'+n:(len(b),sha(b)) for n,b in cooked.items()}
    require(stable_snapshot(root)==expected,'Candidate append changed an unrelated path')
    print(f"Added {len(cooked)} compact Realm files; verified unchanged {len(before)} paths")
