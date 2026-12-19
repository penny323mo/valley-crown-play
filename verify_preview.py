"""Check the untouched stable release and read back all served preview bytes."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import time
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

ROOT = Path("_site")
BASE = "https://penny323mo.github.io/valley-crown-play/"
baseline = json.loads(Path("stable-before-files.json").read_text())["files"]
pin = json.loads(Path("preview-release.json").read_text())
preview = "preview/" + pin["source_commit"] + "/"

def sha_file(path):
    assert path.is_file() and not path.is_symlink(), str(path)
    return {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

def stage():
    extra = {preview + name for name in pin["files_sha256"]}
    extra.add(preview + "PREVIEW_MANIFEST.json")
    all_paths = {p.relative_to(ROOT).as_posix(): sha_file(p) for p in ROOT.rglob("*") if p.is_file()}
    assert len(baseline) == 52 and set(all_paths) == set(baseline) | extra
    assert all(all_paths[n] == info for n, info in baseline.items()), "Stable Pages files changed before deploy"
    assert all(all_paths[preview+n]["sha256"] == sha for n, sha in pin["files_sha256"].items())
    print(f"Stable files unchanged: {len(baseline)}; new preview files: {len(extra)}")
    return all_paths, extra

def read_one(item):
    path, expected = item
    uri = BASE + quote(path, safe="/")
    failure = None
    for i in range(5):
        try:
            req = Request(uri, headers={"Cache-Control":"no-cache","User-Agent":"Valley Crown exact public verification"})
            with urlopen(req, timeout=24) as resp:
                assert resp.status == 200 and resp.geturl() == uri
                if path.endswith(".wasm"):
                    assert resp.headers.get_content_type() == "application/wasm"
                data = resp.read(expected["bytes"] + 1)
            assert len(data) == expected["bytes"] and hashlib.sha256(data).hexdigest() == expected["sha256"]
            return path
        except Exception as error:
            failure = error
            time.sleep(2*(i+1))
    raise RuntimeError(f"Public bytes unavailable or mismatching: {path}") from failure

data, extras = stage()
if "--public" in sys.argv:
    # .nojekyll controls the build, not a required public route.
    targets = [(n,v) for n,v in data.items() if not n.endswith(".nojekyll")]
    with ThreadPoolExecutor(max_workers=6) as pool:
        paths = list(pool.map(read_one, targets))
    print(json.dumps({"public_origin":urlsplit(BASE).netloc,"source_commit":pin["source_commit"],"stable_verified":sum(n in baseline for n in paths),"preview_verified":sum(n in extras for n in paths)}))
