"""opendbc_test.sh must exit with test.sh's status, accept a commit, and fetch from a local repo."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

ENV = dict(os.environ)
ENV.update({
  "GIT_AUTHOR_NAME": "test", "GIT_COMMITTER_NAME": "test",
  "GIT_AUTHOR_EMAIL": "test@example.invalid", "GIT_COMMITTER_EMAIL": "test@example.invalid",
})


def find_bash():
  if os.name != "nt":
    return shutil.which("bash")
  git_exe = shutil.which("git")
  if git_exe is None:
    return None
  git_path = Path(git_exe).resolve()
  for parent in (git_path.parents[1], git_path.parents[2]):
    for rel in ("bin/bash.exe", "usr/bin/bash.exe"):
      cand = parent / rel
      if cand.exists():
        return str(cand)
  return None


def git(*args, cwd):
  return subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=cwd, check=True, capture_output=True, text=True, env=ENV)


def write(path, text):
  with open(path, "w", newline="\n") as f:
    f.write(text)


class TestOpendbcTestSh(unittest.TestCase):
  def setUp(self):
    self.bash = find_bash()
    if self.bash is None:
      self.fail("no Git bash found")
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    self.addCleanup(tmp.cleanup)
    root = Path(tmp.name)
    self.src = root / "src"
    self.clone = root / "clone"
    self.src.mkdir()
    git("init", "-q", "-b", "main", cwd=self.src)
    write(self.src / ".gitattributes", "* -text\n")
    write(self.src / "setup.sh", "mkdir -p .venv/lib/python3.12/site-packages\n")
    write(self.src / "test.sh", '#!/usr/bin/env bash\necho "Ran 1 test"\necho "FAILED (failures=1)"\nexit 1\n')
    for name in ("setup.sh", "test.sh"):
      os.chmod(self.src / name, 0o755)
    git("add", "--chmod=+x", "setup.sh", "test.sh", cwd=self.src)
    git("add", ".gitattributes", cwd=self.src)
    git("commit", "-q", "-m", "failing suite", cwd=self.src)
    self.fail_sha = git("rev-parse", "HEAD", cwd=self.src).stdout.strip()

    write(self.src / "test.sh", '#!/usr/bin/env bash\necho "Ran 1 test"\necho "OK"\nexit 0\n')
    git("add", "--chmod=+x", "test.sh", cwd=self.src)
    git("commit", "-q", "-m", "passing suite", cwd=self.src)
    self.pass_sha = git("rev-parse", "HEAD", cwd=self.src).stdout.strip()
    git("clone", "-q", str(self.src), str(self.clone), cwd=root)

  def run_script(self, ref):
    proc = subprocess.run([self.bash, "tools/ody/opendbc_test.sh", ref, self.clone.as_posix(), self.src.as_posix()],
                          cwd=REPO, capture_output=True, text=True, timeout=120)
    head = git("rev-parse", "HEAD", cwd=self.clone).stdout.strip()
    msg = f"returncode={proc.returncode}\nstdout={proc.stdout}\nstderr={proc.stderr}"
    return proc, head, msg

  def test_failing_commit_fails(self):
    proc, head, msg = self.run_script(self.fail_sha)
    self.assertEqual(proc.returncode, 1, msg)
    self.assertEqual(head, self.fail_sha, msg)
    for text in ("test.sh FAILED", "Ran 1 test", "FAILED (failures=1)"):
      self.assertIn(text, proc.stdout, msg)

  def test_passing_commit_passes(self):
    proc, head, msg = self.run_script(self.pass_sha)
    self.assertEqual(proc.returncode, 0, msg)
    self.assertEqual(head, self.pass_sha, msg)
    for text in ("test.sh OK", "Ran 1 test"):
      self.assertIn(text, proc.stdout, msg)

  def test_branch_name_still_works(self):
    _, head, msg = self.run_script(self.fail_sha)
    self.assertEqual(head, self.fail_sha, msg)
    proc, head, msg = self.run_script("main")
    self.assertEqual(proc.returncode, 0, msg)
    self.assertEqual(head, self.pass_sha, msg)

  def test_prepush_wiring(self):
    lines = (REPO / "tools/ody/prepush.sh").read_text().splitlines()
    suite = [line for line in lines if "opendbc_suite" in line]
    self.assertTrue(suite, "no opendbc_suite line")
    for line in suite:
      self.assertIn("git rev-parse HEAD:opendbc_repo", line)
      self.assertIn("$ROOT/opendbc_repo", line)
      self.assertNotIn("--abbrev-ref", line)
    self.assertTrue(any(line.startswith("step ") and "tools/ody/tests" in line for line in lines), "no step runs tools/ody/tests")
    for script in ("tools/ody/prepush.sh", "tools/ody/opendbc_test.sh"):
      proc = subprocess.run([self.bash, "-n", script], cwd=REPO, capture_output=True, text=True)
      self.assertEqual(proc.returncode, 0, f"{script}: returncode={proc.returncode}\nstdout={proc.stdout}\nstderr={proc.stderr}")

  def test_readme_names_pinned_commit(self):
    text = (REPO / "tools/ody/README.md").read_text()
    start = text.index("## 1. opendbc suite")
    end = text.find("\n## ", start + 1)
    section = text[start:end if end != -1 else len(text)]
    self.assertIn("HEAD:opendbc_repo", section)


if __name__ == "__main__":
  unittest.main()
