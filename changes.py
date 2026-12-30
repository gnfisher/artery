"""Reads a change from git and matches old lines to new ones."""
import collections, difflib, itertools, os, re, subprocess, sys, tempfile


def fail(msg):
    sys.exit("artery: " + msg)


def whole_pct(parts):
    return round(100 * sum(m["same"] for m in parts) / max(1, sum(max(m["c"]) for m in parts)))


# ---------- git ----------
class Repo:
    def __init__(self, path):
        self.path, self.cache = str(path), {}

    def git(self, *a, env=None, ok=False):
        p = subprocess.run(["git", "-C", self.path, "-c", "core.quotePath=false", *a], capture_output=True, env={**os.environ, **(env or {})})
        if p.returncode and not ok:
            fail(f"git {' '.join(a[:3])}: {p.stderr.decode(errors='replace').strip()}")
        return p.stdout.decode("utf-8", "replace")

    def snapshot(self):
        """A commit of the working tree, untracked files included, without touching the index or a branch."""
        with tempfile.TemporaryDirectory() as d:
            env = {"GIT_INDEX_FILE": d + "/index"}
            self.git("read-tree", "HEAD", env=env)
            self.git("add", "-A", env=env)
            tree = self.git("write-tree", env=env).strip()
        who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "artery"), ("EMAIL", "artery@localhost"))}
        return self.git("commit-tree", tree, "-p", "HEAD", "-m", "artery snapshot", env=who).strip()

    def text(self, rev, path):
        """Lines of a file. Line n is at index n-1."""
        if (rev, path) not in self.cache:
            t = self.git("show", f"{rev}:{path}").split("\n")
            self.cache[rev, path] = t[:-1] if t and t[-1] == "" else t
        return self.cache[rev, path]


def open_source(src, base_dir, tmp):
    if "before" in src:
        r = Repo(tmp)
        r.git("init", "-q")
        who = {f"GIT_{x}_{k}": "artery" for x in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}
        revs = []
        for side in ("before", "after"):
            r.git("--work-tree", str((base_dir / src[side]).resolve()), "add", "-A")
            r.git("-c", "commit.gpgSign=false", "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", side, env=who)
            revs.append(r.git("rev-parse", "HEAD").strip())
        return r, revs[0], revs[1]
    r = Repo((base_dir / os.path.expanduser(src["repo"])).resolve())
    head = r.snapshot() if src.get("head", "worktree") == "worktree" else r.git("rev-parse", src["head"] + "^{commit}").strip()
    return r, r.git("merge-base", src["base"], head).strip(), head


def read_diff(r, base, head):
    opts = ["-M", "--no-color", "--no-ext-diff", "--no-textconv"]
    names = r.git("diff", *opts, "--name-status", "-z", base, head).split("\0")
    files, i = [], 0
    while i < len(names) - 1:
        s = names[i][0]
        if s in "RC":
            files.append(dict(old=names[i + 1], new=names[i + 2])); i += 3
        else:
            p = names[i + 1]
            files.append(dict(old=None if s == "A" else p, new=None if s == "D" else p)); i += 2
    total = [0, 0]
    for f in files:
        paths = list(dict.fromkeys(p for p in (f["old"], f["new"]) if p))
        f["hunks"] = []
        raw = r.git("diff", *opts, "-U0", base, head, "--", *paths)
        for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", raw, re.M):
            a, b, c, d = (int(x) if x is not None else 1 for x in m.groups())
            f["hunks"].append(dict(at=(a, c), R=list(range(a, a + b)), A=list(range(c, c + d))))
            total[0] += b; total[1] += d
    want = [0, 0]
    for m in re.finditer(r"(?:^|\0)(\d+)\t(\d+)\t", r.git("diff", *opts, "--numstat", "-z", base, head)):
        want[1] += int(m[1]); want[0] += int(m[2])
    if total != want:
        fail(f"counted {total} removed/added lines but git says {want}")
    return files, total


