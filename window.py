"""Send a change to the native window, and read back what the reader has open."""
import difflib, fcntl, hashlib, json, os, pathlib, re, shutil, subprocess, time
from urllib.parse import quote

from changes import fail

HERE = pathlib.Path(__file__).resolve().parent
KINDS = ["moved", "light", "rework", "edit", "new", "gone", "names", "stays"]
STATES = ["", "del", "add", "chg", "name"]
TAB = 3


def home():
    return pathlib.Path(os.environ.get("ARTERY_HOME") or "~/.local/state/artery").expanduser()


def words(text):
    """Text split into words. look: 0 plain, 1 code, 2 strong, 3 line break. gap: a space comes before it."""
    out, gap = [], False
    for part in re.split(r"(`[^`]+`|\*\*[^*]+\*\*|\n|\s+)", text or ""):
        if not part:
            continue
        if part == "\n":
            out.append(dict(text="", look=3, gap=False)); gap = False
        elif part.isspace():
            gap = True
        else:
            look = 1 if part[0] == "`" and part[-1] == "`" and len(part) > 2 else 2 if part.startswith("**") and part.endswith("**") and len(part) > 4 else 0
            for i, w in enumerate(part.strip("`") .split() if look == 1 else part.strip("*").split() if look == 2 else [part]):
                out.append(dict(text=w, look=look, gap=gap or i > 0)); gap = False
    return out


def pieces(parts):
    col, out = 0, []
    for hot, text in parts:
        s = ""
        for c in text:
            s += " " * (TAB - (col + len(s)) % TAB) if c == "\t" else c
        col += len(s)
        if s:
            out.append(dict(hot=bool(hot), text=s))
    return out


def shape(d):
    """The page data with plain lists and numbers, so the window can read it into typed structs."""
    ids, at, serial = list(d["items"]), {}, [0]
    at = {k: i for i, k in enumerate(ids)}

    def side(x, commit):
        if not x:
            return None
        L = x["L"]
        url = f"{d['web']}/blob/{commit}/{quote(x['p'])}?plain=1#L{L[0][0]}-L{L[-1][0]}" if d["web"] and commit else ""
        return dict(path=x["p"], url=url, lines=[
            dict(n=n, state=STATES.index(s or ""), soft="".join(t for _, t in p).lstrip().startswith(("//", "#", "/*", "* ")), pieces=pieces(p)) for n, s, p in L])

    def blocks(bs):
        out = []
        for b in bs:
            serial[0] += 1
            out.append(dict(id=serial[0], old=side(b["a"], d["base"]), new=side(b["b"], d["head"]),
                            folds=[dict(zip(("a0", "a1", "b0", "b1"), f)) for f in (b["folds"] if b["a"] and b["b"] else [])]))
        return out

    def sig(title, note, items):
        code = [[d["items"][i]["blocks"], d["items"][i]["quiet"]] for i in items]
        return hashlib.sha256(json.dumps([title, note, code]).encode()).hexdigest()[:12]

    T = d["types"]
    if T:
        pos = {side: {k: i for i, k in enumerate(T[side])} for side in ("old", "new")}
        spot = lambda side, k: pos[side].get(k) if k else None
        kinds = lambda t: [dict(id=i, name=x["name"], kind=x["kind"], does=words(x["does"]),
                                members=[dict(name=n, note=note.replace("`", ""), item=at.get(c)) for (n, note), c in zip(x["rows"], x["code"])]) for i, x in t.items()]
        T = dict(old=kinds(T["old"]), new=kinds(T["new"]),
                 links=[dict(a=pos["old"][a], am=i, b=pos["new"][b], bm=j, kind=KINDS.index(k), items=[at[c] for c in code]) for a, i, b, j, k, code in T["links"]],
                 notes=[dict(a=spot("old", k.split(">")[0]), b=spot("new", k.split(">")[1]), text=words(t)) for k, t in T["notes"].items()])
    return dict(
        version=1, title=d["title"], url=d["link"].get("url", ""), link=d["link"].get("text", ""), removed=d["removed"], added=d["added"], files=d["files"],
        items=[dict(id=i["id"], label=i["label"], kind=KINDS.index(i["kind"]), note=words(i["note"]), old=i["l"], new=i["r"], blocks=blocks(i["blocks"]), quiet=blocks(i["quiet"]))
               for i in d["items"].values()],
        groups=[dict(id=g["id"], old=g["a"] or "", new=g["b"] or "", items=[at[i] for i in g["items"]], removed=g["l"], added=g["r"], tests=g["test"], moved=g["moved"], quiet=g["quiet"],
                     sig=sig(g["id"], "", g["items"])) for g in d["groups"]],
        looks=[dict(title=l["title"], short=words(l["short"]), text=words(l["text"]), items=[at[i] for i in l["items"]], lit=[at[i] for i in l["lit"]], sig=sig(l["title"], l["text"], l["items"]))
               for l in d["look"]],
        types=T, empty=d["empty"])


