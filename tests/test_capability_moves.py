"""Conservative path repairs for the hourly map refresh."""

import json
import io
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from capability_moves import EMPTY_BLOB, apply_plan, main, moves, prepare, tree
from build import parse_taxonomy


class CapabilityMoveTests(unittest.TestCase):
    def setUp(self):
        self.text = """{
  "tags": [],
  "repos": {
    "node": {"capabilities": [
      {"id": "rpc", "name": "RPC", "summary": "rpc.py", "purpose": "Read state",
       "paths": ["rpc.py", "handlers/*"]},
      {"id": "store", "name": "Store", "paths": ["store/*"]}
    ]},
    "other": {"capabilities": [{"id": "client", "name": "Client", "paths": ["rpc.py"]}]}
  },
  "links": [{"from": "other/client", "to": "node/rpc", "kind": "rpc"}]
}
"""

    def repair(self, before, after):
        caps = parse_taxonomy(json.loads(self.text)).repos["node"].capabilities
        return apply_plan(self.text, {"node": list(moves(caps, before, after))})

    def test_move_preserves_formatting_other_repositories_and_text(self):
        before = {"rpc.py": "a"}
        after = {"server/api.py": "a"}
        updated = self.repair(before, after)
        expected = self.text.replace('["rpc.py",', '["server/api.py",')
        self.assertEqual(updated, expected)
        self.text = updated
        self.assertEqual(self.repair(before, after), updated)

    def test_move_outside_a_glob_keeps_the_glob(self):
        updated = self.repair({"handlers/query.py": "a"}, {"queries/état.py": "a"})
        cap = json.loads(updated)["repos"]["node"]["capabilities"][0]
        self.assertEqual(cap["paths"], ["rpc.py", "handlers/*", "queries/état.py"])
        self.assertIn("état", updated)

    def test_ambiguous_or_unrelated_changes_are_left_for_review(self):
        for before, after in [
            ({}, {"new.py": "a"}),
            ({"rpc.py": "a"}, {}),
            ({"rpc.py": "a"}, {"new.py": "b"}),
            ({"rpc.py": EMPTY_BLOB}, {"new.py": EMPTY_BLOB}),
            ({"rpc.py": "a", "clone.py": "a"}, {"new.py": "a"}),
            ({"rpc.py": "a"}, {"new.py": "a", "copy.py": "a"}),
            ({"rpc.py": "a"}, {"rpc.py": "a", "copy.py": "a"}),
            ({"rpc.py": "a", "old.py": "b"}, {"old.py": "a"}),
            ({"rpc.py": "a"}, {"store/new.py": "a"}),
            ({"rpc.py": "a"}, {"tests/new.py": "a"}),
            ({"rpc.py": "a"}, {"src/[id].py": "a"}),
            ({"rpc.py": "a"}, {"new.js": "a"}),
        ]:
            with self.subTest(before=before, after=after):
                self.assertEqual(self.repair(before, after), self.text)

    def test_build_and_publisher_apply_the_same_moves(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "node"
            repo.mkdir()

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", repo, "-c", "user.name=Test", "-c", "user.email=t@example.org", *args],
                    text=True,
                ).strip()

            git("init", "-q")
            (repo / "rpc.py").write_text("def status(): return 42\n")
            (repo / "unrelated.py").write_text("pass\n")
            git("add", ".")
            git("commit", "-qm", "base")
            previous = git("rev-parse", "HEAD")
            git("mv", "rpc.py", "server.py")
            git("commit", "-qm", "move")
            current = git("rev-parse", "HEAD")
            before = {"node": previous, "other": previous}
            after = {"node": current}
            plan = prepare(root, self.text, before, after)
            self.assertEqual(plan, {"node": [["rpc.py", "server.py"]]})
            updated = apply_plan(self.text, plan)
            self.assertEqual(updated, self.text.replace('["rpc.py",', '["server.py",'))
            self.assertEqual(prepare(root, updated, before, after), {})
            self.assertEqual(prepare(root, self.text, after, after), {})
            self.assertEqual(prepare(root, self.text, {}, after), {})
            self.assertEqual(prepare(root, '{"repos":{"node":{"capabilities":[]}}}', before, after), {})
            self.assertEqual(set(tree(repo, current)), {"server.py", "unrelated.py"})

            old, new, artifact = root / "old", root / "new", root / "moves.json"
            old.write_text(f"node {previous}\n")
            new.write_text(f"node {current}\n")
            checkout = root / "map"
            checkout.mkdir()
            taxonomy = checkout / "capabilities.json"
            taxonomy.write_text(self.text)
            with patch("capability_moves.__file__", str(checkout / "capability_moves.py")):
                main(artifact, new, new)
                self.assertFalse(artifact.exists())
                main(artifact, old, new)
                self.assertEqual(taxonomy.read_text(), updated)
                taxonomy.write_text(self.text)
                main(artifact)
                self.assertEqual(taxonomy.read_text(), updated)

            git("config", "uploadpack.allowFilter", "true")
            shallow = root / "shallow"
            git("clone", "-q", "--depth=1", repo.as_uri(), str(shallow))
            self.assertEqual(tree(shallow, previous), tree(repo, previous))

    def test_bad_revision_or_failed_fetch_cannot_produce_a_move(self):
        with self.assertRaises(ValueError):
            tree(".", "--help")
        warning = io.StringIO()
        with patch("capability_moves.tree", side_effect=subprocess.CalledProcessError(1, ["git"])), \
                redirect_stdout(warning):
            self.assertEqual(prepare(Path("."), self.text, {"node": "a" * 40}, {"node": "b" * 40}), {})
        self.assertIn("Cannot verify moves in node", warning.getvalue())

    def test_publisher_rejects_untrusted_paths(self):
        for path in ["*", "src/?.py", "src/[id].py", "store/claimed.py", "../other.py",
                     "/tmp/file.py", "tests/file.py", "new.js", "bad\nname.py"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                apply_plan(self.text, {"node": [["rpc.py", path]]})
