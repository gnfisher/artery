#!/usr/bin/env python3
"""See where code went in a change.

python3 artery.py start <what> change.json --repo <clone>     write a starter change file. <what> is a pull request
                                                              link, a range such as main..topic, or a branch to
                                                              compare your working tree with
python3 artery.py show change.json                            open the window, or update it if it is open
python3 artery.py looking                                     say what the reader has open in the window
python3 artery.py build change.json page.html                 make a web page instead

change.json holds what a person or agent decides. Every count comes from git. The
fields are described in change-file.md.
"""
import argparse, base64, collections, hashlib, json, os, pathlib, re, subprocess, tempfile

from changes import Change, Repo, blank, fail, find_member, open_source, trivial
import window

HERE = pathlib.Path(__file__).resolve().parent
FOLD, EDGE = 10, 3  # hide this many matching lines in a row, but keep a few at each end
CONTEXT = 2
TOP = {"title", "link", "source", "ignore", "renames", "testPattern", "look", "moves", "types"}


def runs(numbers):
    out = []
    for n in numbers:
        if out and out[-1][-1] == n - 1:
            out[-1].append(n)
        else:
            out.append([n])
    return [(r[0], r[-1]) for r in out]


def check(where, value, known):
    if not isinstance(value, dict):
        fail(f"{where} must be an object, got {value!r}")
    if set(value) - known:
        fail(f"{where}: unknown fields {sorted(set(value) - known)}")


# ---------- code for the page ----------
def block(ch, old, a, new, b):
    """Two ranges side by side. Each line is [number, state, pieces]; matching stretches are folded."""
    A = ch.get("o", old, a) if a else []
    B = ch.get("n", new, b) if b else []
    L = [[n, "del" if (old, n) in ch.rem and not blank(t) else "", [[0, t]]] for n, t in A]
    R = [[n, "add" if (new, n) in ch.add and not blank(t) else "", [[0, t]]] for n, t in B]
    folds, run = [], []

    def close():
        if len(run) >= FOLD + 2 * EDGE:
            (i, j), (p, q) = run[EDGE], run[-EDGE - 1]
            folds.append([i, p, j, q])
        run.clear()
    pairs = sorted(ch.align(A, B)) if A and B else []
    for i, j in pairs:
        state, x, y = ch.mark(A[i][1], B[j][1])
        state = {"same": "", "name": "name", "chg": "chg"}[state]
        L[i][1:], R[j][1:] = [state, x], [state, y]
        if state == "chg" or (run and run[-1] != (i - 1, j - 1)):
            close()
        if state != "chg":
            run.append((i, j))
    close()
    return dict(a=dict(p=old, L=L) if a else None, b=dict(p=new, L=R) if b else None, folds=folds)


def widen(ch, side, path, r, by=CONTEXT):
    return (max(1, r[0] - by), min(len(ch.T(side, path)), r[1] + by)) if r else None


def file_item(ch, f, R, A):
    """The changed lines of one file that no move covers."""
    old, new = f["old"], f["new"]
    if old and new:
        folds, real = [], []
        for l in ch.in_place(f, folds):
            if not l.get("frm"):
                real.append(block(ch, old, widen(ch, "o", old, l["s"]), new, widen(ch, "n", new, l["d"])))
        quiet = []
        for h in folds:
            a, b = runs(h["R"]), runs(h["A"])
            pairs = [(a[0], b[0])] if len(a) == len(b) == 1 else [(x, None) for x in a] + [(None, y) for y in b]
            quiet += [block(ch, old, x, new, y) for x, y in pairs]
        return dict(id="edit:" + new, label="Edits", kind="edit" if real else "names", blocks=real, quiet=quiet, where=where(R, A))
    side, path, lines = ("o", old, R) if old else ("n", new, A)
    whole = len(lines) == len(ch.T(side, path))
    real, quiet = [], []
    for r in runs(lines):
        text = [t for _, t in ch.get(side, path, r)]
        if all(blank(t) for t in text):
            continue
        b = block(ch, old, r if old else None, new, r if new else None)
        (quiet if all(trivial(t) for t in text) else real).append(b)
    label = ("Deleted file" if whole else "Deleted") if old else ("New file" if whole else "New code")
    kind = "names" if not real else "gone" if old else "new"
    return dict(id=("gone:" if old else "new:") + path, label=label, kind=kind, blocks=real, quiet=quiet, where=where(R, A))


