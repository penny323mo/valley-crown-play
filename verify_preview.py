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
from preview import load_preview_pins

pins = load_preview_pins()
assert pins, "Expected at least one preview pin"
routes = [("preview/" + pin["source_commit"] + "/", pin) for pin in pins]
from compact_realm import compact_inventory, get_pin, SOURCE as COMPACT_SOURCE
compact_files = compact_inventory(get_pin())
from compact_team import compact_inventory as team_inventory, get_pin as get_team_pin, SOURCE as TEAM_SOURCE
team_files = team_inventory(get_team_pin())
assert not set(compact_files).intersection(team_files), "Compact preview routes overlap"

from compact_team_home import inventory as home_inventory, get_pin as get_home_pin, SOURCE as HOME_SOURCE
home_files = home_inventory(get_home_pin())
assert not (set(home_files) & (set(compact_files) | set(team_files)))

from compact_team_midgame import inventory as midgame_inventory, get_pin as get_midgame_pin, SOURCE as MIDGAME_SOURCE
midgame_files = midgame_inventory(get_midgame_pin())
assert not (set(midgame_files) & (set(compact_files) | set(team_files) | set(home_files)))

from compact_team_forward import inventory as forward_inventory, get_pin as get_forward_pin, SOURCE as FORWARD_SOURCE
forward_files = forward_inventory(get_forward_pin())
assert not (set(forward_files) & (set(compact_files) | set(team_files) | set(home_files) | set(midgame_files)))

from compact_team_training import inventory as training_inventory, get_pin as get_training_pin, SOURCE as TRAINING_SOURCE
training_files = training_inventory(get_training_pin())
assert not (set(training_files) & (set(compact_files) | set(team_files) | set(home_files) | set(midgame_files) | set(forward_files)))

def sha_file(path):
    assert path.is_file() and not path.is_symlink(), str(path)
    return {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

def stage():
    extra = {prefix + name for prefix, pin in routes
             for name in set(pin["files_sha256"]) | {"PREVIEW_MANIFEST.json"}}
    extra.update(compact_files)
    extra.update(team_files)
    extra.update(home_files)
    extra.update(midgame_files)
    extra.update(forward_files)
    extra.update(training_files)
    all_paths = {p.relative_to(ROOT).as_posix(): sha_file(p) for p in ROOT.rglob("*") if p.is_file()}
    assert len(baseline) == 52 and set(all_paths) == set(baseline) | extra
    assert all(all_paths[n] == info for n, info in baseline.items()), "Stable Pages files changed before deploy"
    for prefix, pin in routes:
        assert all(all_paths[prefix+n]["sha256"] == digest for n, digest in pin["files_sha256"].items())
    assert all(all_paths[n]["sha256"] == h for n,h in compact_files.items())
    assert all(all_paths[n]["sha256"] == h for n,h in team_files.items())
    assert all(all_paths[n]["sha256"] == h for n,h in home_files.items())
    assert all(all_paths[n]["sha256"] == h for n,h in midgame_files.items())
    assert all(all_paths[n]["sha256"] == h for n,h in forward_files.items())
    assert all(all_paths[n]["sha256"] == h for n,h in training_files.items())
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
    print(json.dumps({"public_origin":urlsplit(BASE).netloc,
                      "source_commit":pins[0]["source_commit"],
                      "source_commits":[pin["source_commit"] for pin in pins]+[COMPACT_SOURCE,TEAM_SOURCE,HOME_SOURCE,MIDGAME_SOURCE,FORWARD_SOURCE,TRAINING_SOURCE],
                      "compact_verified":sum(n in compact_files for n in paths),
                      "compact_team_verified":sum(n in team_files for n in paths),
                      "stable_verified":sum(n in baseline for n in paths),
                      "preview_verified":sum(n in extras for n in paths),
                      "preview_verified_by_commit":{pin["source_commit"]:sum(n.startswith(prefix) for n in paths)
                                                    for prefix, pin in routes}|{COMPACT_SOURCE:sum(n in compact_files for n in paths), TEAM_SOURCE:sum(n in team_files for n in paths), HOME_SOURCE:sum(n in home_files for n in paths), MIDGAME_SOURCE:sum(n in midgame_files for n in paths), FORWARD_SOURCE:sum(n in forward_files for n in paths), TRAINING_SOURCE:sum(n in training_files for n in paths)}}))
