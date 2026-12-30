import contextlib, copy, fcntl, io, json, os, pathlib, re, subprocess, sys, tempfile, threading, unittest
from unittest import mock

import artery, window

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

    def test_build_says_which_lines_no_move_explains(self):
        old = body(20)
        spec = self.change({"a.go": old, "b.go": ["// b"]}, {"a.go": old[:5], "b.go": ["// b", *old[5:15]]},
                           moves=[dict(id="m", title="M", **{"from": "a.go:6-15", "to": "b.go:2-11"})])
        (self.dir / "change.json").write_text(json.dumps(spec))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            artery.build(self.dir / "change.json", self.dir / "page.html")
        self.assertRegex(out.getvalue(), r"edit:a\.go +old 16-20\n")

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

    def test_the_readers_signing_and_hooks_do_not_get_in_the_way(self):
        (self.dir / "hooks").mkdir()
        hook = self.dir / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        config = self.dir / "gitconfig"
        config.write_text(f"[commit]\n\tgpgSign = true\n[gpg]\n\tprogram = false\n[core]\n\thooksPath = {hook.parent}\n")
        with mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=str(config)):
            self.assertEqual(self.build(self.change({"a.go": ["a"]}, {"a.go": ["b"]}))["files"], 1)

    def test_start_on_local_work_leaves_out_what_landed_on_main_since(self):
        repo = self.dir / "repo"
        repo.mkdir()
        git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout
        def commit(name):
            (repo / name).write_text(name + "\n")
            git("add", "."); git("commit", "-qm", "Add " + name)
        git("init", "-q", "-b", "main")
        commit("first.txt")
        git("checkout", "-qb", "topic")
        commit("mine.txt")
        git("checkout", "-q", "main")
        commit("theirs.txt")
        git("checkout", "-q", "topic")
        (repo / "draft.txt").write_text("draft\n")
        for what, files in (("main", 2), ("main..topic", 1)):
            change = self.dir / f"{files}.json"
            with contextlib.redirect_stdout(io.StringIO()):
                artery.start(what, str(repo), str(change))
            d = self.build(json.loads(change.read_text()))
            self.assertEqual((d["files"], d["removed"]), (files, 0))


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


