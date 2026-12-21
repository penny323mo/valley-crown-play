"""Additive staging for a source-pinned exact Team release. No network use at import."""
from base64 import b64encode
import io
import json
from pathlib import Path
import re
import stat
import tempfile
import zipfile

from preview import (FILES, LIMIT_SITE, LIMIT_ZIP, LIMIT_UNPACK, TEAM_RECEIPT, SHA,
    load_preview_pins, received_archive, require, sha, json_unique,
    stable_snapshot, validate_pin, verify_index, verify_smoke)
import compact_realm as realm

SOURCE = 'eebe36fa69aabfb8cafea470da9deda2a6b3034b'
SOURCE_RUN = 50765650182
DONOR = '834cb7d3bbe1afd712ff7568d7c3791c6fdc7afb'
DONOR_PCK = 'fa106bcf4dfd4d066cfc80c48ade2508600e92a4638a37b6f91edd8fa9e07b2c'
PIN = Path('compact-team-eebe.json')
# Locked until raw Actions artifact, curated clean seed and cooked inventory are reviewed.
PIN_SHA = '7bd28f0927f07cbec48a28416e78a8a78e2c7cd3483885ae275d1f1c976251b1'
SOURCE_ARTIFACT = 17423008848
RAW_SHA = 'aab39b1627c5718272dad38542e61192967021e065465502d7a4d9a56e34b979'
SHARED = {'index.js','index.wasm','index.audio.position.worklet.js','index.audio.worklet.js'}
UNCHANGED = FILES - SHARED - {'index.pck','index.html'}
PHYSICAL = UNCHANGED | {'index.html','compact-loader.js','pack.vcd'}
RETAINED_TOTAL = 888_738_438
RETAINED_N = 364

def archive(data,q):
    require(isinstance(data,bytes) and len(data)<=LIMIT_ZIP and sha(data)==q['archive_sha256'],'Wrong reviewed full seed archive')
    wanted={f'production/{n}' for n in FILES}|{TEAM_RECEIPT}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rows=z.infolist()
        require(len(rows)==len(wanted) and {x.filename for x in rows}==wanted
                and sum(x.file_size for x in rows)<=LIMIT_UNPACK,'Wrong clean seed members')
        for x in rows:
            require(x.orig_filename==x.filename and not x.is_dir() and not (x.flag_bits&1)
                    and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG),'Unsafe clean seed member')
        all_files={n:z.read('production/'+n) for n in FILES}
        verify_smoke(z.read(TEAM_RECEIPT),q)
    require(all(sha(b)==q['files_sha256'][n]
                for n,b in all_files.items()),'Clean original file pin mismatch')
    verify_index(all_files['index.html'])
    return all_files

def pin_bytes(b):return {'bytes':len(b),'sha256':sha(b)}
def integrity(b):return 'sha256-'+b64encode(bytes.fromhex(sha(b))).decode('ascii')

def derive(all_files,donor,loader, donor_source=DONOR):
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


def manifest(p):
    return (json.dumps({
        'kind':'team-compact-v1', 'source_commit':SOURCE, 'donor_source_commit':DONOR,
        'raw_ci_artifact_sha256':p['logical']['source_artifact_sha256'],
        'raw_team_receipt_sha256':p['logical']['smoke_sha256'],
        'clean_files_sha256':p['logical']['files_sha256'],
        'served_files':p['physical'], 'pack_checks':p['delta'],
        'label':'Guest Team preview; progression is not saved; not tested on physical iPhone.'
    }, ensure_ascii=False, indent=2)+'\n').encode()


def compact_inventory(p):
    files={n:v['sha256'] for n,v in p['physical'].items()}
    files['PREVIEW_MANIFEST.json']=sha(manifest(p))
    return {f'preview/{SOURCE}/{n}': h for n,h in files.items()}


