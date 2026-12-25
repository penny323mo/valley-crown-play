"""One reviewed HUD release append, preserving every existing 455 path.
No deployment or source mutation here. GitHub Pages workflow calls only
after separately reviewed approved-hud.json, exact browser and raw pins.
"""
import base64,hashlib,json,os,pathlib,re,subprocess,sys,tempfile,urllib.request
ROOT=pathlib.Path("_site");D=pathlib.Path(__file__).resolve().parent
CAP=900_000_000;OLD_COUNT=455;OLD_BYTES=899_974_022
SOURCE="7a06dd8d7de5ea746d321516bf67e421629e6fc5"
ASSET_COMMIT="7c1abf8b6190b8f764e2be248b8e1c399cdc1b7d"
PACK="177e1b8fcfce0c9b15d63af8f75c7ac4c9390c5c1a199bc3906c9578cfee354f";PACK_BYTES=51_478_004
ORIGIN="https://penny323mo.github.io";ROUTE=f"preview/{SOURCE}/index.html"
RAW=f"https://raw.githubusercontent.com/penny323mo/valley-crown/{ASSET_COMMIT}/release-artifacts/vc-{PACK[:16]}/index.pck"
LOADER_HASH="fead2d412ac9088e0d79a5c73ff78ce3a36619afd77ce919af184a35ce162cee";LOADER_BYTES=10207
LOADER_ROUTE=f"shared/{LOADER_HASH[:16]}.js";SRI="sha256-"+base64.b64encode(bytes.fromhex(LOADER_HASH)).decode()
def sha(b):return hashlib.sha256(b).hexdigest()
def snapshot():
    data={}
    for f in ROOT.rglob("*"):
        assert not f.is_symlink(),str(f)
        if f.is_file():data[f.relative_to(ROOT).as_posix()]=[f.stat().st_size,sha(f.read_bytes())]
    return data
def fetch(url,limit,origin=None):
    headers={"User-Agent":"Valley Crown immutable release verification","Cache-Control":"no-cache"}
    if origin:headers["Origin"]=origin
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=120) as r:
        assert r.status==200 and r.geturl()==url
        b=r.read(limit+1);assert len(b)<=limit
        return b,r.headers
def verify_raw():
    b,h=fetch(RAW,PACK_BYTES,ORIGIN)
    assert len(b)==PACK_BYTES and sha(b)==PACK and h.get("Access-Control-Allow-Origin")=="*"
    assert h.get_content_type() in {"application/octet-stream","application/x-godot-pack"}
def pins():
    p=json.loads((D/"approved-hud.json").read_text())
    # This approval is only to make an immutable qualification preview
    # reachable. Prior actual HUD scopes were partial; clean real public
    # audio/network/save qualification is still required before promotion.
    want={'schema': 'vc-hud-177e-scoped-qualification-preview-v1', 'source': '7a06dd8d7de5ea746d321516bf67e421629e6fc5', 'asset_commit': '7c1abf8b6190b8f764e2be248b8e1c399cdc1b7d', 'raw_url': 'https://raw.githubusercontent.com/penny323mo/valley-crown/7c1abf8b6190b8f764e2be248b8e1c399cdc1b7d/release-artifacts/vc-177e1b8fcfce0c9b/index.pck', 'pack_sha256': '177e1b8fcfce0c9b15d63af8f75c7ac4c9390c5c1a199bc3906c9578cfee354f', 'pack_bytes': 51478004, 'launcher_sha256': 'c789055399a8c1942cf270a67710bffe7e58d463516bcbb8ed51e9437a370c2c', 'launcher_bytes': 795, 'loader_sha256': 'fead2d412ac9088e0d79a5c73ff78ce3a36619afd77ce919af184a35ce162cee', 'loader_bytes': 10207, 'combined_partial_receipt_sha256': '3e568738ae2098b397c29fe38af274199f9e99f458fa02560a27adc9e613b45e', 'http_partial_receipt_sha256': '4c64e3f3c77684ce7326ba4468d8b9360a80df33b01d637a8ace0a25fdd0f4a8', 'private_partial_receipt_sha256': 'b553d7cbaffa6ec2e0422e892c678a58e891a020e8f547ed6f4181ad92a72cad', 'shared_loader_actual_matrix_sha256': '861ef4fd65d0ea56e3b45d54ee0d680b6c15874c784c983b45859de8ea15e0df', 'raw_receipt_sha256': '09d32ae289527767c5642bf6473c3e18c912873247e146e7d876d7e4f1ac65b2', 'independent_raw_proof_sha256': 'cc3216f96ab80c7050172f130dd9ec055443ba12bcd5bd3cc1aa50a11c591a76', 'public_browser_pending': True, 'user_promotion_authorized': False, 'scope': 'separate additive immutable HUD qualification preview only; clean actual public audio/network/save test still required'}
    assert p==want and p["public_browser_pending"] is True and p["user_promotion_authorized"] is False
    assert p["source"]==SOURCE and p["asset_commit"]==ASSET_COMMIT and p["raw_url"]==RAW and p["pack_sha256"]==PACK and p["pack_bytes"]==PACK_BYTES
    blob=(D/"launcher.html").read_bytes();loader=(D/"loader-v1.js").read_bytes()
    assert len(blob)==p["launcher_bytes"] and sha(blob)==p["launcher_sha256"] and len(blob)<1000
    assert len(loader)==p["loader_bytes"]==LOADER_BYTES and sha(loader)==p["loader_sha256"]==LOADER_HASH
    cfg=re.findall(rb'<script id="release-pin" type="application/json">(\{[^<>]*\})</script>',blob);assert len(cfg)==1
    want={"bytes":PACK_BYTES,"commit":ASSET_COMMIT,"format":"vc-v1","mode":"guarded","sha256":PACK}
    assert json.loads(cfg[0])==want and cfg[0]==json.dumps(want,separators=(",",":")).encode()
    script=('<script defer src="/valley-crown-play/'+LOADER_ROUTE+'" integrity="'+SRI+'" crossorigin="anonymous"></script>').encode()
    assert blob.count(script)==1 and blob.count(b"<script")==2
    return p,{ROUTE:blob,LOADER_ROUTE:loader}
