"""Opt-in, isolated and immutable Frontier preview. Never rewrites stable files."""
import hashlib
import io
import json
import math
from pathlib import Path
import re
import stat
import tempfile
import urllib.request
import zipfile

SHA = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
RELEASE_PREFIX = "https://github.com/penny323mo/valley-crown/releases/download/"
LIMIT_ZIP = 120_000_000
LIMIT_UNPACK = 180_000_000
LIMIT_SITE = 900_000_000
RUNTIME = set(("index.html index.js index.pck index.wasm index.png index.icon.png "
               "index.apple-touch-icon.png index.audio.position.worklet.js index.audio.worklet.js").split())
NOTICES = {"notices/" + n for n in (
    "ASSET-CREDITS.md", "LANDSCAPE-CREDITS.md", "fort-source.json", "NOTO-LICENSE.txt",
    "GODOT-LICENSE.txt", "GODOT-COPYRIGHT.txt", "kaykit-animations.txt",
    "quaternius-base.txt", "quaternius-outfits.txt", "quaternius-ual.txt", "quaternius-ual2.txt",
)}
ENGINE_NOTICE = {
    "notices/GODOT-LICENSE.txt": "b0435e3b3e4e55238f05f4b306f30524a1b2e20147810d436eaa554fa6855c80",
    "notices/GODOT-COPYRIGHT.txt": "b3330849267d56ddd3d62a513817506606c2195034411fe05859f0140bff9d8a",
}
FILES = RUNTIME | NOTICES
CRITICAL = {"index.html", "index.js", "index.pck", "index.wasm"}
RECEIPT = "production-smoke-receipt.json"
TEAM_RECEIPT = "team-web-receipt.json"
from team_preview_receipt import verify_team_receipt
FIELDS = {"source_commit", "workflow_run_id", "source_artifact_id", "source_artifact_sha256",
          "archive_url", "archive_sha256", "smoke_sha256", "files_sha256"}

def require(ok, error):
    if not ok:
        raise ValueError(error)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def json_unique(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, f"Duplicate JSON field: {k}")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs)

def release_url(commit):
    return RELEASE_PREFIX + f"frontier-preview-{commit}/frontier-preview-{commit}.zip"

def validate_pin(p):
    require(type(p) is dict and (set(p) == FIELDS or
            (set(p) == FIELDS | {"kind"} and p.get("kind") == "team")), "Unexpected preview pin fields")
    c = p["source_commit"]
    require(type(c) is str and COMMIT.fullmatch(c), "Expected full immutable source commit")
    require(p["archive_url"] == release_url(c), "Unexpected preview archive host/path")
    for k in ("workflow_run_id", "source_artifact_id"):
        require(type(p[k]) is int and p[k] > 0, "Invalid provenance ID")
    for k in ("source_artifact_sha256", "archive_sha256", "smoke_sha256"):
        require(type(p[k]) is str and SHA.fullmatch(p[k]), "Invalid exact artifact SHA256")
    f = p["files_sha256"]
    require(type(f) is dict and set(f) == FILES, "Preview files must match fixed allowlist")
    require(all(type(d) is str and SHA.fullmatch(d) for d in f.values()), "Invalid file SHA256")
    require(all(f[n] == h for n, h in ENGINE_NOTICE.items()), "Wrong official Godot 4.6.3 notices")

def verify_smoke(raw, pins):
    require(len(raw) <= 64_000 and sha(raw) == pins["smoke_sha256"], "Raw smoke receipt hash mismatch")
    r = json_unique(raw)
    if pins.get("kind") == "team":
        return verify_team_receipt(r, pins)
    require(type(r) is dict and set(r) == {"phase", "viewport", "observer", "legacySaveCanary",
              "servedSha256", "regionsChanged", "sourceCommit", "productionFiles"},
            "Unexpected smoke receipt fields")
    require(r["sourceCommit"] == pins["source_commit"], "Raw receipt is from a different source commit")
    files = r["productionFiles"]
    require(type(files) is dict and set(files) == FILES, "Raw receipt lacks exact complete file inventory")
    for name,item in files.items():
        require(type(item) is dict and set(item)=={"bytes","sha256"} and type(item["bytes"]) is int
                and 0 < item["bytes"] <= LIMIT_UNPACK and item["sha256"]==pins["files_sha256"][name],
                "Raw receipt file inventory mismatch: "+name)
    require(r["phase"] == "production-preview-boot-and-touch" and r["viewport"] == [844,390]
            and r["observer"] is False and r["legacySaveCanary"] == "unchanged; no database opened",
            "No exact raw no-observer/no-IDB pass")
    require(r["servedSha256"] == {n: pins["files_sha256"][n] for n in CRITICAL},
            "Raw browser smoke does not match production launcher and runtime bytes")
    d = r["regionsChanged"]
    require(type(d) is list and len(d)==2 and all(type(v) in (int,float) and math.isfinite(v) and
            limit < v <= 1 for v,limit in zip(d,(.18,.15))), "Raw production launch tap did not pass")
    return r

