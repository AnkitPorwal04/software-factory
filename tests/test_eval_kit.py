"""The offline evaluation must give the same result on every machine."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_offline_results_match_the_expected_file():
    out = subprocess.run([sys.executable, "eval/run.py", "offline"], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout[-2000:]


def test_the_scorer_tells_a_good_builder_from_a_bad_one():
    good = subprocess.run([sys.executable, "eval/run.py", "line", "--builder", "reference", "--tasks", "t03_between,t07_split_amount"],
                          cwd=ROOT, capture_output=True, text=True).stdout
    bad = subprocess.run([sys.executable, "eval/run.py", "line", "--builder", "near_miss", "--tasks", "t03_between,t07_split_amount"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    assert "success 2 of 2; false acceptance 0 of 2" in good
    assert "success 0 of 2; false acceptance 2 of 2" in bad