def items(ch):
    """Every changed line belongs to exactly one item."""
    out, where = {}, {}
    for m in ch.spec.get("moves", []):
        parts = [p for p in ch.moves if p["id"] == m["id"]]
        out[m["id"]] = dict(id=m["id"], label=m.get("label") or m["title"], kind=parts[0]["k"], note=m.get("note", ""), l=0, r=0,
                            blocks=[block(ch, p["o"], p["s"], p["n"], p["d"]) for p in parts], quiet=[])
        where[m["id"]] = (parts[0]["o"], parts[0]["n"])
    owner = {}
    for f in ch.files:
        left = dict(o=[], n=[])
        for side, path, key, count in (("o", f["old"], "R", "l"), ("n", f["new"], "A", "r")):
            for n in [n for h in f["hunks"] for n in h[key]]:
                m = ch.owner(side, path, n)
                if m:
                    out[m["id"]][count] += 1
                    owner[side, path, n] = m["id"]
                else:
                    left[side].append(n)
        if left["o"] or left["n"]:
            it = file_item(ch, f, left["o"], left["n"])
            if it["id"] in out:
                fail(f"a move cannot be called {it['id']!r}")
            out[it["id"]] = dict(it, note="", l=len(left["o"]), r=len(left["n"]))
            where[it["id"]] = (f["old"], f["new"])
            owner.update({("o", f["old"], n): it["id"] for n in left["o"]})
            owner.update({("n", f["new"], n): it["id"] for n in left["n"]})
    total = [sum(i["l"] for i in out.values()), sum(i["r"] for i in out.values())]
    if total != ch.total:
        fail(f"grouped {total} removed/added lines, but git says {ch.total}")
    shown = {(s, b[k]["p"], l[0]) for i in out.values() for b in i["blocks"] + i["quiet"] for s, k in (("o", "a"), ("n", "b")) if b[k] for l in b[k]["L"]}
    hidden = [x for x in owner if x not in shown and not blank(ch.T(x[0], x[1])[x[2] - 1])]
    if hidden:
        fail(f"changed lines would be hidden: {sorted(hidden)[:5]}")
    return out, where, owner


def groups(ch, out, where):
    """Items gathered by the pair of files they join."""
    G = {}
    for id_, (a, b) in where.items():
        g = G.setdefault((a, b), dict(id=f"f:{a or ''}>{b or ''}", a=a, b=b, items=[], l=0, r=0, test=ch.is_test(b or a), moved=False))
        g["items"].append(id_)
        g["l"] += out[id_]["l"]; g["r"] += out[id_]["r"]
        g["moved"] |= not re.match(r"(edit|new|gone):", id_)
    for g in G.values():
        g["quiet"] = all(out[i]["kind"] == "names" for i in g["items"])
    return sorted(G.values(), key=lambda g: -(g["l"] + g["r"]))


# ---------- what the agent says ----------
def looks(ch, spec, out, owner):
    """The one thing to look at first, then at most three more."""
    entries = spec.get("look", [])
    if len(entries) > 4:
        fail(f"look has {len(entries)} entries. Use one for what to read first and at most three more")
    views = []
    for i, e in enumerate(entries):
        check(f"look {i + 1}", e, {"title", "short", "text", "show"})
        if not e.get("title") or not e.get("show"):
            fail(f"look {i + 1} needs a title and something to show")
        ids, lit = [], []
        for j, s in enumerate(e["show"]):
            if isinstance(s, str):
                if s not in out:
                    fail(f"look {i + 1}: no move called {s!r}")
                ids.append(s); lit.append(s); continue
            check(f"look {i + 1}", s, {"from", "to", "label"})
            r = {}
            for key, side in (("from", "o"), ("to", "n")):
                m = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", s.get(key) or "")
                if s.get(key) and not m:
                    fail(f"look {i + 1}: write {key} as path:first-last, got {s[key]!r}")
                if not m:
                    r[side] = (None, None); continue
                a, b = int(m[2]), int(m[3] or m[2])
                size = len(ch.T(side, m[1]))
                if not 1 <= a <= b <= size:
                    fail(f"look {i + 1}: {m[1]} has {size} lines, so {a}-{b} is out of range")
                r[side] = (m[1], (a, b))
                lit += [owner[side, m[1], n] for n in range(a, b + 1) if (side, m[1], n) in owner]
            if not r["o"][0] and not r["n"][0]:
                fail(f"look {i + 1}: give from, to or both")
            id_ = f"look:{i}:{j}"
            b = block(ch, *r["o"], *r["n"])
            lines = [l for k in "ab" if b[k] for l in b[k]["L"] if not blank(l[2][0][1] if l[2] else "")]
            whole = not (b["a"] and b["b"]) and all(l[1] for l in lines)
            kind = "stays" if not any(l[1] for l in lines) else "edit" if not whole else "new" if b["b"] else "gone"
            out[id_] = dict(id=id_, label=s.get("label", ""), kind=kind, note="", l=0, r=0, blocks=[b], quiet=[])
            ids.append(id_)
        views.append(dict(id=f"look:{i}", title=e["title"], short=e.get("short", ""), text=e.get("text", ""), items=ids, lit=list(dict.fromkeys(lit))))
    return views