def folder(spec, change):
    """One folder, and so one window, per pull request, or per change file when there is no link."""
    name = (spec.get("link") or {}).get("url") or str(pathlib.Path(change).resolve())
    short = re.sub(r"[^a-z0-9]+", "-", name.split("://")[-1].lower()).strip("-")[-40:].strip("-")
    return home() / f"{short}-{hashlib.sha256(name.encode()).hexdigest()[:8]}".lstrip("-")


def is_open(d):
    try:
        with open(d / ".window.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True


def write(d, view):
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"view.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(view, ensure_ascii=False, separators=(",", ":")))
    os.replace(tmp, d / "view.json")


def names(view):
    T, flows = view["types"], []
    if T:
        ends = {side: {(l[side], l[side + "m"]) for l in T["links"]} for side in ("a", "b")}
        flows = [f"t:{T['old'][l['a']]['id']}>{T['new'][l['b']]['id']}" for l in T["links"]]
        flows += [f"t:>{t['id']}" for i, t in enumerate(T["new"]) if any((i, j) not in ends["b"] for j in range(len(t["members"])))]
        flows += [f"t:{t['id']}>" for i, t in enumerate(T["old"]) if any((i, j) not in ends["a"] for j in range(len(t["members"])))]
    return [f"look:{i}" for i in range(len(view["looks"]))] + [g["id"] for g in view["groups"]] + ["i:" + i["id"] for i in view["items"]] + sorted(set(flows))


def state(d):
    try:
        return json.loads((d / "state.json").read_text())
    except (OSError, ValueError):
        return {}


def launch(d):
    beside = HERE / "artery-window"  # where the packed skill keeps it
    app = os.environ.get("ARTERY_APP") or (beside if beside.exists() else shutil.which("artery-window") or HERE / "app" / "artery-window")
    if not pathlib.Path(app).exists():
        fix = f"Build it with: make -C {HERE}" if (HERE / "Makefile").exists() else "Copy the whole artery folder again."
        fail(f"no window program at {app}. {fix}")
    with open(d / "log", "w") as log:
        return subprocess.Popen([str(app), str(d)], stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)


def show(spec, data, change, focus="", patience=8.0):
    view = shape(data)
    known = names(view)
    if focus and focus in {i["id"] for i in view["items"]}:
        focus = "i:" + focus
    if focus and focus not in known:
        near = difflib.get_close_matches(focus, known, 8, 0.3) or known[:8]
        fail(f"nothing here is called {focus!r}. Close names: {', '.join(near)}")
    d = folder(spec, change)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / ".show.lock", "a") as one_at_a_time:
        fcntl.flock(one_at_a_time, fcntl.LOCK_EX)
        turn = time.time_ns()
        write(d, dict(view, open=focus, turn=turn))
        child, end = None, time.monotonic() + patience
        while True:
            over = time.monotonic() >= end or (child and child.poll() is not None)
            if state(d).get("turn") == turn:  # the window writes this once it has taken the change in
                print(f"{'Opened a' if child else 'Updated the open'} window: {d}")
                return
            if over:
                break
            if not child and not is_open(d):
                child, end = launch(d), time.monotonic() + patience
            time.sleep(0.1)
        said = (d / "log").read_text().strip() if child else ""
        fail(f"the window did not take the change in: {said or 'it did not answer'}")


def looking():
    found = [(d, state(d)) for d in sorted(home().glob("*")) if (d / "state.json").exists() and is_open(d)]
    if not found:
        print("No window is open.")
    for d, s in found:
        print(f"{s['title']}\n  looking at: {s['looking'] or 'nothing yet'}" + (f" ({s['name']})" if s["name"] else ""))
        for p in s["places"]:
            print(f"    {p}")
        print(f"  reviewed: {s['read']} of {s['steps']}")
