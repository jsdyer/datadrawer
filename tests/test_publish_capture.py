"""Exercise both sides of the retry with a local bare repo and a shallow runner."""

import os, subprocess, tempfile, unittest
from pathlib import Path

script = Path(__file__).resolve().parents[1] / "scripts/publish-capture.sh"


class ConcurrentPush(unittest.TestCase):
    def race(self, conflict, concurrent=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = dict(
                os.environ,
                GIT_CONFIG_GLOBAL=os.devnull,
                GIT_CONFIG_NOSYSTEM="1",
                GIT_AUTHOR_NAME="Fixture",
                GIT_COMMITTER_NAME="Fixture",
                GIT_AUTHOR_EMAIL="test@example.invalid",
                GIT_COMMITTER_EMAIL="test@example.invalid",
                GIT_ALLOW_PROTOCOL="file",
            )

            def git(cwd, *args):
                return subprocess.check_output(
                    ["git", *args],
                    cwd=cwd,
                    env=env,
                    stderr=subprocess.STDOUT,
                    text=True,
                ).strip()

            remote = root / "remote"
            author = root / "author"
            runner = root / "runner"
            git(root, "init", "--bare", "-b", "main", str(remote))
            git(root, "clone", remote.as_uri(), str(author))
            (author / "web/data").mkdir(parents=True)
            (author / "web/data/sample").write_text("initial")
            git(author, "add", ".")
            git(author, "commit", "-m", "base")
            git(author, "push", "origin", "main")
            git(root, "clone", "--depth=1", remote.as_uri(), str(runner))
            (runner / "web/data/sample").write_text("observed")
            git(runner, "commit", "-am", "capture")
            path = concurrent or ("web/data/sample" if conflict else "app")
            (author / path).write_text("new")
            git(author, "add", ".")
            git(author, "commit", "-m", "concurrent")
            git(author, "push", "origin", "main")
            # Stand in for the expensive checks, including this suite itself.
            for name in ["python3", "node"]:
                f = root / name
                f.write_text('#!/bin/sh\necho "$@" >> checks\n')
                f.chmod(0o755)
            env["PATH"] = str(root) + os.pathsep + env["PATH"]
            result = subprocess.run(
                ["bash", str(script)],
                cwd=runner,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode != 0, conflict, result.stderr)
            self.assertEqual(
                git(remote, "show", "main:web/data/sample"),
                (("new" if path == "web/data/sample" else "initial") if conflict else "observed"),
            )
            if not conflict:
                self.assertEqual(git(remote, "show", "main:"+path), "new")
                self.assertIn("tests/browser_smoke.py", (runner / "checks").read_text())

    def test_recheck_on_new_app(self):
        self.race(False)

    def test_stop_on_changed_data(self):
        self.race(True)

    def test_recheck_on_directory_only_edits(self):
        for file in ('source-guides.json', 'companion-apis.json', 'tool-proposals.json'):
            with self.subTest(file=file):
                self.race(False, 'web/data/'+file)

    def test_unrelated_archived_observation_still_stops_retry(self):
        self.race(True, 'web/data/observations.json')
