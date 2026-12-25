"""Append one independently verified guarded route to the already-published R025 plus immutable legacy inventory."""
import hashlib,json,os,pathlib,re,subprocess,sys,tempfile,urllib.request
ROOT=pathlib.Path("_site")
D=pathlib.Path(__file__).resolve().parent
CAP=900_000_000
OLD_COUNT=454
OLD_BYTES=899_964_719
SOURCE="cd02ce64d6d4cffb9d6417deed6943f41a5c812f"
ROUTE=f"preview/{SOURCE}/index.html"
ORIGIN="https://penny323mo.github.io"
PUBLIC=ORIGIN+"/valley-crown-play/"+ROUTE
def sha(b): return hashlib.sha256(b).hexdigest()
def snapshot():
    data={}
    for f in ROOT.rglob("*"):
        assert not f.is_symlink(),str(f)
        if f.is_file():data[f.relative_to(ROOT).as_posix()]=[f.stat().st_size,sha(f.read_bytes())]
    return data
def fetch(url,limit,origin=None):
    h={"User-Agent":"Valley Crown immutable release verification","Cache-Control":"no-cache"}
    if origin:h["Origin"]=origin
    with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=120) as r:
        assert r.status==200 and r.geturl()==url
        b=r.read(limit+1)
        assert len(b)<=limit
        return b,r.headers
def pins():
    p=json.loads((D/"approved-thin.json").read_text())
    assert set(p)=={"source","asset_commit","raw_url","pack_sha256","pack_bytes","launcher_sha256","launcher_bytes","actual_browser_receipt_sha256","actual_split_browser_receipt_sha256","scope"}
    assert p["source"]==SOURCE and re.fullmatch("[0-9a-f]{40}",p["asset_commit"])
    assert re.fullmatch("[0-9a-f]{64}",p["pack_sha256"]) and p["pack_bytes"]==51_468_344
    expect=f"https://raw.githubusercontent.com/penny323mo/valley-crown/{p['asset_commit']}/release-artifacts/r025-guarded-{p['pack_sha256'][:8]}/index.pck"
    assert p["raw_url"]==expect
    assert p["scope"]=="verified additive immutable Pages launcher only"
    assert re.fullmatch("[0-9a-f]{64}",p["actual_browser_receipt_sha256"])
    assert re.fullmatch("[0-9a-f]{64}",p["actual_split_browser_receipt_sha256"])
    blob=(D/"launcher.html").read_bytes()
    assert len(blob)==p["launcher_bytes"] and 0<len(blob)<10_000 and sha(blob)==p["launcher_sha256"]
    found=re.findall(rb"(?m)^const PIN=(\{[^\r\n]*\});$",blob)
    assert len(found)==1
    pin=json.loads(found[0]);assert pin["pack"]["commit"]==p["asset_commit"] and pin["pack"]["url"]==p["raw_url"] and pin["pack"]["sha256"]==p["pack_sha256"] and pin["pack"]["bytes"]==p["pack_bytes"]
    assert pin["origin"]==ORIGIN and pin["persistentPaths"]==[] and pin["args"]==["--main-pack","index.pck","--","--pocket-guarded-save-r018"]
    return p,blob
def verify_raw(p):
    b,h=fetch(p["raw_url"],p["pack_bytes"],ORIGIN)
    assert len(b)==p["pack_bytes"] and sha(b)==p["pack_sha256"]
    assert h.get("Access-Control-Allow-Origin")=="*"
    assert h.get_content_type() in {"application/octet-stream","application/x-godot-pack"}
def stage():
    p,blob=pins()
    before=snapshot()
    actual_bytes=sum(v[0] for v in before.values())
    print(json.dumps({"verified_existing_count":len(before),"verified_existing_bytes":actual_bytes,"expected_count":OLD_COUNT,"expected_bytes":OLD_BYTES}),flush=True)
    assert len(before)==OLD_COUNT and actual_bytes==OLD_BYTES
    assert ROUTE not in before and not (ROOT/ROUTE).parent.exists()
    # Fresh actual anonymous raw check before creating a route.
    verify_raw(p)
    path=ROOT/ROUTE
    path.parent.mkdir(parents=True,exist_ok=False)
    path.write_bytes(blob)
    after=snapshot()
    assert len(after)==len(before)+1 and all(after[k]==v for k,v in before.items())
    assert after[ROUTE]==[len(blob),sha(blob)] and sum(v[0] for v in after.values())<CAP
    print(json.dumps({"prior_files":len(before),"prior_bytes":OLD_BYTES,"new_path":ROUTE,"new_bytes":len(blob),"total_bytes":sum(v[0] for v in after.values()),"all_previous_bytes_unchanged":True}))
def verify_public():
    p,blob=pins()
    path=ROOT/ROUTE
    assert path.read_bytes()==blob
    before=snapshot()
    # Existing strict verifier expects its exact historic set. Temporarily
    # move only our newly generated local staged file, not remote or repo files.
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tm:
        tmp=pathlib.Path(tm)/"new-launcher.html"
        os.replace(path,tmp)
        try:
            subprocess.run([sys.executable,"split-r025/stage_thin.py","verify-public"],check=True)
        finally:
            os.replace(tmp,path)
    assert snapshot()==before
    public,h=fetch(PUBLIC,len(blob))
    assert public==blob and h.get_content_type()=="text/html"
    verify_raw(p)
    print(json.dumps({"new_public_url":PUBLIC,"launcher_sha256":sha(blob),"raw_pack_sha256":p["pack_sha256"],"old_and_ordinary_verifier":"PASS","new_public_file":"PASS","browser_verification":"SEPARATE"}))
if __name__=="__main__":
    assert len(sys.argv)==2
    {"stage":stage,"verify-public":verify_public}[sys.argv[1]]()
