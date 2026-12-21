"""Prototype append gate. Does not choose a candidate or publish."""
import hashlib
import json
from pathlib import Path
import re
import sys
from preview import stable_snapshot, require

N=382
SIZE=891_337_804
CAP=900_000_000
DONOR='834cb7d3bbe1afd712ff7568d7c3791c6fdc7afb'

def freeze(root):
    snap=stable_snapshot(root)
    require(len(snap)==N and sum(n for n,_ in snap.values())==SIZE,'Unexpected retained Pages totals')
    return (json.dumps(snap,sort_keys=True,separators=(',',':'))+'\n').encode()

def compare_append(root, frozen, frozen_sha, new_source, added):
    """Validate exact retained bytes and only the independently pinned new edition."""
    require(re.fullmatch('[0-9a-f]{40}',new_source) is not None,'Expected exact source SHA')
    require(hashlib.sha256(frozen).hexdigest()==frozen_sha,'Wrong frozen retained receipt')
    old={p:tuple(v) for p,v in json.loads(frozen).items()}
    require(len(old)==N and sum(n for n,_ in old.values())==SIZE,'Invalid retained totals')
    prefix=f'preview/{new_source}/'
    require(not any(k.startswith(prefix) for k in old),'Source already retained')
    require(len(added)==18 and all(k.startswith(prefix) for k in added),'Wrong appended namespace/inventory')
    require(SIZE+sum(n for n,_ in added.values())<CAP,'Exceeded strict Pages cap')
    require(stable_snapshot(root)==old|added,'Retained or candidate contents mismatch')

if __name__=='__main__':
    sys.stdout.buffer.write(freeze(Path(sys.argv[1])))
