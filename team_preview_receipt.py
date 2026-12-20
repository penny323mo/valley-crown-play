"""Add-on for validation of the exact separate team receipt; no IO or network."""
import re

SENTENCE = {"stoneward":"石衛勝出", "ash":"灰原勝出"}
ENDINGS = {"守住過半旗點 120 秒", "攻陷敵方所有主城"}
CRITICAL = {"index.html","index.js","index.pck","index.wasm"}

def verify_team_receipt(r, pin):
    def require(ok, msg):
        if not ok:
            raise ValueError("Team publication refused: " + msg)
    require(type(r) is dict and r.get("sourceCommit")==pin["source_commit"] and r.get("viewport")==[844,390],
            "wrong candidate or viewport")
    clean = r.get("clean", {})
    require(clean.get("observer") is False and
            clean.get("canary")=="unchanged; no IndexedDB opened by Godot on boot/switch/reload",
            "missing raw observer isolation or save proof")
    require(clean.get("files")=={n:pin["files_sha256"][n] for n in CRITICAL}, "tested raw hashes do not match")
    d=clean.get("seatBadgeChangedPixels")
    require(type(d) is list and len(d)==2 and all(type(i) is int and i>=3 for i in d), "missing 4/6 touch evidence")
    term=clean.get("terminal", {})
    require(term.get("verdict")=="full natural match and same-size restart" and
            term.get("source")=="public status and canvas card" and term.get("rematchHeader")=="4 人對局已開始",
            "missing real terminal or same-map rematch")
    winner=term.get("winner")
    require(winner in SENTENCE and term.get("renderedWinner") in {SENTENCE[winner]+"。"+end for end in ENDINGS},
            "unrecognised actual outcome")
    p=term.get("panelPixels")
    require(type(p) is list and len(p)==4 and all(type(i) is int and 0<=i<=512 for i in p)
            and p[0]<100 and p[1]>420 and p[2]>420 and p[3]<100, "missing visible card/rematch evidence")
    tap=term.get("tap")
    require(type(tap) is list and len(tap)==2 and all(type(i) is int for i in tap)
            and tap == [422,245],
            "no verified tap inside exact 844x390 Rematch at known contract geometry")
    elapsed=term.get("wallMs")
    require(type(elapsed) is int and 0<elapsed<=760000, "no bounded full-match run")
    trials=r.get("diagnostic")
    require(type(trials) is list and len(trials)==2 and
            sorted(t.get("players",0) for t in trials if t.get("charged")==70 and
                   t.get("paidBarracksCompleted") is True)==[4,6],
            "missing both separate paid-opening diagnostics")
    return r
