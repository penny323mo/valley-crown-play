"""R032 append only: one immutable bounded tactical console launcher.
Both previous loaders and all old 462 payloads remain byte-exact.
"""
import base64,hashlib,json,os,pathlib,re,subprocess,sys,tempfile,urllib.request,urllib.error,time
ROOT=pathlib.Path("_site");D=pathlib.Path(__file__).resolve().parent
CAP=900_000_000;OLD_COUNT=462;OLD_BYTES=899_996_816
SOURCE="2f11193f060a21a07c956465f53ce65f7a8d91e6";TREE="f1a1f557d861e0a1d099066853d1c4b0b9ca0cea";COMMIT="9f456eb29ccd07887376d228002f27db9c0ed2f3"
PACK="bf27a1d42230a52ff0373cf7dca855c78d6b9b4b1f9636ddb1aab150b979a0ae";PACK_BYTES=51_576_940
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
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=120) as r:
                assert r.status==200 and r.geturl()==url
                b=r.read(limit+1);assert len(b)<=limit
                return b,r.headers
        except urllib.error.HTTPError as exc:
            # Same immutable URL, same exact byte/SHA/CORS gates. Retry
            # only bounded transient statuses. 404/integrity fail closed.
            if exc.code not in (429,502,503,504) or attempt==2:raise
            print(json.dumps({"retry_transient_http":exc.code,"attempt":attempt+1}),flush=True)
            time.sleep(4*(attempt+1))
def verify_raw():
    b,h=fetch(RAW,PACK_BYTES,ORIGIN)
    assert len(b)==PACK_BYTES and sha(b)==PACK and h.get("Access-Control-Allow-Origin")=="*"
    assert h.get_content_type() in {"application/octet-stream","application/x-godot-pack"}
def pins():
    p=json.loads((D/"approved-r032.json").read_text())
    assert p["schema"]=="vc-r032-tactical-console-bounded-qualification-preview-v1" and p["source"]==SOURCE and p["source_tree"]==TREE
    assert p["asset_commit"]==COMMIT and p["raw_url"]==RAW and p["pack_sha256"]==PACK and p["pack_bytes"]==PACK_BYTES
    assert len(PACK[:16])==16 and RAW.endswith("/vc-"+PACK[:16]+"/index.pck")
    assert p["loader_sha256"]==LOADER_HASH and p["loader_bytes"]==LOADER_BYTES
    assert p["prior_loader_sha256"]==OLD_LOADER_HASH and p["prior_loader_bytes"]==OLD_LOADER_BYTES
    assert all(p[k]==v for k,v in {'combined_scope_receipt_sha256': '31637333c317d5ea2f45bf30b856c33f98dd4597fea40e3dd8b4dcf87e9b7069', 'actual_ui_receipt_sha256': 'e8e3c48992c80de5baefb8ecb488406f256750ac162c5aa34b895e6789930294', 'actual_save_receipt_sha256': '7567dfc423aa62adb3e3c2ac21924ad277ab865984b09ef75412f00c995598f9', 'actual_bank_additive_sha256': '2a4e731e7e73c8f83e862caf0d58aa8f0f36fdca97d5f6f163fa32a5f43ae0fa', 'actual_native_206_receipt_sha256': 'e3f813fbc156b63976bb1c871209f1cd1109340c86ba3610a8f803e026ebc682', 'actual_integrated_2777_receipt_sha256': '55d2762b432a13925a17087ed657b86aaa900f83e260e59fb6bf07294559477a', 'actual_native_309_receipt_sha256': '1c91b659747d4ba29fd40b31f89ddbe3206c84b2c32fa6fc1bb989cbc9a23b87', 'actual_integrated_39_receipt_sha256': '0c47b44f681c08f53e28f34e9bc1ce6900087003da33d66eeb426dc9d52d273f', 'raw_receipt_sha256': '588ac93effab0c3834700dfeca5f42c8e4548d9b4f50eb6dad7e41d37daa80f3', 'independent_raw_proof_sha256': '9f93fb25fcd8ce09c62da4906539380faa7e4b0658a2ec80fed3c051fa401156', 'shared_loader_v2_actual_matrix_sha256': 'ce5ad705f7ba5bff4f0d654f5ddffbdc7c33a20bac57c992320cabb3002bf271', 'shared_loader_v2_contract_sha256': 'afe6a43fdb0b01032eead1942186b9f89bdfd6283f8a8452f365e26baaeb9ff5', 'actual_ci_raw_artifact': 17819161639, 'actual_ci_raw_run': 51710897374, 'actual_ci_raw_job': 159854562869}.items())
    assert p["public_browser_pending"] is True and p["user_promotion_authorized"] is False and p["local_browser_only"] is True and p["actual_scope_complete"] is True
    blob=(D/"launcher.html").read_bytes();loader=(ROOT/LOADER_ROUTE).read_bytes()
    assert len(blob)==p["launcher_bytes"]==795 and sha(blob)==p["launcher_sha256"]=="a44a3a80371851af942803a714e2e7b8e3b04222a21442db719d56e274a7664e"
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
    assert ROUTE not in before and before[LOADER_ROUTE]==[LOADER_BYTES,LOADER_HASH] and not (ROOT/ROUTE).exists()
    assert size+len(b)<CAP
    verify_raw()
    target=ROOT/ROUTE;target.parent.mkdir(parents=True,exist_ok=False);target.write_bytes(b)
    after=snapshot();assert len(after)==OLD_COUNT+1 and all(after[k]==v for k,v in before.items()) and after[ROUTE]==[len(b),sha(b)] and after[LOADER_ROUTE]==[len(l),sha(l)]
    assert sum(v[0] for v in after.values())<CAP
    print(json.dumps({"all_previous_bytes_unchanged":True,"new_path":ROUTE,"existing_v2_loader_path":LOADER_ROUTE,"prior_v1_loader_unchanged":True,"new_bytes":len(b),"total_bytes":size+len(b),"remaining":CAP-size-len(b)}))
def verify_public():
    p,b,l=pins();before=snapshot();target=ROOT/ROUTE;loader=ROOT/LOADER_ROUTE
    assert target.read_bytes()==b and loader.read_bytes()==l
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tm:
        tmp=pathlib.Path(tm)/"r032.html";os.replace(target,tmp)
        try:subprocess.run([sys.executable,"split-r035-1e6d/stage_r035.py","verify-public"],check=True)
        finally:os.replace(tmp,target)
    assert snapshot()==before
    public,h=fetch(ORIGIN+"/valley-crown-play/"+ROUTE,len(b));assert public==b and h.get_content_type()=="text/html"
    public,h=fetch(ORIGIN+"/valley-crown-play/"+LOADER_ROUTE,len(l));assert public==l and h.get_content_type() in {"application/javascript","text/javascript"}
    public,h=fetch(ORIGIN+"/valley-crown-play/"+OLD_LOADER_ROUTE,OLD_LOADER_BYTES);assert len(public)==OLD_LOADER_BYTES and sha(public)==OLD_LOADER_HASH
    verify_raw()
    print(json.dumps({"new_public_url":ORIGIN+"/valley-crown-play/"+ROUTE,"launcher_sha256":sha(b),"raw_pack_sha256":PACK,"previous_full_public_verifier":"PASS","v1_loader_unchanged":"PASS","v2_loader_public":"PASS","new_public_file":"PASS","browser_verification":"SEPARATE_PENDING_CLEAN_PUBLIC","user_promotion_authorized":False}))
if __name__=="__main__":
    assert len(sys.argv)==2
    {"stage":stage,"verify-public":verify_public}[sys.argv[1]]()
