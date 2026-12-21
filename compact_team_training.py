"""Immutable Team training-visibility preview. Disabled until real artifact locks exist."""
from pathlib import Path
import json
import tempfile
import compact_team as prior
from freeze436 import confirm, freeze, BASE_SIZE
from preview import stable_snapshot
from compact_team_rscc import derive

SOURCE='ae022eed608e08b24ecfe64b5c0cc8fc60d2832e'
RUN=50796262247
PIN=Path('compact-team-training.json')
PIN_SHA='be19bf70a84706ecabae1faef49da600eb1feb7e52ca40118d9c671a1aba6a78'
ARTIFACT=17435654278
RAW_SHA='f49ef61d1b9b46d6ca8d8734e0eafd7d8887199b5297a67a09ee4a3716b7c0a0'
BASE=Path('retained-436.json')
BASE_SHA='e0a5e9317b7fb3843b4866470e5fdd922795762763b7f96085b070621d2b47cf'
require=prior.require
sha=prior.sha

REUSED_NOTICES={
    'notices/GODOT-COPYRIGHT.txt':'b3330849267d56ddd3d62a513817506606c2195034411fe05859f0140bff9d8a',
    'notices/NOTO-LICENSE.txt':'849f4ea9c214fa4ac3593b770c699f387534b11ce671264c1b10d85bdcb5997b',
}
NOTICE_DIR='8d9aadbf3fa9969d3cf40bc0c4d1df2f9c2bdf9a'
PHYSICAL=(prior.PHYSICAL-set(REUSED_NOTICES))|{'notices/index.html'}

def render_candidate(raw,donor,loader,notice_tree):
    # Original ZIP retains both notices; this wrapper links exact immutable copies.
    paths={name:'../'+NOTICE_DIR+'/'+name for name in REUSED_NOTICES}
    for name,digest in REUSED_NOTICES.items():
        require(sha(raw[name])==digest and sha(notice_tree[name])==digest
                and raw[name]==notice_tree[name],'Immutable shared notice differs')
    cooked,delta=derive(raw,donor,loader)
    for name in paths:del cooked[name]
    wrapper=cooked['index.html'].decode('utf8')
    require(wrapper.count('</head>')==1,'Exact head marker missing')
    links=''.join(f'<link rel="license" href="{route}">\n' for route in paths.values())
    wrapper=wrapper.replace('</head>',links+'<link rel="help" href="notices/index.html">\n</head>',1)
    cooked['index.html']=wrapper.encode()
    items=''.join(f'<li><a href="../{route}">{Path(name).name}</a></li>' for name,route in paths.items())
    cooked['notices/index.html']=(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Valley Crown notices</title><h1>Valley Crown notices</h1><p>Exact retained license notices for Godot and Noto:</p><ul>{items}</ul><p><a href="ASSET-CREDITS.md">Other asset credits</a> · <a href="../">Return to game</a></p></html>\n').encode()
    return cooked,delta

def get_pin():
    require(PIN_SHA and ARTIFACT and RAW_SHA,'Reviewed Team training build not locked')
    require(PIN.is_file() and not PIN.is_symlink() and PIN.stat().st_size<32000,'Missing regular Team training pin')
    data=PIN.read_bytes()
    require(sha(data)==PIN_SHA,'Wrong Team training pin digest')
    p=prior.json_unique(data)
    require(set(p)=={'logical','physical','donor','delta'},'Unexpected Team training pin shape')
    q=p['logical']
    prior.validate_pin(q)
    require((q['kind'],q['source_commit'],q['workflow_run_id'],q['source_artifact_id'],q['source_artifact_sha256'])
            ==('team',SOURCE,RUN,ARTIFACT,RAW_SHA),'Wrong Team training CI identity')
    require(p['donor']==prior.DONOR and set(p['physical'])==PHYSICAL,'Wrong Team training deployment shape')
    return p

def manifest(p):
    q=p['logical']
    return (json.dumps({'kind':'team-compact-v1','source_commit':SOURCE,'donor_source_commit':prior.DONOR,
            'raw_ci_artifact_sha256':q['source_artifact_sha256'],'raw_team_receipt_sha256':q['smoke_sha256'],
            'clean_files_sha256':q['files_sha256'],'served_files':p['physical'],'pack_checks':p['delta'],
            'shared_license_paths':{n:{'sha256':h,'path':f'preview/{NOTICE_DIR}/{n}'} for n,h in REUSED_NOTICES.items()},
            'label':'Guest Team preview; progression is not saved; not tested on physical iPhone.'},
            ensure_ascii=False,indent=2)+'\n').encode()

def inventory(p):
    return {f'preview/{SOURCE}/{n}':h for n,h in
            ({k:v['sha256'] for k,v in p['physical'].items()}|{'PREVIEW_MANIFEST.json':sha(manifest(p))}).items()}

def reviewed_pin(q,data,donor,loader,notice_tree):
    prior.validate_pin(q)
    require(q.get('kind')=='team' and q['source_commit']==SOURCE and q['workflow_run_id']==RUN,'Wrong exact candidate')
    require(sha(donor['index.pck'])==prior.DONOR_PCK,'Wrong full donor pack')
    cooked, delta=render_candidate(prior.archive(data,q),donor,loader,notice_tree)
    return {'logical':q,'physical':{n:prior.pin_bytes(b) for n,b in cooked.items()},'donor':prior.DONOR,'delta':delta}

def stage(root,fetch=prior.received_archive):
    root=Path(root)
    p=get_pin()
    require(BASE.is_file() and not BASE.is_symlink(),'Missing retained bytes receipt')
    base=BASE.read_bytes()
    require(sha(base)==BASE_SHA and freeze(root)==base,'Retained bytes differ')
    q=p['logical']
    old=root/'preview'/prior.DONOR
    donor={n:(old/n).read_bytes() for n in prior.SHARED|{'index.pck'}}
    require(sha(donor['index.pck'])==prior.DONOR_PCK,'Wrong full 834 donor pack')
    legal={n:(root/'preview'/NOTICE_DIR/n).read_bytes() for n in REUSED_NOTICES}
    cooked,delta=render_candidate(prior.archive(fetch(q['archive_url']),q),donor,Path('compact-loader.js').read_bytes(),legal)
    require({n:prior.pin_bytes(b) for n,b in cooked.items()}==p['physical'] and delta==p['delta'],'Unreviewed reconstructed bytes')
    cooked['PREVIEW_MANIFEST.json']=manifest(p)
    dest=root/'preview'/SOURCE
    require(not dest.exists() and not dest.is_symlink(),'Team training route already exists')
    added={f'preview/{SOURCE}/{n}':(len(b),sha(b)) for n,b in cooked.items()}
    require(BASE_SIZE+sum(n for n,_ in added.values())<prior.LIMIT_SITE,'Strict Pages cap exceeded')
    with tempfile.TemporaryDirectory(dir=root.parent,prefix='compact-training-') as tmp:
        candidate=Path(tmp)/SOURCE
        for n,b in cooked.items():
            f=candidate/n
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b)
        require(freeze(root)==base and not dest.exists() and not dest.is_symlink(),'Retained tree changed during staging')
        candidate.rename(dest)
    confirm(base,BASE_SHA,SOURCE,added,stable_snapshot(root))
