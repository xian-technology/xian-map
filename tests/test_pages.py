"""Exercise the Pages script against local Git remotes and a stub GitHub API."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


class PagesRefreshTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.site = self.root / "site"
        self.script = self.root / "xian-map/scripts/publish-pages.sh"
        self.script.parent.mkdir(parents=True)
        source = Path(__file__).absolute().parents[1]
        shutil.copy(source / "scripts/publish-pages.sh", self.script)
        self.checkout = self.script.parents[1]
        shutil.copy(source / "capability_moves.py", self.checkout)
        shutil.copy(source / "build.py", self.checkout / "generator.py")
        self.taxonomy = self.checkout / "capabilities.json"
        self.taxonomy.write_text(json.dumps({"repos": {"example": {"capabilities": [
            {"id": "api", "name": "API", "paths": ["api.py"]}
        ]}}}))
        (self.checkout / "build.py").write_text(
            "import pathlib, sys\n"
            "from generator import assign_capability, is_source, parse_taxonomy\n"
            "if __name__ == '__main__':\n"
            "    assert sys.argv[-2:] == ['--exclude', 'hidden']\n"
            "    data = pathlib.Path(__file__).with_name('capabilities.json').read_text()\n"
            "    if '--check' in sys.argv:\n"
            "        if 'rpc.py' in data: sys.exit(0)\n"
            "        print('example: unclaimed file')\n"
            "        sys.exit(1)\n"
            "    out = pathlib.Path(sys.argv[2])\n"
            "    out.mkdir()\n"
            "    (out / 'code-map.html').write_text(data)\n"
        )
        self.meta = self.root / "xian-meta"
        (self.meta / "scripts").mkdir(parents=True)
        (self.meta / "scripts/graphify_workspace.py").write_text(
            "from pathlib import Path\nPath('refreshed').touch()\n"
        )
        repos = [{"name": name} for name in ("xian-meta", "xian-bridge", "hidden", "example")]
        (self.meta / "workspace-repos.json").write_text(json.dumps({"organization": "org", "repos": repos}))
        self.remote = self.root / "org/example.git"
        self.remote.mkdir(parents=True)
        (self.remote / "api.py").write_text("def status(): return 42\n")
        self.bridge = self.root / "xian-bridge"
        for repo in (self.script.parents[1], self.meta, self.bridge, self.remote):
            repo.mkdir(parents=True, exist_ok=True)
            git(repo, "init", "-q", "-b", "trunk")
            git(repo, "config", "user.name", "Fixture")
            git(repo, "config", "user.email", "fixture@example.org")
            git(repo, "add", ".")
            git(repo, "commit", "-q", "--allow-empty", "-m", repo.name)

        gh = self.root / "gh"
        gh.write_text("""#!/bin/sh
case "$*" in
  'repo view org/hidden '*|'repo view org/xian-bridge '*) echo PRIVATE ;;
  'repo view '*) echo PUBLIC ;;
  *pages/builds/latest*) echo "${DEPLOYED-deployed}" ;;
  *contents/revisions.txt?ref=deployed*) cat published ;;
  *POST*pages/builds*) echo queued ;;
  *) exit 2 ;;
esac
""")
        gh.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}",
                        GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.org",
                        GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.org",
                        GITHUB_STEP_SUMMARY=str(self.root / "summary"),
                        GITHUB_REPOSITORY="org/xian-map", GIT_CONFIG_COUNT="1",
                        GIT_CONFIG_KEY_0=f"url.{self.root.as_uri()}/.insteadOf",
                        GIT_CONFIG_VALUE_0="https://github.com/")
        self.run_pages("--ci-build")
        self.assertTrue((self.site / "revisions.txt").is_file())
        shutil.copy(self.site / "revisions.txt", self.root / "published")
        shutil.rmtree(self.site)
        shutil.rmtree(self.root / "example")
        (self.root / "refreshed").unlink()
        (self.root / "summary").unlink()

    def run_pages(self, mode="--ci-refresh"):
        return subprocess.run([self.script, mode, self.site], cwd=self.root, env=self.env,
                              capture_output=True, text=True, check=True)

    def test_unchanged_skips_cloning_indexing_and_publishing(self):
        git(self.remote, "branch", "feature")
        self.run_pages()
        self.assertFalse((self.root / "example").exists())
        self.assertFalse((self.root / "refreshed").exists())
        self.assertFalse(self.site.exists())

    def test_changed_default_branch_builds_from_checked_out_heads(self):
        git(self.remote, "commit", "--allow-empty", "-qm", "change")
        run = self.run_pages()
        revisions = (self.site / "revisions.txt").read_text()
        self.assertIn(git(self.remote, "rev-parse", "HEAD"), revisions)
        self.assertIn(git(self.bridge, "rev-parse", "HEAD"), revisions)
        self.assertNotIn("hidden", revisions)
        self.assertTrue((self.site / "index.html").exists())
        self.assertIn("::warning::", run.stdout)
        self.assertIn("example: unclaimed file", (self.root / "summary").read_text())
        self.assertFalse((self.site / "moves.json").exists())

    def test_failed_probe_does_not_replace_the_map(self):
        self.remote.rename(self.root / "unavailable")
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_pages()
        self.assertFalse(self.site.exists())

    def test_move_is_built_and_committed_before_publishing(self):
        git(self.remote, "mv", "api.py", "rpc.py")
        git(self.remote, "commit", "-qm", "move")
        self.run_pages()
        self.assertIn("rpc.py", (self.site / "index.html").read_text())
        self.assertFalse((self.root / "summary").exists())
        # A separate publisher starts from the original trusted checkout.
        git(self.checkout, "restore", "capabilities.json")
        shutil.rmtree(self.root / "example")
        self.run_pages("--ci-verify")
        git(self.checkout, "restore", "capabilities.json")
        shutil.rmtree(self.root / "example")
        saved = (self.site / "moves.json").read_text()
        (self.site / "moves.json").write_text(saved.replace("rpc.py", "forged.py"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_pages("--ci-verify")
        git(self.checkout, "restore", "capabilities.json")
        (self.site / "moves.json").write_text(saved)
        origin = self.root / "publisher.git"
        git(self.root, "init", "--bare", "-q", str(origin))
        git(self.checkout, "remote", "add", "origin", str(origin))
        git(self.checkout, "push", "-q", "origin", "HEAD:main")
        subprocess.run([self.script, "--ci-publish", self.site / "index.html"],
                       cwd=self.root, env=self.env, check=True, capture_output=True)
        self.assertEqual(git(origin, "diff", "--name-only", "main~", "main"), "capabilities.json")
        self.assertIn("rpc.py", git(origin, "show", "main:capabilities.json"))
        self.assertIn(git(origin, "rev-parse", "main"), git(origin, "show", "gh-pages:revisions.txt"))
        self.assertNotIn("moves.json", git(origin, "ls-tree", "--name-only", "gh-pages"))

    def test_private_bridge_change_triggers_build(self):
        git(self.bridge, "commit", "--allow-empty", "-qm", "change")
        self.run_pages()
        self.assertTrue((self.root / "refreshed").exists())

    def test_failed_pages_deployment_retries(self):
        self.env["DEPLOYED"] = ""
        self.run_pages()
        self.assertTrue((self.site / "index.html").exists())
