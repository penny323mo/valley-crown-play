"""Immutable Team home-visibility preview. Disabled until real artifact locks exist."""
from pathlib import Path
import json
import tempfile
import compact_team as prior
from freeze382 import compare_append, freeze, SIZE

SOURCE='9e3f879d8996296d4a95019b824b29814621b105'
RUN=50775730871
PIN=Path('compact-team-home.json')
PIN_SHA='b4efda626e334d63dcf82f1ead0801224308def9735092ee182ea7303f49dfec'
ARTIFACT=17427691011
RAW_SHA='8b3e1eb54834a09789d60e4ccc8d611d7d04757cd80ffa9fddbc59d85a912189'
BASE=Path('retained-382.json')
BASE_SHA='c5ac18a65564c0ec65a73519decd2daf6932219a5ba64650bd29cc6f7b0cf3f7'
require=prior.require
sha=prior.sha

def get_pin():
    require(PIN_SHA and ARTIFACT and RAW_SHA,'Reviewed Team home build not locked')
    require(PIN.is_file() and not PIN.is_symlink() and PIN.stat().st_size<32000,'Missing regular Team home pin')
    data=PIN.read_bytes()
    require(sha(data)==PIN_SHA,'Wrong Team home pin digest')
    p=prior.json_unique(data)
    require(set(p)=={'logical','physical','donor','delta'},'Unexpected Team home pin shape')
    q=p['logical']
    prior.validate_pin(q)
    require((q['kind'],q['source_commit'],q['workflow_run_id'],q['source_artifact_id'],q['source_artifact_sha256'])
            ==('team',SOURCE,RUN,ARTIFACT,RAW_SHA),'Wrong Team home CI identity')
    require(p['donor']==prior.DONOR and set(p['physical'])==prior.PHYSICAL,'Wrong Team home deployment shape')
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
    require(not dest.exists() and not dest.is_symlink(),'Team home route already exists')
    added={f'preview/{SOURCE}/{n}':(len(b),sha(b)) for n,b in cooked.items()}
    require(SIZE+sum(n for n,_ in added.values())<prior.LIMIT_SITE,'Strict Pages cap exceeded')
    with tempfile.TemporaryDirectory(dir=root.parent,prefix='compact-home-') as tmp:
        candidate=Path(tmp)/SOURCE
        for n,b in cooked.items():
            f=candidate/n
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b)
        require(freeze(root)==base and not dest.exists() and not dest.is_symlink(),'Retained tree changed during staging')
        candidate.rename(dest)
    compare_append(root,base,BASE_SHA,SOURCE,added)
