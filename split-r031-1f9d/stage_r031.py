"""R031 append only: one immutable bounded launcher and one v2 loader.
The previous v1 loader and all old 459 payloads remain byte-exact.
"""
import base64,hashlib,json,os,pathlib,re,subprocess,sys,tempfile,urllib.request
ROOT=pathlib.Path("_site");D=pathlib.Path(__file__).resolve().parent
CAP=900_000_000;OLD_COUNT=459;OLD_BYTES=899_986_614
SOURCE="6142a3fa5445af90743840cf45f6b794ae3428fe";TREE="f3335748715c654b845811d9f9a5a98e1a86cc02";COMMIT="543dc0e720831738c26ed28a757bb7a5eb6c26fd"
PACK="1f9dfbf1286f190a5668a200e04d90968c8e7fda61b5ea081ec60bfa084e1d45";PACK_BYTES=51_556_024
ORIGIN="https://penny323mo.github.io";ROUTE=f"preview/{SOURCE}/index.html"
RAW=f"https://raw.githubusercontent.com/penny323mo/valley-crown/{COMMIT}/release-artifacts/vc-{PACK[:16]}/index.pck"
LOADER_HASH="f08dbf3a7e6a26ab2e11045da729805211410136526f5b5f70f7f207f561d407";LOADER_BYTES=8612
LOADER_ROUTE=f"shared/{LOADER_HASH[:16]}.js";SRI="sha256-"+base64.b64encode(bytes.fromhex(LOADER_HASH)).decode()
OLD_LOADER_HASH="fead2d412ac9088e0d79a5c73ff78ce3a36619afd77ce919af184a35ce162cee";OLD_LOADER_BYTES=10207
OLD_LOADER_ROUTE=f"shared/{OLD_LOADER_HASH[:16]}.js"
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
    p=json.loads((D/"approved-r031.json").read_text())
    assert p["schema"]=="vc-r031-bounded-qualification-preview-v1" and p["source"]==SOURCE and p["source_tree"]==TREE
    assert p["asset_commit"]==COMMIT and p["raw_url"]==RAW and p["pack_sha256"]==PACK and p["pack_bytes"]==PACK_BYTES
    assert p["loader_sha256"]==LOADER_HASH and p["loader_bytes"]==LOADER_BYTES
    assert p["prior_loader_sha256"]==OLD_LOADER_HASH and p["prior_loader_bytes"]==OLD_LOADER_BYTES
    assert p["actual_2p_receipt_sha256"]=="fa5a716b93360be0e3354b59c17f43478c530a7d02d3d67eec2296f93e6714fc"
    assert p["actual_native_receipt_sha256"]=="9d7a15fd7260e3c82fb72dfc808ca0080ebc88e1fca6da0b55278af5d187fe5f"
    assert p["raw_receipt_sha256"]==p["independent_raw_proof_sha256"]=="106df5ec624c73066bd04f167473a8244b758da6d0509e7bdb276a9f42703619"
    assert p["shared_loader_v2_actual_matrix_sha256"]=="ce5ad705f7ba5bff4f0d654f5ddffbdc7c33a20bac57c992320cabb3002bf271"
    assert p["shared_loader_v2_contract_sha256"]=="afe6a43fdb0b01032eead1942186b9f89bdfd6283f8a8452f365e26baaeb9ff5"
    assert p["public_browser_pending"] is True and p["user_promotion_authorized"] is False and p["local_browser_only"] is True
    assert p["local_pck_abort_warnings"]==2 and p["actual_bounded_renewal_proof_count"]==0
    blob=(D/"launcher.html").read_bytes();loader=(D/"loader-v2.js").read_bytes()
    assert len(blob)==p["launcher_bytes"]==795 and sha(blob)==p["launcher_sha256"]=="09e646b917da0446b7e969d5f0e5e4c52fc8c40b2f5c598e284c49f4e0714dca"
    assert len(loader)==LOADER_BYTES and sha(loader)==LOADER_HASH
    cfg=re.findall(rb'<script id="release-pin" type="application/json">(\{[^<>]*\})</script>',blob);assert len(cfg)==1
    want={"bytes":PACK_BYTES,"commit":COMMIT,"format":"vc-v1","mode":"bounded","sha256":PACK}
    assert json.loads(cfg[0])==want and cfg[0]==json.dumps(want,separators=(",",":")).encode()
    script=('<script defer src="/valley-crown-play/'+LOADER_ROUTE+'" integrity="'+SRI+'" crossorigin="anonymous"></script>').encode()
    assert blob.count(script)==1 and blob.count(b"<script")==2
    return p,blob,loader
