"""Offline/cloud CI guard for additive releases. No branch or deploy action."""
from pathlib import Path
import json,hashlib,re
from preview import stable_snapshot

BASE_N=436
BASE_SIZE=899_353_675
CAP=900_000_000

def pack(mapping):return (json.dumps(mapping,sort_keys=True,separators=(',',':'))+'\n').encode()
def freeze(root):
    s=stable_snapshot(root)
    if len(s)!=BASE_N or sum(n for n,_ in s.values())!=BASE_SIZE:raise ValueError('unexpected retained Pages totals')
    return pack(s)

def confirm(base,base_sha,source,files,new):
    if hashlib.sha256(base).hexdigest()!=base_sha:raise ValueError('wrong frozen inventory')
    old={p:tuple(v) for p,v in json.loads(base).items()}
    if len(old)!=BASE_N or sum(n for n,_ in old.values())!=BASE_SIZE:raise ValueError('wrong retained scope')
    if re.fullmatch(r'[0-9a-f]{40}',source) is None:raise ValueError('not an exact source commit')
    prefix=f'preview/{source}/'
    if any(p.startswith(prefix) for p in old):raise ValueError('cannot modify any published route')
    if len(files)!=17 or any(not p.startswith(prefix) for p in files):raise ValueError('unapproved new paths')
    if BASE_SIZE+sum(n for n,_ in files.values())>=CAP:raise ValueError('strict Pages cap exceeded')
    if new!=old|files:raise ValueError('retained bytes or new candidate differ')