# ---------- comparing lines ----------
blank = lambda t: not t.strip()
IMPORT = re.compile(r'^\s*(import\b|package\s|from\s+\S+\s+import\b|#include\b|using\s|use\s+[\w:]+|((\w+|\.)\s+)?"[\w./@-]+"\s*$|\)\s*$)')
COMMENT = re.compile(r"^\s*(//|/\*|\*/|\*\s|#(?!include|\[)|--\s)")
trivial = lambda t: blank(t) or bool(IMPORT.match(t)) or bool(COMMENT.match(t))
tokens = lambda s: re.findall(r"\w+|\s+|[^\w\s]", s)
ratio = lambda a, b: difflib.SequenceMatcher(None, a, b, False).ratio()


def make_norm(ignore, renames):
    q = re.compile(r"\b(?:%s)\." % "|".join(map(re.escape, ignore))) if ignore else None
    names = dict(renames)

    def norm(t):
        if q:
            t = q.sub("", t)
        return "".join(names.get(x, x) for x in tokens(t) if not x.isspace())
    return norm


class Change:
    def __init__(self, spec, r, base, head):
        self.spec, self.r, self.base, self.head = spec, r, base, head
        self.files, self.total = read_diff(r, base, head)
        self.by_old = {f["old"]: f for f in self.files if f["old"]}
        self.by_new = {f["new"]: f for f in self.files if f["new"]}
        self.names = dict(spec.get("renames", []))
        self.norm = make_norm(spec.get("ignore", []), spec.get("renames", []))
        self.test = re.compile(spec.get("testPattern") or r"(_test\.|\.test\.|\.spec\.|(^|/)(tests?|__tests__|testdata)/)")
        self.rem = {(f["old"], n) for f in self.files for h in f["hunks"] for n in h["R"]}
        self.add = {(f["new"], n) for f in self.files for h in f["hunks"] for n in h["A"]}
        self.moves = [p for m in spec.get("moves", []) for p in self.move(m)]
        ids = collections.Counter(m.get("id") for m in spec.get("moves", []))
        if ids and ids.most_common(1)[0][1] > 1:
            fail(f"two moves share the id {ids.most_common(1)[0][0]!r}")
        self.score(self.moves)
        for id_ in ids:
            parts = [m for m in self.moves if m["id"] == id_]
            whole = dict(parts[0])
            if whole["o"] and whole["n"]:
                whole["pct"] = whole_pct(parts)
            for m in parts:
                m["k"] = m["want"] or self.kind(whole)

    def T(self, side, p):
        return self.r.text(self.base if side == "o" else self.head, p)

    def is_test(self, p):
        return bool(self.test.search(p))

    def span(self, m, key, ref, side):
        if not ref:
            return None, None
        x = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", ref) or fail(f"move {m['id']!r}: write {key} as path:first-last, got {ref!r}")
        p, a, b = x[1], int(x[2]), int(x[3] or x[2])
        known = self.by_old if side == "o" else self.by_new
        if p not in known:
            fail(f"move {m['id']!r}: {p} is not a changed {'old' if side == 'o' else 'new'} file")
        n = len(self.T(side, p))
        if not 1 <= a <= b <= n:
            fail(f"move {m['id']!r}: {p} has {n} lines, so {a}-{b} is out of range")
        return p, (a, b)

    def move(self, m):
        """One entry per range. A move can list several ranges between the same two files."""
        for k in ("id", "title"):
            if not m.get(k):
                fail(f"a move has no {k}: {m}")
        bad = set(m) - {"id", "title", "from", "to", "kind", "note", "tag", "label", "group"}
        if bad:
            fail(f"move {m['id']!r}: unknown fields {sorted(bad)}")
        A, B = ([x] if isinstance(x, str) else x or [] for x in (m.get("from"), m.get("to")))
        if not A and not B:
            fail(f"move {m['id']!r} needs from, to or both")
        if A and B and len(A) != len(B):
            fail(f"move {m['id']!r}: from has {len(A)} ranges and to has {len(B)}, but they pair up in order")
        if m.get("kind") not in (None, "moved", "light", "rework", "edit", "new", "gone"):
            fail(f"move {m['id']!r}: unknown kind {m['kind']!r}")
        out = []
        for a, b in itertools.zip_longest(A, B):
            (o, s), (n, d) = self.span(m, "from", a, "o"), self.span(m, "to", b, "n")
            out.append(dict(id=m["id"], title=m["title"], o=o, s=s, n=n, d=d, want=m.get("kind"), k=None))
        if len({(p["o"], p["n"]) for p in out}) > 1:
            fail(f"move {m['id']!r} spans more than one pair of files. Write one move per pair")
        return out

    def same_file(self, l):
        return l["o"] and l["n"] and self.by_old[l["o"]]["new"] == l["n"]

    def kind(self, l):
        if not l["o"]:
            return "new"
        if not l["n"]:
            return "gone"
        if self.same_file(l):
            return "edit"
        return "moved" if l["pct"] == 100 else "light" if l["pct"] >= 80 else "rework"

    # ----- line matching -----
    def get(self, side, p, r):
        return [(n, self.T(side, p)[n - 1]) for n in range(r[0], r[1] + 1)]

    def align(self, A, B):
        na, nb, out = [self.norm(t) for _, t in A], [self.norm(t) for _, t in B], []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, na, nb, False).get_opcodes():
            if op == "equal":
                out += zip(range(i1, i2), range(j1, j2)); continue
            if (i2 - i1) * (j2 - j1) > 40000:  # too big to compare every pair
                continue
            j = j1
            for i in range(i1, i2):
                if len(na[i]) < 3:
                    continue
                c = [(ratio(na[i], nb[q]), -q) for q in range(j, j2) if len(nb[q]) > 2]
                c = [x for x in c if x[0] > .6]
                if c:
                    b = -max(c)[1]; out.append((i, b)); j = b + 1
        return out

    def mark(self, a, b):
        """How a line changed, and its text split into [changed?, text] pieces for each side."""
        if a == b:
            return "same", [[0, a]], [[0, b]]
        ta, tb, x, y = tokens(a), tokens(b), [], []
        name = self.norm(a) == self.norm(b)
        ka, kb = (ta, tb) if name else ([self.names.get(t, t) for t in T] for T in (ta, tb))  # in an edited line, a rename is not the edit

        def push(out, op, t):
            t = "".join(t)
            lead = t[:len(t) - len(t.lstrip())] if op != "equal" else ""
            if lead:
                out.append([0, lead])
            if t[len(lead):]:
                out.append([int(op != "equal"), t[len(lead):]])
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ka, kb, False).get_opcodes():
            push(x, op, ta[i1:i2]); push(y, op, tb[j1:j2])
        return ("name" if name else "chg"), x, y

    def score(self, links):
        so, sn, rank = {}, {}, {"same": 3, "name": 2, "chg": 1}
        for l in links:
            if not l["o"] or not l["n"]:
                l["pct"], l["c"], l["same"] = None, None, 0; continue
            A, N, same = self.get("o", l["o"], l["s"]), self.get("n", l["n"], l["d"]), 0
            for i, j in self.align(A, N):
                st, x, y = self.mark(A[i][1], N[j][1])
                same += st != "chg" and not blank(A[i][1])
                for tbl, key, t in ((so, (l["o"], A[i][0]), x), (sn, (l["n"], N[j][0]), y)):
                    if key not in tbl or rank[st] > rank[tbl[key][0]]:
                        tbl[key] = (st, t)
            c = [sum(not blank(t) for _, t in X) for X in (A, N)]
            l["same"] = same
            l["pct"], l["c"] = round(100 * same / max(max(c), 1)), c
        return so, sn

    def owner(self, side, p, n):
        """The narrowest move holding this line, so a line in two ranges is counted once."""
        f, r = ("o", "s") if side == "o" else ("n", "d")
        c = [m for m in self.moves if m[f] == p and m[r][0] <= n <= m[r][1]]
        return min(c, key=lambda m: (m[r][1] - m[r][0], bool(self.same_file(m)))) if c else None

    def leftover(self, f):
        """Lines of each hunk that no move covers, as (removed, added, real edit?)."""
        for h in f["hunks"]:
            R = [n for n in h["R"] if not self.owner("o", f["old"], n)]
            A = [n for n in h["A"] if not self.owner("n", f["new"], n)]
            if R or A:
                r, a = self.unmatched(f, R, A)
                yield h, R, A, r, a

    def unmatched(self, f, R, A):
        """Leftover lines that are more than names, imports, comments and blanks."""
        r = [(n, self.norm(self.T("o", f["old"])[n - 1])) for n in R if not trivial(self.T("o", f["old"])[n - 1])]
        a = [(n, self.norm(self.T("n", f["new"])[n - 1])) for n in A if not trivial(self.T("n", f["new"])[n - 1])]
        both = collections.Counter(t for _, t in r) & collections.Counter(t for _, t in a)

        def drop(X):
            c, out = both.copy(), []
            for n, t in X:
                if c[t] > 0:
                    c[t] -= 1
                else:
                    out.append(n)
            return out
        return drop(r), drop(a)

    def in_place(self, rec, folds):
        """Edits no move covers, plus markers where code arrived from another file."""
        old, new, L = rec["old"], rec["new"], []

        def runs(X):
            o = []
            for n in X:
                if o and o[-1][-1] == n - 1:
                    o[-1].append(n)
                else:
                    o.append([n])
            return o
        for h, R, A, r, a in self.leftover(rec):
            if not r and not a:
                folds.append(dict(R=R, A=A, at=h["at"][0])); continue
            one = len(runs(R)) <= 1 and len(runs(A)) <= 1
            for x, y in [(R, A)] if one else [(z, []) for z in runs(R)] + [([], z) for z in runs(A)]:
                s, d = (x[0], x[-1]) if x else None, (y[0], y[-1]) if y else None
                q = L[-1] if L else None
                if q and s and d and q["s"] and q["d"] and s[0] - q["s"][1] <= 6 and d[0] - q["d"][1] <= 6 \
                        and not any(self.owner("o", old, n) for n in range(q["s"][1], s[0])) and not any(self.owner("n", new, n) for n in range(q["d"][1], d[0])):
                    q["s"], q["d"] = (q["s"][0], s[1]), (q["d"][0], d[1]); continue
                L.append(dict(o=old if s else None, s=s, n=new if d else None, d=d, k="edit" if s and d else "gone" if s else "new", id="", auto=1, at=h["at"][0] + .5))
        for m in self.moves:
            if m["n"] == new and not self.same_file(m):
                at = max([h["at"][0] for h in rec["hunks"] if h["at"][1] <= m["d"][0]] or [0]) + .5
                L.append(dict(o=None, s=None, n=new, d=m["d"], k=m["k"], id=m["id"], auto=1, at=at, frm=m["o"] or "+new"))
        return L