class Window(Case):
    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, ARTERY_HOME=str(self.dir), ARTERY_APP=str(self.dir / "missing"))
        env.start()
        self.addCleanup(env.stop)
        self.spec = self.example()

    def show(self, focus="", patience=3):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            window.show(self.spec, self.data(), self.dir / "change.json", focus, patience=patience)
        return out.getvalue(), json.loads((self.folder() / "view.json").read_text())

    def data(self):
        with tempfile.TemporaryDirectory() as tmp:
            return artery.page_data(self.spec, self.dir, tmp)

    def folder(self):
        return window.folder(self.spec, self.dir / "change.json")

    def program(self, body):
        """A stand-in for the window: holds its lock and runs `body`, where took() accepts the newest change."""
        app = self.dir / "app"
        app.write_text(f"""#!{sys.executable}
import fcntl, json, pathlib, sys, time
d = pathlib.Path(sys.argv[1])
lock = open(d / ".window.lock", "a")
fcntl.flock(lock, fcntl.LOCK_EX)
def took():
    turn = json.loads((d / "view.json").read_text())["turn"]
    (d / "state.json").write_text(json.dumps(dict(turn=turn)))
def serve(seconds):
    end = time.time() + seconds
    while time.time() < end:
        took(); time.sleep(0.02)
{body}
""")
        app.chmod(0o755)
        os.environ["ARTERY_APP"] = str(app)

    def test_every_changed_line_reaches_the_window(self):
        v = window.shape(self.data())
        lines = [l for i in v["items"] for b in i["blocks"] for l in ((b["old"] or {}).get("lines") or [])]
        self.assertEqual(sum(i["old"] for i in v["items"]), 134)
        self.assertEqual(sum(i["new"] for i in v["items"]), 190)
        self.assertIn("window", "".join(p["text"] for l in lines for p in l["pieces"]))

    def test_showing_again_updates_the_open_window(self):
        self.program("serve(4)")
        said, first = self.show()
        self.assertIn("Opened a window", said)
        self.spec["look"][0]["title"] = "Something else"
        said, second = self.show("refund")
        self.assertIn("Updated the open window", said)
        self.assertEqual((second["looks"][0]["title"], second["open"]), ("Something else", "i:refund"))
        self.assertGreater(second["turn"], first["turn"])

    def test_a_window_that_closes_without_reading_the_change_is_opened_again(self):
        self.program("serve(1)")
        self.folder().mkdir(parents=True)
        lock = open(self.folder() / ".window.lock", "a")
        fcntl.flock(lock, fcntl.LOCK_EX)
        closing = threading.Timer(0.4, lock.close)
        closing.start()
        self.addCleanup(closing.join)
        self.assertIn("Opened a window", self.show()[0])

    def test_a_window_opened_late_gets_its_full_time_to_start(self):
        self.program("time.sleep(0.8); serve(1)")
        self.folder().mkdir(parents=True)
        lock = open(self.folder() / ".window.lock", "a")
        fcntl.flock(lock, fcntl.LOCK_EX)
        closing = threading.Timer(1.0, lock.close)
        closing.start()
        self.addCleanup(closing.join)
        self.assertIn("Opened a window", self.show(patience=1.5)[0])

    def test_an_open_window_is_updated_when_its_program_is_gone(self):
        self.program("serve(3)")
        self.show()
        (self.dir / "app").unlink()
        self.assertIn("Updated the open window", self.show()[0])

    def test_a_window_that_fails_says_why(self):
        self.program("sys.exit('no desktop here')")
        with self.assertRaises(SystemExit) as e:
            self.show()
        self.assertIn("no desktop here", str(e.exception))

    def test_a_wrong_name_leaves_the_window_alone(self):
        self.program("serve(2)")
        _, before = self.show()
        with self.assertRaises(SystemExit) as e:
            self.show("refnd")
        self.assertIn("i:refund", str(e.exception))
        self.assertEqual(json.loads((self.folder() / "view.json").read_text()), before)

    def test_each_change_has_its_own_window(self):
        at = lambda url, file="change.json": window.folder(dict(link=dict(url=url)) if url else {}, self.dir / file)
        self.assertNotEqual(at("", "one/change.json"), at("", "two/change.json"))
        self.assertNotEqual(at("https://github.com/a/b/pull/1"), at("https://github.com/a/b/pull/12"))
        self.assertEqual(at("https://github.com/a/b/pull/1", "one.json"), at("https://github.com/a/b/pull/1", "two.json"))

    def test_types_with_a_member_on_one_side_can_be_opened(self):
        types = dict(old=[dict(id="Old", members=[{}, {}])], new=[dict(id="New", members=[{}]), dict(id="Bill", members=[{}])],
                     links=[dict(a=0, am=0, b=0, bm=0)])
        self.assertEqual(window.names(dict(looks=[], groups=[], items=[], types=types)), ["t:>Bill", "t:Old>", "t:Old>New"])

    def test_a_missing_program_says_how_to_build_it(self):
        with self.assertRaises(SystemExit) as e:
            self.show()
        self.assertIn("make -C", str(e.exception))

    def test_looking_reports_only_open_windows(self):
        state = dict(title="Open one", looking="look:0", name="Read this", places=["a.go:1-9"], reviewed=[], read=2, steps=5)
        self.folder().mkdir(parents=True)
        lock = open(self.folder() / ".window.lock", "a")
        self.addCleanup(lock.close)
        fcntl.flock(lock, fcntl.LOCK_EX)
        (self.folder() / "state.json").write_text(json.dumps(state))
        (self.dir / "closed").mkdir()
        (self.dir / "closed" / "state.json").write_text(json.dumps(dict(state, title="Closed one")))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            window.looking()
        self.assertIn("Open one", out.getvalue())
        self.assertIn("a.go:1-9", out.getvalue())
        self.assertIn("2 of 5", out.getvalue())
        self.assertNotIn("Closed one", out.getvalue())


if __name__ == "__main__":
    unittest.main()
