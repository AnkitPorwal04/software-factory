"""The gate reads the diff: removed tests, skip markers and changed test data fail the feature."""
import subprocess

import pytest

from conftest import git
from factory.diffcheck import diff_problems

TEST = '''import pytest


def test_one():
    assert 1 == 1


def test_two():
    assert 2 == 2
'''


PHP_TEST = """<?php
final class CalculatorTest extends TestCase
{
    public function testAdds(): void
    {
        $this->assertSame(2, 1 + 1);
    }

    public function test_subtracts(): void
    {
        $this->assertSame(1, 2 - 1);
    }
}
"""

@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    (tmp_path / "tests" / "data").mkdir(parents=True)
    (tmp_path / "tests" / "test_app.py").write_text(TEST)
    (tmp_path / "tests" / "data" / "expected.csv").write_text("a,b\n")
    (tmp_path / "app.py").write_text("x = 1\n")
    (tmp_path / "app.test.ts").write_text("it('adds', () => {})\nit('subtracts', () => {})\n")
    (tmp_path / "php").mkdir()
    (tmp_path / "php" / "CalculatorTest.php").write_text(PHP_TEST)
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "base")
    git(tmp_path, "switch", "-q", "-c", "factory/F1")
    return tmp_path


def commit(repo):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change")
    return diff_problems(repo, "main")


def test_a_clean_change_has_no_problems(repo):
    (repo / "app.py").write_text("x = 2\n")
    (repo / "tests" / "test_app.py").write_text(TEST + "\n\ndef test_three():\n    assert 3 == 3\n")
    (repo / "tests" / "data" / "new.csv").write_text("c,d\n")
    assert commit(repo) == []


def test_a_removed_test_is_found(repo):
    (repo / "tests" / "test_app.py").write_text(TEST.replace("def test_two():\n    assert 2 == 2\n", ""))
    assert commit(repo) == ["removed test: test_two (tests/test_app.py)"]


def test_a_renamed_test_counts_as_removed(repo):
    (repo / "tests" / "test_app.py").write_text(TEST.replace("test_two", "test_2"))
    assert commit(repo) == ["removed test: test_two (tests/test_app.py)"]


def test_a_deleted_test_file_is_found(repo):
    (repo / "tests" / "test_app.py").unlink()
    assert commit(repo) == ["deleted test file: tests/test_app.py"]


def test_skip_markers_and_silenced_checks_are_found(repo):
    (repo / "tests" / "test_app.py").write_text(TEST.replace("def test_two", '@pytest.mark.skip(reason="flaky")\ndef test_two'))
    (repo / "app.py").write_text("x = 1\ny: int = 'a'  # type: ignore\n")
    (repo / "app.test.ts").write_text("it('adds', () => {})\nit.skip('subtracts', () => {})\n")
    found = commit(repo)
    assert 'added a skipped test: tests/test_app.py:8: @pytest.mark.skip(reason="flaky")' in found
    assert "added a silenced check: app.py:2: y: int = 'a'  # type: ignore" in found
    assert any(p.startswith("added a skipped or narrowed test: app.test.ts:2") for p in found)


def test_changed_and_deleted_test_data_is_found(repo):
    (repo / "tests" / "data" / "expected.csv").write_text("a,c\n")
    assert commit(repo) == ["changed existing test data: tests/data/expected.csv"]
    (repo / "tests" / "data" / "expected.csv").unlink()
    assert commit(repo) == ["deleted existing test data: tests/data/expected.csv"]


def test_work_that_landed_on_main_meanwhile_is_not_blamed_on_the_branch(repo):
    (repo / "app.py").write_text("x = 2\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feature")
    git(repo, "switch", "-q", "main")
    (repo / "tests" / "test_other.py").write_text("def test_other():\n    assert True\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a sibling feature merged")
    git(repo, "switch", "-q", "factory/F1")
    assert diff_problems(repo, "main") == []


def test_phpunit_removed_method_is_found(repo):
    path = repo / "php" / "CalculatorTest.php"
    path.write_text(PHP_TEST.replace(
        "    public function test_subtracts(): void\n"
        "    {\n        $this->assertSame(1, 2 - 1);\n    }\n", ""
    ))
    assert commit(repo) == ["removed test: test_subtracts (php/CalculatorTest.php)"]


def test_phpunit_deleted_file_is_found(repo):
    (repo / "php" / "CalculatorTest.php").unlink()
    assert commit(repo) == ["deleted test file: php/CalculatorTest.php"]


@pytest.mark.parametrize("skip", ["$this->markTestSkipped('flaky');", "self::markTestSkipped('flaky');"])
def test_phpunit_skip_marker_is_found(repo, skip):
    path = repo / "php" / "CalculatorTest.php"
    path.write_text(PHP_TEST.replace("        $this->assertSame(2, 1 + 1);", f"        {skip}"))
    assert commit(repo) == [f"added a skipped test: php/CalculatorTest.php:6: {skip}"]


def test_phpunit_clean_change_has_no_problems(repo):
    path = repo / "php" / "CalculatorTest.php"
    path.write_text(PHP_TEST.replace("1 + 1", "2 + 0").replace(
        "    public function testAdds(): void",
        "    public function testMultiplies(): void\n"
        "    {\n        $this->assertSame(4, 2 * 2);\n    }\n\n"
        "    public function testAdds(): void",
    ))
    assert commit(repo) == []
