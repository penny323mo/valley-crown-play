"""Append one R030 immutable route onto existing qualified shared loader.
Source-only, no deployment here. Existing 458 payload paths remain exact."""
import base64,hashlib,json,os,pathlib,re,subprocess,sys,tempfile,urllib.request
ROOT=pathlib.Path("_site");D=pathlib.Path(__file__).resolve().parent
CAP=900_000_000;OLD_COUNT=458;OLD_BYTES=899_985_819
SOURCE="35c09ca4543550122c694a8e1ea1a1f7ae4a08a7";COMMIT="651c8b2f90c71915c2b9712865adcc39d7fec968"
PACK="761aec1172b1cc28c376d2ef9ec98d958d5377c5663794e4351e9e969e758636";PACK_BYTES=51_495_068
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
    p=json.loads((D/"approved-r030.json").read_text())
    assert p=={'actual_4p_receipt_sha256': '96a7e444f996d4c24b00157ff2ecef8a079502ca0bcbffb914f4bd69a49c7cd5', 'actual_6p_receipt_sha256': '3b6a5298db84dfc33d272f5f296008a48f3c586bb832ed4de2b78b7ac8b7372b', 'asset_commit': '651c8b2f90c71915c2b9712865adcc39d7fec968', 'independent_raw_proof_sha256': '03b0e06b060caf3b46c31835dfe963164a43d4d598cb986a860932d3aa04e5b5', 'launcher_bytes': 795, 'launcher_sha256': '9dcdb4804200c1c53467870716f37a8edab77d1f2e116e1d08ff387eb1f6004c', 'loader_bytes': 10207, 'loader_sha256': 'fead2d412ac9088e0d79a5c73ff78ce3a36619afd77ce919af184a35ce162cee', 'pack_bytes': 51495068, 'pack_sha256': '761aec1172b1cc28c376d2ef9ec98d958d5377c5663794e4351e9e969e758636', 'public_browser_pending': True, 'raw_receipt_sha256': '3abfe9c39a2648c0778e251c81279e31f76349a512573b5fcae4a5197bfb3270', 'raw_url': 'https://raw.githubusercontent.com/penny323mo/valley-crown/651c8b2f90c71915c2b9712865adcc39d7fec968/release-artifacts/vc-761aec1172b1cc28/index.pck', 'schema': 'vc-r030-761a-qualification-preview-v1', 'scope': 'separate additive immutable R030 qualification preview only; actual public clean browser smoke still required', 'shared_loader_actual_matrix_sha256': '861ef4fd65d0ea56e3b45d54ee0d680b6c15874c784c983b45859de8ea15e0df', 'source': '35c09ca4543550122c694a8e1ea1a1f7ae4a08a7', 'user_promotion_authorized': False, 'local_browser_only': True, 'local_pck_abort_warnings_each_arm': 2, 'local_complete_body_observation': True, 'art_quality': 'HOLD'}
    assert set(p)=={"schema","source","asset_commit","raw_url","pack_sha256","pack_bytes","launcher_sha256","launcher_bytes","loader_sha256","loader_bytes","actual_4p_receipt_sha256","actual_6p_receipt_sha256","raw_receipt_sha256","independent_raw_proof_sha256","shared_loader_actual_matrix_sha256","public_browser_pending","user_promotion_authorized","scope","local_browser_only","local_pck_abort_warnings_each_arm","local_complete_body_observation","art_quality"}
    assert p["schema"]=="vc-r030-761a-qualification-preview-v1" and p["scope"]=="separate additive immutable R030 qualification preview only; actual public clean browser smoke still required"
    assert p["local_browser_only"] is True and p["local_pck_abort_warnings_each_arm"]==2 and p["local_complete_body_observation"] is True and p["art_quality"]=="HOLD"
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
        tmp=pathlib.Path(tm)/"r030.html";os.replace(target,tmp)
        try:subprocess.run([sys.executable,"split-r028-a664/stage_r028.py","verify-public"],check=True)
        finally:os.replace(tmp,target)
    assert snapshot()==before
    public,h=fetch(ORIGIN+"/valley-crown-play/"+ROUTE,len(b));assert public==b and h.get_content_type()=="text/html"
    public,h=fetch(ORIGIN+"/valley-crown-play/"+LOADER_ROUTE,LOADER_BYTES);assert len(public)==LOADER_BYTES and sha(public)==LOADER_HASH and h.get_content_type() in {"application/javascript","text/javascript"}
    verify_raw()
    print(json.dumps({"new_public_url":ORIGIN+"/valley-crown-play/"+ROUTE,"launcher_sha256":sha(b),"raw_pack_sha256":PACK,"previous_full_public_verifier":"PASS","shared_loader_public":"PASS","new_public_file":"PASS","browser_verification":"SEPARATE_PENDING_CLEAN_PUBLIC","user_promotion_authorized":False}))
if __name__=="__main__":
    assert len(sys.argv)==2
    {"stage":stage,"verify-public":verify_public}[sys.argv[1]]()
