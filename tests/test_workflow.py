import pathlib
import unittest

ROOT = pathlib.Path(__file__).parent.parent
WF = ROOT / ".github" / "workflows" / "weekly.yml"


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = WF.read_text(encoding="utf-8")

    def test_runs_tests_build_and_deploy(self):
        for needle in ("python -m unittest discover -s tests -t .", "python run.py",
                       "actions/deploy-pages", "path: site"):
            self.assertIn(needle, self.text)

    def test_caches_raw_reports_instead_of_committing_them(self):
        self.assertIn("path: data/raw", self.text)
        self.assertIn("restore-keys: raw-", self.text)
        self.assertIn("data/raw/", (ROOT / ".gitignore").read_text())
        self.assertNotIn("git add data/raw", self.text)
        self.assertIn("git add data/out site/data", self.text)

    def test_tests_run_before_download(self):
        self.assertLess(self.text.index("unittest discover"), self.text.index("python run.py"))

    def test_launch_files_exist(self):
        for name in ("LAUNCH.md", "ISSUES.md", "README.md", "LICENSE"):
            self.assertTrue((ROOT / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
