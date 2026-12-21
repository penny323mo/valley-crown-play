"""Immutable Team midgame-visibility preview. Disabled until real artifact locks exist."""
from pathlib import Path
import json
import tempfile
import compact_team as prior
from freeze400 import compare_append, freeze, SIZE

SOURCE='a2a957f3d546d9cfa19be074a4dac96731a0e926'
RUN=50779921712
PIN=Path('compact-team-midgame.json')
PIN_SHA='60e53c29be238c7554c3f19837668012140763e1adb4f930667d7980478421cd'
ARTIFACT=17428293517
RAW_SHA='4fa106de63731bd398d93860234b272ec3a6d29e304aeaffb0630b8ca84dd96c'
BASE=Path('retained-400.json')
BASE_SHA='318b6b82e31b16ec59946032753604a66f37c3f5a3df21e6a37dd88a57d1d975'
require=prior.require
sha=prior.sha

def get_pin():
    require(PIN_SHA and ARTIFACT and RAW_SHA,'Reviewed Team midgame build not locked')
    require(PIN.is_file() and not PIN.is_symlink() and PIN.stat().st_size<32000,'Missing regular Team midgame pin')
    data=PIN.read_bytes()
    require(sha(data)==PIN_SHA,'Wrong Team midgame pin digest')
    p=prior.json_unique(data)
    require(set(p)=={'logical','physical','donor','delta'},'Unexpected Team midgame pin shape')
    q=p['logical']
    prior.validate_pin(q)
    require((q['kind'],q['source_commit'],q['workflow_run_id'],q['source_artifact_id'],q['source_artifact_sha256'])
            ==('team',SOURCE,RUN,ARTIFACT,RAW_SHA),'Wrong Team midgame CI identity')
    require(p['donor']==prior.DONOR and set(p['physical'])==prior.PHYSICAL,'Wrong Team midgame deployment shape')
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
    require(not dest.exists() and not dest.is_symlink(),'Team midgame route already exists')
    added={f'preview/{SOURCE}/{n}':(len(b),sha(b)) for n,b in cooked.items()}
    require(SIZE+sum(n for n,_ in added.values())<prior.LIMIT_SITE,'Strict Pages cap exceeded')
    with tempfile.TemporaryDirectory(dir=root.parent,prefix='compact-midgame-') as tmp:
        candidate=Path(tmp)/SOURCE
        for n,b in cooked.items():
            f=candidate/n
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b)
        require(freeze(root)==base and not dest.exists() and not dest.is_symlink(),'Retained tree changed during staging')
        candidate.rename(dest)
    compare_append(root,base,BASE_SHA,SOURCE,added)