def stage():
    p,b,l=pins();before=snapshot();size=sum(v[0] for v in before.values())
    print(json.dumps({"actual_prior_count":len(before),"actual_prior_bytes":size,"expected_count":OLD_COUNT,"expected_bytes":OLD_BYTES}),flush=True)
    assert len(before)==OLD_COUNT and size==OLD_BYTES and before[OLD_LOADER_ROUTE]==[OLD_LOADER_BYTES,OLD_LOADER_HASH]
    assert ROUTE not in before and LOADER_ROUTE not in before and not (ROOT/ROUTE).exists() and not (ROOT/LOADER_ROUTE).exists()
    assert size+len(b)+len(l)<CAP
    verify_raw()
    target=ROOT/ROUTE;target.parent.mkdir(parents=True,exist_ok=False);target.write_bytes(b)
    loader=ROOT/LOADER_ROUTE;assert loader.parent.is_dir();loader.write_bytes(l)
    after=snapshot();assert len(after)==OLD_COUNT+2 and all(after[k]==v for k,v in before.items()) and after[ROUTE]==[len(b),sha(b)] and after[LOADER_ROUTE]==[len(l),sha(l)]
    assert sum(v[0] for v in after.values())<CAP
    print(json.dumps({"all_previous_bytes_unchanged":True,"new_path":ROUTE,"new_loader_path":LOADER_ROUTE,"prior_v1_loader_unchanged":True,"new_bytes":len(b)+len(l),"total_bytes":size+len(b)+len(l),"remaining":CAP-size-len(b)-len(l)}))
def verify_public():
    p,b,l=pins();before=snapshot();target=ROOT/ROUTE;loader=ROOT/LOADER_ROUTE
    assert target.read_bytes()==b and loader.read_bytes()==l
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tm:
        tmp=pathlib.Path(tm)/"r031.html";other=pathlib.Path(tm)/"r031-loader.js";os.replace(target,tmp);os.replace(loader,other)
        try:subprocess.run([sys.executable,"split-r030-761a/stage_r030.py","verify-public"],check=True)
        finally:os.replace(tmp,target);os.replace(other,loader)
    assert snapshot()==before
    public,h=fetch(ORIGIN+"/valley-crown-play/"+ROUTE,len(b));assert public==b and h.get_content_type()=="text/html"
    public,h=fetch(ORIGIN+"/valley-crown-play/"+LOADER_ROUTE,len(l));assert public==l and h.get_content_type() in {"application/javascript","text/javascript"}
    public,h=fetch(ORIGIN+"/valley-crown-play/"+OLD_LOADER_ROUTE,OLD_LOADER_BYTES);assert len(public)==OLD_LOADER_BYTES and sha(public)==OLD_LOADER_HASH
    verify_raw()
    print(json.dumps({"new_public_url":ORIGIN+"/valley-crown-play/"+ROUTE,"launcher_sha256":sha(b),"raw_pack_sha256":PACK,"previous_full_public_verifier":"PASS","v1_loader_unchanged":"PASS","v2_loader_public":"PASS","new_public_file":"PASS","browser_verification":"SEPARATE_PENDING_CLEAN_PUBLIC","user_promotion_authorized":False}))
if __name__=="__main__":
    assert len(sys.argv)==2
    {"stage":stage,"verify-public":verify_public}[sys.argv[1]]()