def get_pin():
    require(PIN_SHA and SOURCE_ARTIFACT and RAW_SHA, 'Exact reviewed Team pin not configured')
    require(PIN.is_file() and not PIN.is_symlink() and PIN.stat().st_size<32_000, 'Missing exact Team pin')
    raw=PIN.read_bytes()
    require(sha(raw)==PIN_SHA,'Unrecognized compact Team pin')
    p=json_unique(raw)
    require(type(p) is dict and set(p)=={'logical','physical','donor','delta'}, 'Invalid Team pin shape')
    q=p['logical']
    validate_pin(q)
    require(q.get('kind')=='team' and (q['source_commit'],q['workflow_run_id'],
          q['source_artifact_id'],q['source_artifact_sha256'])==(SOURCE,SOURCE_RUN,SOURCE_ARTIFACT,RAW_SHA),
          'Different clean Team source')
    require(p['donor']==DONOR and set(p['physical'])==PHYSICAL and set(p['delta'])=={'donor','target','delta'},
            'Wrong donor or output/pack inventory')
    for n,v in (p['physical']|p['delta']).items():
        require(type(v) is dict and set(v)=={'bytes','sha256'} and type(v['bytes']) is int and
                v['bytes']>0 and SHA.fullmatch(v['sha256']), 'Invalid Team output pin: '+n)
    require(p['delta']['donor']=={'bytes':16_173_052,'sha256':DONOR_PCK} and
            p['delta']['target']['sha256']==q['files_sha256']['index.pck'] and
            p['delta']['delta']==p['physical']['pack.vcd'], 'Inconsistent Team PCK pins')
    return p


def retained_snapshot(root):
    snap=stable_snapshot(root)
    # Derive every expected path from the 14 already-pinned editions plus first compact 2P.
    expected={n:(v['bytes'],v['sha256']) for n,v in
              json_unique(Path('stable-before-files.json').read_bytes())['files'].items()}
    from preview import manifest_bytes
    chain=load_preview_pins()
    require(len(expected)==52 and len(chain)==14 and any(q['source_commit']==DONOR for q in chain),
            'Wrong retained Team stage chain')
    for q in chain:
        route=f"preview/{q['source_commit']}/"
        for n,h in q['files_sha256'].items():
            require(route+n in snap and snap[route+n][1]==h,'Retained runtime changed '+route+n)
            expected[route+n]=snap[route+n]
        b=manifest_bytes(q)
        expected[route+'PREVIEW_MANIFEST.json']=(len(b),sha(b))
    prev=realm.get_pin()
    route=f'preview/{realm.SOURCE}/'
    expected|={route+n:(v['bytes'],v['sha256']) for n,v in prev['physical'].items()}
    b=realm.manifest(prev)
    expected[route+'PREVIEW_MANIFEST.json']=(len(b),sha(b))
    require(snap==expected and len(snap)==RETAINED_N and sum(v[0] for v in snap.values())==RETAINED_TOTAL,
            'All 364 retained files must be exact')
    return snap


def stage_compact_team(root, fetch=received_archive):
    root=Path(root)
    p=get_pin()
    before=retained_snapshot(root)
    q=p['logical']
    dest=root/'preview'/SOURCE
    require(not dest.exists() and not dest.is_symlink(),'Team route already exists')
    old=root/'preview'/DONOR
    donor={n:(old/n).read_bytes() for n in SHARED|{'index.pck'}}
    require(sha(donor['index.pck'])==DONOR_PCK,'Wrong full Team donor')
    cooked,info=derive(archive(fetch(q['archive_url']),q),donor,Path('compact-loader.js').read_bytes())
    require({n:pin_bytes(b) for n,b in cooked.items()}==p['physical'] and info==p['delta'],
            'Team served/patched output differs from reviewed exact pin')
    cooked['PREVIEW_MANIFEST.json']=manifest(p)
    require(RETAINED_TOTAL+sum(map(len,cooked.values()))<LIMIT_SITE,'Team preview would exceed strict Pages cap')
    with tempfile.TemporaryDirectory(prefix='compact-team-',dir=root.parent) as tmp:
        stage=Path(tmp)/SOURCE
        stage.mkdir()
        for n,b in sorted(cooked.items()):
            f=stage/n
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b)
        require(stable_snapshot(root)==before and not dest.exists() and not dest.is_symlink(),
                'Retained stage changed while preparing Team output')
        stage.rename(dest)
    expected=before|{f'preview/{SOURCE}/{n}':(len(b),sha(b)) for n,b in cooked.items()}
    require(stable_snapshot(root)==expected,'Team append changed an unrelated file')
    print(f'Added {len(cooked)} compact Team files; verified exact {len(before)} retained paths')


def reviewed_pin(q, raw, donor, loader):
    """Offline inspection only. Caller supplies real curated release ZIP and its logical pin."""
    validate_pin(q)
    require(q.get('kind')=='team' and q['source_commit']==SOURCE and q['workflow_run_id']==SOURCE_RUN,
            'Wrong new Team source/run')
    require(sha(donor['index.pck'])==DONOR_PCK,'Wrong full Team donor')
    cooked,info=derive(archive(raw,q),donor,loader)
    return {'logical':q,'physical':{n:pin_bytes(b) for n,b in cooked.items()},'donor':DONOR,'delta':info}