def stage():
    p,files=pins();before=snapshot();size=sum(v[0] for v in before.values())
    print(json.dumps({"verified_existing_count":len(before),"verified_existing_bytes":size,"expected_count":OLD_COUNT,"expected_bytes":OLD_BYTES}),flush=True)
    assert len(before)==OLD_COUNT and size==OLD_BYTES
    assert not any(k in before or (ROOT/k).exists() for k in files)
    assert size+sum(map(len,files.values()))<CAP
    # Actual current raw body readback before adding any stage file.
    verify_raw()
    for k,b in files.items():
        target=ROOT/k;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
    after=snapshot();assert len(after)==len(before)+len(files) and all(after[k]==v for k,v in before.items())
    assert all(after[k]==[len(b),sha(b)] for k,b in files.items()) and sum(v[0] for v in after.values())<CAP
    print(json.dumps({"prior_files":OLD_COUNT,"prior_bytes":OLD_BYTES,"new_paths":sorted(files),"new_bytes":sum(map(len,files.values())),"total_bytes":sum(v[0] for v in after.values()),"all_previous_bytes_unchanged":True}))
def verify_public():
    p,files=pins();before=snapshot();assert all((ROOT/k).read_bytes()==b for k,b in files.items())
    # Existing verifier recursively checks exact ordinary/guarded and legacy.
    # Move only the newly staged HUD paths to temporary local directory.
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tm:
        removed=[]
        try:
            for n,k in enumerate(files):
                target=ROOT/k;tmp=pathlib.Path(tm)/str(n);os.replace(target,tmp);removed.append((tmp,target))
            subprocess.run([sys.executable,"split-r025-guarded/stage_guarded.py","verify-public"],check=True)
        finally:
            for tmp,target in removed:os.replace(tmp,target)
    assert snapshot()==before
    for k,b in files.items():
        public,h=fetch(ORIGIN+"/valley-crown-play/"+k,len(b));assert public==b
        assert h.get_content_type() in ({"text/html"} if k==ROUTE else {"application/javascript","text/javascript"})
    verify_raw()
    print(json.dumps({"new_public_url":ORIGIN+"/valley-crown-play/"+ROUTE,"launcher_sha256":sha(files[ROUTE]),"raw_pack_sha256":PACK,"old_ordinary_guarded_verifier":"PASS","new_public_files":"PASS","browser_verification":"SEPARATE_PENDING_CLEAN_PUBLIC","user_promotion_authorized":False}))
if __name__=="__main__":
    assert len(sys.argv)==2
    {"stage":stage,"verify-public":verify_public}[sys.argv[1]]()
