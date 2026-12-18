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
        shutil.copy(Path(__file__).absolute().parents[1] / "scripts/publish-pages.sh", self.script)
        (self.script.parents[1] / "capabilities.json").write_text('{"repos":{}}')
        (self.script.parents[1] / "build.py").write_text(
            "import pathlib, sys\n"
            "assert sys.argv[-2:] == ['--exclude', 'hidden']\n"
            "if '--check' in sys.argv: sys.exit(1)\n"
            "out = pathlib.Path(sys.argv[2])\n"
            "out.mkdir()\n"
            "(out / 'code-map.html').write_text('map')\n"
        )
        self.meta = self.root / "xian-meta"
        (self.meta / "scripts").mkdir(parents=True)
        (self.meta / "scripts/graphify_workspace.py").write_text(
            "from pathlib import Path\nPath('refreshed').touch()\n"
        )
        repos = [{"name": name} for name in ("xian-meta", "xian-bridge", "hidden", "example")]
        (self.meta / "workspace-repos.json").write_text(json.dumps({"organization": "org", "repos": repos}))
        self.remote = self.root / "org/example.git"
        self.bridge = self.root / "xian-bridge"
        for repo in (self.script.parents[1], self.meta, self.bridge, self.remote):
            repo.mkdir(parents=True, exist_ok=True)
            git(repo, "init", "-q", "-b", "trunk")
            git(repo, "config", "user.name", "Fixture")
            git(repo, "config", "user.email", "fixture@example.org")
            git(repo, "commit", "-q", "--allow-empty", "-m", repo.name)

        gh = self.root / "gh"
        gh.write_text("""#!/bin/sh
case "$*" in
  'repo view org/hidden '*|'repo view org/xian-bridge '*) echo PRIVATE ;;
  'repo view '*) echo PUBLIC ;;
  *pages/builds/latest*) echo "${DEPLOYED-deployed}" ;;
  *contents/revisions.txt?ref=deployed*) cat published ;;
  *) exit 2 ;;
esac
""")
        gh.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}",
                        GITHUB_REPOSITORY="org/xian-map", GIT_CONFIG_COUNT="1",
                        GIT_CONFIG_KEY_0=f"url.{self.root.as_uri()}/.insteadOf",
                        GIT_CONFIG_VALUE_0="https://github.com/")
        self.run_pages("--ci-build")
        self.assertTrue((self.site / "revisions.txt").is_file())
        shutil.copy(self.site / "revisions.txt", self.root / "published")
        shutil.rmtree(self.site)
        shutil.rmtree(self.root / "example")
        (self.root / "refreshed").unlink()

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

    def test_failed_probe_does_not_replace_the_map(self):
        self.remote.rename(self.root / "unavailable")
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_pages()
        self.assertFalse(self.site.exists())

    def test_private_bridge_change_triggers_build(self):
        git(self.bridge, "commit", "--allow-empty", "-qm", "change")
        self.run_pages()
        self.assertTrue((self.root / "refreshed").exists())

    def test_failed_pages_deployment_retries(self):
        self.env["DEPLOYED"] = ""
        self.run_pages()
        self.assertTrue((self.site / "index.html").exists())