# ---------- types ----------
def find_member(ch, side, t, label, where):
    """Where a field or method is declared, so clicking it can show the code."""
    if where:
        m = re.fullmatch(r"(.+):(\d+)", where) or fail(f"write a member's place as path:line, got {where!r}")
        return [m[1], int(m[2])]
    if not t.get("file"):
        fail(f"type {t['name']} needs a file")
    try:
        T = ch.T(side, t["file"])
    except SystemExit:
        fail(f"type {t['name']}: no {'old' if side == 'o' else 'new'} file {t['file']}")
    ty = re.escape(t["name"].split(".")[-1])
    name = re.escape(re.match(r"[\w.]*\w", label)[0].split(".")[-1])
    decl = next((i for i, l in enumerate(T) if re.search(rf"\b(type|class|interface|struct|enum|trait|record)\s+{ty}\b", l)), None)
    method = rf"\bfunc\s*\([^)]*\b{ty}\b[^)]*\)\s*{name}\b"
    for i, l in enumerate(T):
        if re.search(method, l):
            return [t["file"], i + 1]
    for i in range((decl + 1) if decl is not None else 0, len(T)):
        if re.search(rf"\b{name}\b", T[i]) and not COMMENT.match(T[i]):
            return [t["file"], i + 1]
    fail(f"cannot find {label!r} of {t['name']} in {t['file']}. Add its place as \"label | note | path:line\"")
