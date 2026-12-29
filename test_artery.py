import contextlib, copy, io, json, pathlib, re, subprocess, tempfile, unittest

import artery

EXAMPLE = json.loads((artery.HERE / "example/change.json").read_text())


def body(n, name="step"):
    return [f"\t{name}{i}(alpha, beta, {i})" for i in range(n)]


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = pathlib.Path(d.name)

    def build(self, spec):
        (self.dir / "change.json").write_text(json.dumps(spec))
        with contextlib.redirect_stdout(io.StringIO()):
            artery.build(self.dir / "change.json", self.dir / "page.html")
        self.html = (self.dir / "page.html").read_text()
        return json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', self.html, re.S)[1])

    def rejects(self, spec, words):
        with self.assertRaises(SystemExit) as e:
            self.build(spec)
        self.assertIn(words, str(e.exception))
        self.assertFalse((self.dir / "page.html").exists())

    def example(self, **over):
        s = copy.deepcopy(EXAMPLE)
        s["source"] = {k: str(artery.HERE / "example" / k) for k in ("before", "after")}
        return dict(s, **over)

    def write(self, side, files):
        (self.dir / side).mkdir(exist_ok=True)
        for path, data in files.items():
            p = self.dir / side / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data if isinstance(data, bytes) else ("\n".join(data) + "\n").encode())

    def change(self, before, after, **over):
        self.write("before", before)
        self.write("after", after)
        return dict(dict(title="T", source=dict(before="before", after="after")), **over)


class Counting(Case):
    def test_every_changed_line_has_one_owner(self):
        d = self.build(self.example())
        self.assertEqual((d["removed"], d["added"]), (134, 190))
        self.assertEqual(sum(i["l"] for i in d["items"].values()), 134)
        self.assertEqual(sum(i["r"] for i in d["items"].values()), 190)

    def test_a_small_edit_inside_a_big_move_is_not_folded_away(self):
        old = body(60)
        new = old[:30] + ["\tchargeTwice(card)"] + old[31:]
        d = self.build(self.change({"a.go": old}, {"b.go": new, "a.go": ["// moved"]},
                                   moves=[dict(id="m", title="M", **{"from": "a.go:1-60", "to": "b.go:1-60"})]))
        block = d["items"]["m"]["blocks"][0]
        at = next(i for i, l in enumerate(block["b"]["L"]) if "chargeTwice" in json.dumps(l))
        self.assertTrue(block["b"]["L"][at][1])
        self.assertTrue(block["folds"])
        for f in block["folds"]:
            self.assertFalse(f[2] <= at <= f[3])

    def test_files_with_no_text_changes_are_still_listed(self):
        same = body(20)
        d = self.build(self.change({"old name.go": same, "logo.png": b"\x00\x01", "x.go": ["a"]},
                                   {"new name.go": same, "logo.png": b"\x00\x02", "x.go": ["b"], "blank.txt": b""}))
        self.assertEqual(d["files"], 4)
        self.assertEqual(set(d["empty"]), {"new name.go", "logo.png", "blank.txt"})

    def test_uncommitted_work_is_read_without_touching_the_repo(self):
        repo = self.dir / "repo"
        repo.mkdir()
        git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout
        git("init", "-q")
        (repo / "a.txt").write_text("one\n")
        git("add", "."); git("commit", "-qm", "x")
        (repo / "a.txt").write_text("two\n")
        (repo / "new.txt").write_text("three\n")
        before = git("status", "--porcelain"), git("rev-parse", "HEAD")
        d = self.build(dict(title="T", source=dict(repo="repo", base="HEAD")))
        self.assertEqual((d["removed"], d["added"], d["files"]), (1, 2, 2))
        self.assertEqual((git("status", "--porcelain"), git("rev-parse", "HEAD")), before)


class AgentInput(Case):
    def test_move_outside_the_file_is_rejected(self):
        self.rejects(self.example(moves=[dict(id="m", title="M", **{"from": "orders/order.go:1-9999"})], look=[]), "order.go")

    def test_unknown_field_is_rejected(self):
        self.rejects(self.example(moevs=[]), "moevs")

    def test_look_is_limited_to_four(self):
        self.rejects(self.example(look=[EXAMPLE["look"][1]] * 5), "at most three more")

    def test_type_link_to_a_missing_member_is_rejected(self):
        s = self.example()
        s["types"]["links"][0][2] = "Nope"
        self.rejects(s, "Nope")

    def test_text_cannot_close_the_data_block(self):
        bad = "</script><script>alert(1)</script>"
        d = self.build(self.example(title=bad))
        self.assertEqual(d["title"], bad)
        self.assertNotIn(bad, self.html)


if __name__ == "__main__":
    unittest.main()
