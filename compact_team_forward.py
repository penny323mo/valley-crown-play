"""Immutable Team forward-visibility preview. Disabled until real artifact locks exist."""
from pathlib import Path
import json
import tempfile
import compact_team as prior
from freeze418 import compare_append, freeze, SIZE

SOURCE='8d9aadbf3fa9969d3cf40bc0c4d1df2f9c2bdf9a'
RUN=50786472231
PIN=Path('compact-team-forward.json')
PIN_SHA='59eba8135152a24190f7dc4ee6d7e63db4ce6525e1a9b971ebca36bdf01b917b'
ARTIFACT=17432766512
RAW_SHA='e9a78482f96dd095960d246631ffed8397320e98ba57359cfcedfc49792a5631'
BASE=Path('retained-418.json')
BASE_SHA='2d4fc2b5cd5d86851f4ece6a1e31b48f75388f89e3aecd085dd907ab3755f284'
require=prior.require
sha=prior.sha

def get_pin():
    require(PIN_SHA and ARTIFACT and RAW_SHA,'Reviewed Team forward build not locked')
    require(PIN.is_file() and not PIN.is_symlink() and PIN.stat().st_size<32000,'Missing regular Team forward pin')
    data=PIN.read_bytes()
    require(sha(data)==PIN_SHA,'Wrong Team forward pin digest')
    p=prior.json_unique(data)
    require(set(p)=={'logical','physical','donor','delta'},'Unexpected Team forward pin shape')
    q=p['logical']
    prior.validate_pin(q)
    require((q['kind'],q['source_commit'],q['workflow_run_id'],q['source_artifact_id'],q['source_artifact_sha256'])
            ==('team',SOURCE,RUN,ARTIFACT,RAW_SHA),'Wrong Team forward CI identity')
    require(p['donor']==prior.DONOR and set(p['physical'])==prior.PHYSICAL,'Wrong Team forward deployment shape')
    return p

def manifest(p):
    q=p['logical']
    return (json.dumps({'kind':'team-compact-v1','source_commit':SOURCE,'donor_source_commit':prior.DONOR,
            'raw_ci_artifact_sha256':q['source_artifact_sha256'],'raw_team_receipt_sha256':q['smoke_sha256'],
            'clean_files_sha256':q['files_sha256'],'served_files':p['physical'],'pack_checks':p['delta'],
            'label':'Guest Team preview; progression is not saved; not tested on physical iPhone.'},
            ensure_ascii=False,indent=2)+'\n').encode()

def inventory(p):
    return {f'preview/{SOURCE}/{n}':h for n,h in
            ({k:v['sha256'] for k,v in p['physical'].items()}|{'PREVIEW_MANIFEST.json':sha(manifest(p))}).items()}

def reviewed_pin(q,data,donor,loader):
    prior.validate_pin(q)
    require(q.get('kind')=='team' and q['source_commit']==SOURCE and q['workflow_run_id']==RUN,'Wrong exact candidate')
    require(sha(donor['index.pck'])==prior.DONOR_PCK,'Wrong full donor pack')
    cooked, delta=prior.derive(prior.archive(data,q),donor,loader)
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
    cooked,delta=prior.derive(prior.archive(fetch(q['archive_url']),q),donor,Path('compact-loader.js').read_bytes())
    require({n:prior.pin_bytes(b) for n,b in cooked.items()}==p['physical'] and delta==p['delta'],'Unreviewed reconstructed bytes')
    cooked['PREVIEW_MANIFEST.json']=manifest(p)
    dest=root/'preview'/SOURCE
    require(not dest.exists() and not dest.is_symlink(),'Team forward route already exists')
    added={f'preview/{SOURCE}/{n}':(len(b),sha(b)) for n,b in cooked.items()}
    require(SIZE+sum(n for n,_ in added.values())<prior.LIMIT_SITE,'Strict Pages cap exceeded')
    with tempfile.TemporaryDirectory(dir=root.parent,prefix='compact-forward-') as tmp:
        candidate=Path(tmp)/SOURCE
        for n,b in cooked.items():
            f=candidate/n
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b)
        require(freeze(root)==base and not dest.exists() and not dest.is_symlink(),'Retained tree changed during staging')
        candidate.rename(dest)
    compare_append(root,base,BASE_SHA,SOURCE,added)