def types(ch, spec, out, owner):
    check("types", spec, {"old", "new", "links"})
    res, at = {}, {}
    for side, key in (("o", "old"), ("n", "new")):
        res[key] = {}
        for id_, t in spec.get(key, {}).items():
            check(f"type {id_!r}", t, {"name", "kind", "does", "file", "rows"})
            rows = []
            for r in t["rows"]:
                name, note, place = ([x.strip() for x in r.split("|")] + ["", ""])[:3]
                at[key, id_, len(rows)] = find_member(ch, side, t, name, place)
                rows.append([name, note])
            res[key][id_] = dict(name=t["name"], kind=t.get("kind", ""), does=t.get("does", ""), rows=rows)

    def ix(key, id_, name):
        if id_ not in res[key]:
            fail(f"types.links names {id_!r}, which is not in types.{key}")
        for i, r in enumerate(res[key][id_]["rows"]):
            if r[0] == name:
                return i
        fail(f"types.links: {key} type {id_!r} has no member {name!r}")
    links, notes = [], {}
    for l in spec.get("links", []):
        a, b, members = l[:3]
        if len(l) > 3:
            notes[f"{a}>{b}"] = l[3]
        for m in members.split(";"):
            x, _, y = (z.strip() for z in m.partition("="))
            i, j = ix("old", a, x), ix("new", b, y or x)
            (p, n), (q, k) = at["old", a, i], at["new", b, j]
            code = [c for c in (owner.get(("n", q, k)), owner.get(("o", p, n))) if c]
            if "(" in x and code:
                kind = out[code[0]]["kind"]
                kind = "moved" if kind in ("names", "edit") else kind
            else:
                kind = "light" if ch.norm(ch.T("o", p)[n - 1]) != ch.norm(ch.T("n", q)[k - 1]) else "moved"
            links.append([a, i, b, j, kind, list(dict.fromkeys(code))])
    for key in ("old", "new"):
        for id_, t in res[key].items():
            side = "o" if key == "old" else "n"
            t["code"] = [owner.get((side, *at[key, id_, i])) for i in range(len(t["rows"]))]
    return dict(res, links=links, notes=notes)


# ---------- commands ----------
def web(spec):
    link = spec.get("link") or {}
    check("link", link, {"text", "url"})
    if link and not str(link.get("url", "")).startswith("https://"):
        fail("link.url must start with https://")
    m = re.match(r"(https://[^/]+/[^/]+/[^/]+)/pull/\d+", link.get("url", ""))
    return link, m[1] if m else ""


def page_data(spec, base_dir, tmp):
    check("change file", spec, TOP)
    if not spec.get("title"):
        fail("the change file needs a title")
    check("source", spec.get("source", {}), {"repo", "base", "head", "before", "after"})
    link, repo = web(spec)
    r, base, head = open_source(spec["source"], base_dir, tmp)
    ch = Change(spec, r, base, head)
    out, where, owner = items(ch)
    G = groups(ch, out, where)
    empty = [f["new"] or f["old"] for f in ch.files if not f["hunks"]]
    look = looks(ch, spec, out, owner)
    local = "before" in spec["source"]
    return dict(title=spec["title"], link=link, web=repo, base="" if local else base, head="" if local else head,
                removed=ch.total[0], added=ch.total[1], files=len(ch.files), items=out, groups=G, empty=empty, look=look,
                types=types(ch, spec["types"], out, owner) if spec.get("types") else None)


def load(change):
    path = pathlib.Path(change)
    try:
        spec = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        fail(f"{path}: {e}")
    with tempfile.TemporaryDirectory() as tmp:
        return spec, page_data(spec, path.resolve().parent, tmp)