def verify_index(html):
    hits = re.findall(rb"(?m)^const GODOT_CONFIG = (\{[^\r\n]*\});$", html)
    require(len(hits) == 1, "Unknown preview launcher")
    cfg = json_unique(hits[0])
    require(cfg.get("executable") == "index" and cfg.get("persistentPaths") == []
            and not cfg.get("serviceWorker") and b"__frontierQA" not in html
            and b"__teamWebQA" not in html,
            "Launcher is not the isolated, no-persistence release")

def received_archive(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        # GitHub release redirects may target githubusercontent.com, but no header,
        # secret, credential, or user-supplied remote URL is sent by this script.
        data = response.read(LIMIT_ZIP + 1)
    require(len(data) <= LIMIT_ZIP, "Preview archive too large")
    return data

def stable_snapshot(root):
    found = {}
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink(), f"Unexpected symlink: {p}")
        if p.is_file():
            found[p.relative_to(root).as_posix()] = (p.stat().st_size, sha(p.read_bytes()))
    return found

PIN_B0_SHA256 = "09fc177e125f96ad8a1e6d8faa37de2ce06f9031f30734d52d8e7594a685297a"

PIN_CB5_SHA256 = "9650112e3e857e046e9dfdbf1417e9fa49755fcf9ad5843c26f150e16d172b44"

PIN_8B2_SHA256 = "3e821bb5e9d487fa10290451332f63fe2e61638250ed58e5eb0669a14a5af909"

def load_preview_pins(directory=Path(".")):
    """Optional ordered slots. Opening a slot cannot alter either published preview."""
    raw = []
    for name in ("preview-release.json", "preview-next.json", "preview-third.json", "preview-team.json"):
        file = directory / name
        if file.exists() or file.is_symlink():
            require(file.is_file() and not file.is_symlink() and file.stat().st_size <= 16_000,
                    "Preview pin must be a bounded regular file: " + name)
            raw.append(file.read_bytes())
        else:
            raw.append(None)
    primary, next_pin, third, team = raw
    if next_pin is not None:
        require(primary is not None and sha(primary) == PIN_B0_SHA256,
                "Adding a preview requires the exact original b0 pin bytes")
    if third is not None:
        require(primary is not None and sha(primary) == PIN_B0_SHA256
                and next_pin is not None and sha(next_pin) == PIN_CB5_SHA256,
                "Adding a third preview requires both exact published pins")
    if team is not None:
        require(all(buf is not None and sha(buf) == expected for buf, expected in zip(
            raw[:3], (PIN_B0_SHA256, PIN_CB5_SHA256, PIN_8B2_SHA256))),
            "Adding a team preview requires all three exact published pins")
    pins = []
    for i, buf in enumerate(raw):
        if buf is None:
            continue
        pin = json_unique(buf)
        require(type(pin) is dict and (pin.get("kind") == "team" if i==3 else "kind" not in pin),
                "Team receipts only belong in the fourth slot")
        pins.append(pin)
    for pin in pins:
        validate_pin(pin)
    require(len({p["source_commit"] for p in pins}) == len(pins), "Preview commits must differ")
    return pins


