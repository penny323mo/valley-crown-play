"""Append one R028 immutable route onto existing qualified shared loader.
Source-only, no deployment here. Existing 457 payload paths remain exact."""
import base64,hashlib,json,os,pathlib,re,subprocess,sys,tempfile,urllib.request
ROOT=pathlib.Path("_site");D=pathlib.Path(__file__).resolve().parent
CAP=900_000_000;OLD_COUNT=457;OLD_BYTES=899_985_024
SOURCE="669ba7f4c0037a85b32c51639ec471c2a779a3c7";COMMIT="9bf9deff7566ff9dca95a2e78685de260e23d0d5"
PACK="a66429cf01d25bbf3f12be7042549d907aa870a74a6e5564aa1f62ccda1532f4";PACK_BYTES=51_478_100
ORIGIN="https://penny323mo.github.io";ROUTE=f"preview/{SOURCE}/index.html"
RAW=f"https://raw.githubusercontent.com/penny323mo/valley-crown/{COMMIT}/release-artifacts/vc-{PACK[:16]}/index.pck"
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
    p=json.loads((D/"approved-r028.json").read_text())
    assert p=={'schema': 'vc-r028-a664-qualification-preview-v1', 'source': '669ba7f4c0037a85b32c51639ec471c2a779a3c7', 'asset_commit': '9bf9deff7566ff9dca95a2e78685de260e23d0d5', 'raw_url': 'https://raw.githubusercontent.com/penny323mo/valley-crown/9bf9deff7566ff9dca95a2e78685de260e23d0d5/release-artifacts/vc-a66429cf01d25bbf/index.pck', 'pack_sha256': 'a66429cf01d25bbf3f12be7042549d907aa870a74a6e5564aa1f62ccda1532f4', 'pack_bytes': 51478100, 'launcher_sha256': 'ef1b1773de04699349547a37c6065ef7514dc96c621e620edf6f7426dc610e86', 'launcher_bytes': 795, 'loader_sha256': 'fead2d412ac9088e0d79a5c73ff78ce3a36619afd77ce919af184a35ce162cee', 'loader_bytes': 10207, 'actual_4p_receipt_sha256': 'cdce01bfc89908a6e72ce039c65d12145f5cbb7ac8b9865acc6be81659c9f92f', 'actual_6p_receipt_sha256': '5c739b7e1eb15a4ab317af7a87c3fb3674e4e47c3034b43e03c26c3aaf40c961', 'raw_receipt_sha256': '7416ce999d07cbf7db75a695e59ca0e103a873c1153796e9dcbdb4371573cab1', 'independent_raw_proof_sha256': '9e15554c0b977e00162dfae1a9fa81b0597179627e2a44df00f5fac44debdcf6', 'shared_loader_actual_matrix_sha256': '861ef4fd65d0ea56e3b45d54ee0d680b6c15874c784c983b45859de8ea15e0df', 'public_browser_pending': True, 'user_promotion_authorized': False, 'scope': 'separate additive immutable R028 qualification preview only; actual public clean browser smoke still required'}
    assert set(p)=={"schema","source","asset_commit","raw_url","pack_sha256","pack_bytes","launcher_sha256","launcher_bytes","loader_sha256","loader_bytes","actual_4p_receipt_sha256","actual_6p_receipt_sha256","raw_receipt_sha256","independent_raw_proof_sha256","shared_loader_actual_matrix_sha256","public_browser_pending","user_promotion_authorized","scope"}
    assert p["schema"]=="vc-r028-a664-qualification-preview-v1" and p["scope"]=="separate additive immutable R028 qualification preview only; actual public clean browser smoke still required"
    assert p["source"]==SOURCE and p["asset_commit"]==COMMIT and p["raw_url"]==RAW and p["pack_sha256"]==PACK and p["pack_bytes"]==PACK_BYTES
    assert p["loader_sha256"]==LOADER_HASH and p["loader_bytes"]==LOADER_BYTES and p["public_browser_pending"] is True and p["user_promotion_authorized"] is False
    for k in ("actual_4p_receipt_sha256","actual_6p_receipt_sha256","raw_receipt_sha256","independent_raw_proof_sha256","shared_loader_actual_matrix_sha256"):assert re.fullmatch("[0-9a-f]{64}",p[k])
    blob=(D/"launcher.html").read_bytes();assert len(blob)==p["launcher_bytes"] and sha(blob)==p["launcher_sha256"] and len(blob)<1000
    cfg=re.findall(rb'<script id="release-pin" type="application/json">(\{[^<>]*\})</script>',blob);assert len(cfg)==1
    want={"bytes":PACK_BYTES,"commit":COMMIT,"format":"vc-v1","mode":"guarded","sha256":PACK}
    assert json.loads(cfg[0])==want and cfg[0]==json.dumps(want,separators=(",",":")).encode()
    script=('<script defer src="/valley-crown-play/'+LOADER_ROUTE+'" integrity="'+SRI+'" crossorigin="anonymous"></script>').encode()
    assert blob.count(script)==1 and blob.count(b"<script")==2
    return p,blob
def stage():
    p,b=pins();before=snapshot();size=sum(v[0] for v in before.values())
    print(json.dumps({"actual_prior_count":len(before),"actual_prior_bytes":size,"expected_count":OLD_COUNT,"expected_bytes":OLD_BYTES}),flush=True)
    assert len(before)==OLD_COUNT and size==OLD_BYTES and before[LOADER_ROUTE]==[LOADER_BYTES,LOADER_HASH]
    assert ROUTE not in before and not (ROOT/ROUTE).exists() and size+len(b)<CAP
    verify_raw()
    target=ROOT/ROUTE;target.parent.mkdir(parents=True,exist_ok=False);target.write_bytes(b)
    after=snapshot();assert len(after)==OLD_COUNT+1 and all(after[k]==v for k,v in before.items()) and after[ROUTE]==[len(b),sha(b)]
    assert sum(v[0] for v in after.values())<CAP
    print(json.dumps({"all_previous_bytes_unchanged":True,"new_path":ROUTE,"new_bytes":len(b),"total_bytes":size+len(b),"shared_loader_unchanged":True}))
def verify_public():
    p,b=pins();before=snapshot();target=ROOT/ROUTE;assert target.read_bytes()==b
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tm:
        tmp=pathlib.Path(tm)/"r028.html";os.replace(target,tmp)
        try:subprocess.run([sys.executable,"split-hud-177e/stage_hud.py","verify-public"],check=True)
        finally:os.replace(tmp,target)
    assert snapshot()==before
    public,h=fetch(ORIGIN+"/valley-crown-play/"+ROUTE,len(b));assert public==b and h.get_content_type()=="text/html"
    public,h=fetch(ORIGIN+"/valley-crown-play/"+LOADER_ROUTE,LOADER_BYTES);assert len(public)==LOADER_BYTES and sha(public)==LOADER_HASH and h.get_content_type() in {"application/javascript","text/javascript"}
    verify_raw()
    print(json.dumps({"new_public_url":ORIGIN+"/valley-crown-play/"+ROUTE,"launcher_sha256":sha(b),"raw_pack_sha256":PACK,"previous_full_public_verifier":"PASS","shared_loader_public":"PASS","new_public_file":"PASS","browser_verification":"SEPARATE_PENDING_CLEAN_PUBLIC","user_promotion_authorized":False}))
if __name__=="__main__":
    assert len(sys.argv)==2
    {"stage":stage,"verify-public":verify_public}[sys.argv[1]]()