def build(change, page):
    _, data = load(change)
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    out = pathlib.Path(page)
    out.parent.mkdir(parents=True, exist_ok=True)
    page = (HERE / "page.html").read_text()
    script = page[page.rindex("<script>") + 8:page.rindex("</script>")]
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()  # only this script may run
    out.write_text(page.replace("__HASH__", "sha256-" + digest).replace("__DATA__", text))
    summary(out, data)


def where(R, A):
    """The lines no move covers, so whoever looks for a move knows where to look."""
    out = []
    for name, lines in (("old", R), ("new", A)):
        found = [str(a) if a == b else f"{a}-{b}" for a, b in runs(lines)]
        if found:
            out.append(f"{name} {', '.join(found[:6])}" + (f" and {len(found) - 6} more" if len(found) > 6 else ""))
    return "; ".join(out)


def summary(out, data):
    kinds = collections.Counter()
    for i in data["items"].values():
        kinds[i["kind"]] += i["l"] + i["r"]
    print(f"{out}: {data['removed']} removed and {data['added']} added in {data['files']} files, all accounted for.")
    print("  " + ", ".join(f"{k} {v}" for k, v in kinds.most_common() if v))
    for i in sorted(data["items"].values(), key=lambda i: -(i["l"] + i["r"])):
        if i["l"] + i["r"] and i["kind"] != "names":
            print(f"  {i['kind']:7}{i['l']:5} -{i['r']:5} +  {i['id']}" + ("   " + i["where"] if "where" in i else ""))


def start(what, repo, change):
    """what is a pull request link, a range such as main..topic, or one commit or branch to compare the working tree with."""
    if pathlib.Path(change).exists():
        fail(f"{change} already exists")
    r = Repo(os.path.abspath(os.path.expanduser(repo)))
    if "://" in what:
        spec = pull_request(what, r)
    else:
        spec = local(what, r)
    pathlib.Path(change).write_text(json.dumps(dict(spec, look=[], moves=[]), indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {change}. Add moves and look, then build it.")


def pull_request(url, r):
    if not re.fullmatch(r"https://[^/\s]+/[^/\s]+/[^/\s]+/pull/\d+", url):
        fail(f"not a pull request link: {url}")
    p = subprocess.run(["gh", "pr", "view", url, "--json", "number,title,baseRefOid,headRefOid"], capture_output=True, text=True)
    if p.returncode:
        fail(p.stderr.strip())
    pr = json.loads(p.stdout)
    r.git("fetch", "--quiet", "--no-tags", url.split("/pull/")[0] + ".git", pr["baseRefOid"], pr["headRefOid"])
    base = r.git("merge-base", pr["baseRefOid"], pr["headRefOid"]).strip()
    return dict(title=pr["title"], link=dict(text=f"#{pr['number']}", url=url), source=dict(repo=r.path, base=base, head=pr["headRefOid"]))


def local(what, r):
    base, dots, head = what.partition("..")
    if head.startswith("."):
        fail("write a range with two dots, such as main..topic")
    commit = lambda name: r.git("rev-parse", "--verify", "--end-of-options", (name or "HEAD") + "^{commit}").strip()
    source = dict(repo=r.path, base=r.git("merge-base", commit(base), commit(head)).strip())
    if dots:
        source["head"] = commit(head)
    title = r.git("log", "-1", "--format=%s", source["head"]).strip() if dots else "Changes since " + what
    return dict(title=title, source=source)


def main():
    p = argparse.ArgumentParser(prog="artery", description="See where code went in a change.")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="make a page from a change file")
    b.add_argument("change"); b.add_argument("page")
    w = sub.add_parser("show", help="open the window on a change file, or update it")
    w.add_argument("change"); w.add_argument("--open", default="", metavar="ID", help="what to open: look:0, a move id or a file pair id")
    sub.add_parser("looking", help="say what the reader has open")
    s = sub.add_parser("start", help="write a starter change file")
    s.add_argument("what", help="a pull request link, a range such as main..topic, or a branch to compare your working tree with"); s.add_argument("change"); s.add_argument("--repo", required=True, help="a local clone")
    a = p.parse_args()
    if a.cmd == "build":
        build(a.change, a.page)
    elif a.cmd == "show":
        spec, data = load(a.change)
        summary(a.change, data)
        window.show(spec, data, a.change, a.open)
    elif a.cmd == "looking":
        window.looking()
    else:
        start(a.what, a.repo, a.change)


if __name__ == "__main__":
    main()