def stage_preview(p, root, fetch=received_archive, *, retained=None):
    validate_pin(p)
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), "Stable staging root required first")
    locked = {"index.html","play/index.html","release.json",".nojekyll"}
    require(all((root/x).is_file() for x in locked), "Stable staging is incomplete")
    # An untrusted/same-staging second selection must never clobber anything.
    preview = root / "preview"
    route = p["source_commit"]
    before = stable_snapshot(root)
    retained_files = {n: v for n, v in before.items() if n.startswith("preview/")}
    if retained is None:
        require(not preview.exists() and not preview.is_symlink(), "Preview staged already")
    else:
        require(preview.is_dir() and not preview.is_symlink()
                and 0 < len(retained) <= (3 if p.get("kind") == "team" else 2), "Retained preview list is missing")
        expected_retained = {}
        prior_routes = {route}
        for pin in retained:
            validate_pin(pin)
            prior = pin["source_commit"]
            require(prior not in prior_routes, "Retained preview route collides")
            prior_routes.add(prior)
            prefix = f"preview/{prior}/"
            expected_retained.update({prefix+n:pin["files_sha256"][n] for n in FILES})
            manifest = dict(pin, label="Preview; progression is not saved",
                            browser_acceptance="Exact raw nonpersisting Chrome smoke; not physical iPhone")
            expected_retained[prefix+"PREVIEW_MANIFEST.json"] = sha((json.dumps(manifest,indent=2)+"\n").encode())
        require(set(retained_files) == set(expected_retained)
                and all(retained_files[n][1] == h for n,h in expected_retained.items()),
                "Retained immutable preview is missing, changed or collides")
    if p.get("kind") == "team":
        require(retained is not None and len(retained)==3 and all("kind" not in q for q in retained),
                "Team archive must follow exactly three ordinary previews")
    target = preview if retained is None else preview / route
    require(not target.exists() and not target.is_symlink(), "Preview target exists")
    data = fetch(p["archive_url"])
    require(len(data) <= LIMIT_ZIP and sha(data) == p["archive_sha256"], "Preview archive hash mismatch")
    receipt_name = TEAM_RECEIPT if p.get("kind") == "team" else RECEIPT
    expected = {f"production/{n}" for n in FILES} | {receipt_name}
    with tempfile.TemporaryDirectory(prefix="frontier-preview-", dir=root.parent) as temp:
        staging = Path(temp) / "preview"
        dest = staging / route
        dest.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries = z.infolist()
            require(len(entries)==len(expected) and {i.filename for i in entries}==expected,
                    "Unknown, duplicate or path-traversing archive member")
            limit = sum(i.file_size for i in entries)
            require(limit<=LIMIT_UNPACK, "Preview extracted bytes exceed bound")
            for entry in entries:
                mode = stat.S_IFMT(entry.external_attr >> 16)
                require(not entry.is_dir() and mode in (0,stat.S_IFREG) and entry.orig_filename==entry.filename and not (entry.flag_bits & 1),
                        "Only regular unencrypted files allowed")
            smoke = verify_smoke(z.read(receipt_name), p)
            for n in sorted(FILES):
                content = z.read(f"production/{n}")
                require(bool(content) and (p.get("kind") == "team" or len(content)==smoke["productionFiles"][n]["bytes"])
                        and sha(content)==p["files_sha256"][n], "Preview byte/hash mismatch: "+n)
                if n=="index.html":
                    verify_index(content)
                file = dest / n
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(content)
        generated = dict(p, label="Preview; progression is not saved",
                         browser_acceptance=("Exact raw Chrome opening, four-seat result and restart; not physical iPhone"
                                             if p.get("kind")=="team" else "Exact raw nonpersisting Chrome smoke; not physical iPhone"))
        (dest/"PREVIEW_MANIFEST.json").write_text(json.dumps(generated,indent=2)+"\n")
        fresh = stable_snapshot(staging)
        require(bool(fresh) and set(fresh) == {f"{route}/{n}" for n in FILES | {"PREVIEW_MANIFEST.json"}},
                "Preview stage contains unexpected payload")
        require(sum(n for n,h in before.values()) + sum(n for n,h in fresh.values()) < LIMIT_SITE,
                "Pages payload exceeds size limit")
        require(stable_snapshot(root) == before and not target.exists() and not target.is_symlink(),
                "Stable or retained stage changed during preview verification")
        # Add disjoint directory exactly once, after validation; no incremental files.
        (staging if retained is None else dest).rename(target)
    after = stable_snapshot(root)
    require(after == before | {f"preview/{n}": item for n,item in fresh.items()},
            "Preview staging altered an existing file")
    print(f"Verified isolated Frontier preview /preview/{route}/; stable bytes preserved: {len(before)} files")
