"""Exercise the installed hook and CI entry point in disposable repositories."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECK = str(Path(__file__).with_name("check_secrets.py").resolve())


class SecretChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.run_cmd("git", "init", "-q")
        self.run_cmd("git", "config", "user.name", "Test")
        self.run_cmd("git", "config", "user.email", "test@example.invalid")
        self.run_cmd("git", "config", "commit.gpgsign", "false")
        self.run_cmd(sys.executable, CHECK, "--install")
        self.path = self.repo / "example file.py"
        self.path.write_text('key = os.getenv("HYDRADB_API_KEY")\n')
        self.run_cmd("git", "add", ".")
        self.run_cmd("git", "commit", "-qm", "clean")
        self.base = self.run_cmd("git", "rev-parse", "HEAD").strip()

    def run_cmd(self, *args, fail=False, **env):
        result = subprocess.run(args, cwd=self.repo, env={**os.environ, **env},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode != 0, fail, result.stdout)
        return result.stdout

    def test_staged_secret_redacted(self):
        for mode in ("live", "test"):
            key = "sk_" + mode + "_" + "A" * 12 + "." + "b" * 43
            self.path.write_text("# " + key)
            self.run_cmd("git", "add", ".")
            self.path.write_text("clean")
            out = self.run_cmd("git", "commit", "-qm", "blocked", fail=True)
            self.assertIn("HydraDB API key", out)
            self.assertNotIn(key, out)

    def test_binary_and_bytecode(self):
        self.path.write_bytes(b"\0" + b"AKIA" + b"X" * 16)
        (self.repo / "cache.pyc").write_bytes(b"\0compiled")
        self.run_cmd("git", "add", "-f", ".")
        out = self.run_cmd("git", "commit", "-qm", "blocked", fail=True)
        self.assertIn("AWS access key ID", out)
        self.assertIn("Python bytecode", out)

    def test_ci_catches_deleted_secret_on_new_branch(self):
        self.run_cmd("git", "update-ref", "refs/remotes/origin/main", self.base)
        self.path.write_text("ghp_" + "X" * 36)
        self.run_cmd("git", "commit", "--no-verify", "-qam", "bypass")
        self.path.write_text("clean")
        self.run_cmd("git", "commit", "-qam", "clean up")
        for base in (self.base, "0" * 40):
            out = self.run_cmd(sys.executable, CHECK, "--ci", BASE_SHA=base, fail=True)
            self.assertIn("GitHub token", out)

    def test_existing_hook_preserved(self):
        hook = self.repo / ".git/hooks/pre-commit"
        hook.write_text("# custom hook")
        self.run_cmd(sys.executable, CHECK, "--install", fail=True)
        self.assertEqual(hook.read_text(), "# custom hook")


if __name__ == "__main__":
    unittest.main()
