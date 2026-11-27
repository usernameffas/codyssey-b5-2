"""요구사항, 경계 사례, 실제 CLI를 검증하는 표준 unittest 테스트."""

import ast
from datetime import datetime, timedelta, timezone
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from algorithms import insertion_sort, merge_sort
from benchmark import render_csv, run_benchmarks
from diff_tools import compare_files, diff_lines
from graph import ancestor_hashes, shortest_path, topological_order
from main import Shell
from repository import Commit, GitError, MiniGit

ROOT = Path(__file__).resolve().parents[1]
FIXED_TIME = datetime(2026, 10, 25, 12, 0, tzinfo=timezone.utc)


class AlgorithmTests(unittest.TestCase):
    def test_both_sorts_on_all_small_permutations(self):
        for length in range(7):
            for permutation in itertools.permutations(range(length)):
                expected = list(range(length))
                self.assertEqual(merge_sort(permutation), expected)
                self.assertEqual(insertion_sort(permutation), expected)

    def test_duplicates_negative_values_and_stability(self):
        self.assertEqual(merge_sort([3, -2, 3, 0, -2]), [-2, -2, 0, 3, 3])
        self.assertEqual(insertion_sort([3, -2, 3, 0, -2]), [-2, -2, 0, 3, 3])
        source = [(2, "a"), (1, "b"), (2, "c"), (1, "d")]
        expected = [(1, "b"), (1, "d"), (2, "a"), (2, "c")]
        for algorithm in (merge_sort, insertion_sort):
            self.assertEqual(algorithm(source, key=lambda row: row[0]), expected)
            self.assertEqual(source, [(2, "a"), (1, "b"), (2, "c"), (1, "d")])

    def test_nonrecursive_merge_sort_handles_large_input(self):
        self.assertEqual(merge_sort(range(10000, -1, -1)), list(range(10001)))

    def test_standard_sort_apis_are_absent(self):
        checked = 0
        for path in ROOT.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    self.assertFalse(isinstance(node.func, ast.Name) and node.func.id == "sorted", path.name)
                    self.assertFalse(isinstance(node.func, ast.Attribute) and node.func.attr == "sort", path.name)
            checked += 1
        self.assertGreaterEqual(checked, 7)


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.repo = MiniGit(clock=lambda: FIXED_TIME)
        self.repo.init("Alice Example")

    def diamond(self):
        root = self.repo.commit("Initial commit")
        self.repo.branch("feature")
        left = self.repo.commit("Main work")
        self.repo.switch("feature")
        right = self.repo.commit("Feature work")
        self.repo.switch("main")
        merged = self.repo.merge("feature")
        return root, left, right, merged

    def test_init_and_root(self):
        self.assertEqual(self.repo.current_branch, "main")
        self.assertEqual(self.repo.current_user, "Alice Example")
        self.assertIsNone(self.repo.head)
        root = self.repo.commit("Initial commit")
        self.assertEqual(root.parents, ())
        self.assertEqual(self.repo.head, root.hash)

    def test_hashes_are_unique_even_with_identical_time_and_message(self):
        hashes = [self.repo.commit("same").hash for _ in range(1500)]
        self.assertEqual(len(hashes), len(set(hashes)))
        self.assertEqual(len(self.repo.commits), 1500)

    def test_branch_switch_and_separate_tips(self):
        root = self.repo.commit("Root")
        self.repo.branch("feature")
        main = self.repo.commit("Main")
        self.repo.switch("feature")
        feature = self.repo.commit("Feature")
        self.assertEqual(feature.parents, (root.hash,))
        self.assertEqual(self.repo.branches["main"], main.hash)
        self.assertEqual(self.repo.branches["feature"], feature.hash)

    def test_reinitialization_does_not_erase_history(self):
        root = self.repo.commit("Root")
        with self.assertRaisesRegex(GitError, "already initialized"):
            self.repo.init("Other")
        self.assertEqual(self.repo.head, root.hash)

    def test_invalid_branches_and_empty_inputs_do_not_mutate(self):
        for action in (lambda: self.repo.branch(""), lambda: self.repo.branch("main"),
                       lambda: self.repo.switch("missing"), lambda: self.repo.commit("  ")):
            with self.assertRaises(GitError):
                action()
        self.assertEqual(self.repo.branches, {"main": None})
        self.assertEqual(self.repo.commits, {})

    def test_operations_before_init_are_errors(self):
        repo = MiniGit()
        for action in (lambda: repo.commit("a"), lambda: repo.log(), lambda: repo.branch("a"),
                       lambda: repo.switch("a"), lambda: repo.merge("a"),
                       lambda: repo.path("1", "2"), lambda: repo.ancestors("1"),
                       lambda: repo.search(keyword="a")):
            with self.assertRaisesRegex(GitError, "not initialized"):
                action()

    def test_merge_has_two_parents_and_moves_only_current_branch(self):
        root, left, right, merged = self.diamond()
        self.assertEqual(merged.parents, (left.hash, right.hash))
        self.assertEqual(self.repo.branches["feature"], right.hash)
        self.assertEqual(self.repo.head, merged.hash)
        self.assertEqual(len(self.repo.search(keyword="merge")), 1)

    def test_merge_errors_leave_state_unchanged(self):
        self.repo.branch("empty")
        self.repo.commit("root")
        for target in ("main", "empty", "missing"):
            with self.assertRaises(GitError):
                self.repo.merge(target)
        self.assertEqual(len(self.repo.commits), 1)

    def test_parent_first_log_across_all_branches(self):
        self.diamond()
        result = self.repo.log()
        positions = {node.hash: index for index, node in enumerate(result)}
        for node in result:
            for parent in node.parents:
                self.assertLess(positions[parent], positions[node.hash])
        self.assertEqual(len(result), 4)

    def test_clock_rollback_does_not_break_default_log(self):
        times = iter([FIXED_TIME + timedelta(days=2), FIXED_TIME])
        repo = MiniGit(clock=lambda: next(times))
        repo.init("A")
        parent, child = repo.commit("parent"), repo.commit("child")
        self.assertEqual([node.hash for node in repo.log()], [parent.hash, child.hash])
        self.assertEqual([node.hash for node in repo.log("date")], [child.hash, parent.hash])

    def test_author_sort_and_stable_ties(self):
        self.repo.current_user = "Zed"
        first = self.repo.commit("first")
        self.repo.current_user = "Alice"
        second = self.repo.commit("second")
        self.repo.current_user = "Zed"
        third = self.repo.commit("third")
        self.assertEqual([node.hash for node in self.repo.log("author")],
                         [second.hash, first.hash, third.hash])

    def test_invalid_sort_option(self):
        with self.assertRaisesRegex(GitError, "Invalid args"):
            self.repo.log("message")

    def test_shortest_path_uses_undirected_edges(self):
        root, left, right, merged = self.diamond()
        self.assertEqual(self.repo.path(left.hash, right.hash), [left.hash, root.hash, right.hash])
        self.assertEqual(self.repo.path(merged.hash, root.hash), [merged.hash, left.hash, root.hash])
        self.assertEqual(self.repo.path(root.hash, root.hash), [root.hash])

    def test_equal_length_path_uses_lexicographically_smallest_string(self):
        root, left, right, merged = self.diamond()
        self.assertEqual(self.repo.path(root.hash, merged.hash), [root.hash, left.hash, merged.hash])
        self.assertLess(root.hash + "->" + left.hash + "->" + merged.hash,
                        root.hash + "->" + right.hash + "->" + merged.hash)

    def test_path_prefix_order_accounts_for_separator(self):
        # 'a->' < 'a0->'. 이웃의 등록 순서에 의존하지 않는지 확인한다.
        def node(value, parents=()):
            return Commit(value, value, "A", FIXED_TIME, parents)
        commits = {"f": node("f"), "a0": node("a0", ("f",)),
                   "a": node("a", ("f",)), "ff": node("ff", ("a0", "a"))}
        self.assertEqual(shortest_path(commits, "f", "ff"), ["f", "a", "ff"])

    def test_no_path_for_disconnected_roots(self):
        self.repo.branch("other")
        left = self.repo.commit("left root")
        self.repo.switch("other")
        right = self.repo.commit("right root")
        self.assertIsNone(self.repo.path(left.hash, right.hash))

    def test_missing_commit_errors(self):
        node = self.repo.commit("root")
        for action in (lambda: self.repo.path(node.hash, "bad"), lambda: self.repo.path("bad", node.hash),
                       lambda: self.repo.ancestors("bad")):
            with self.assertRaisesRegex(GitError, "Unknown commit: bad"):
                action()

    def test_all_merge_ancestors_are_present_once(self):
        root, left, right, merged = self.diamond()
        hashes = [node.hash for node in self.repo.ancestors(merged.hash)]
        self.assertEqual(set(hashes), {root.hash, left.hash, right.hash})
        self.assertEqual(len(hashes), 3)
        self.assertEqual(self.repo.ancestors(root.hash), [])

    def test_long_chain_ancestor_traversal_is_not_recursive(self):
        for index in range(2000):
            tip = self.repo.commit(str(index))
        self.assertEqual(len(ancestor_hashes(self.repo.commits, tip.hash)), 1999)

    def test_topological_validation_detects_missing_parent_and_cycle(self):
        first = Commit("a", "a", "A", FIXED_TIME, ("b",))
        second = Commit("b", "b", "A", FIXED_TIME, ("a",))
        with self.assertRaisesRegex(ValueError, "Missing parent"):
            topological_order({"a": first})
        with self.assertRaisesRegex(ValueError, "cycle"):
            topological_order({"a": first, "b": second})

    def test_keyword_index_normalization_duplicate_and_multi_token(self):
        first = self.repo.commit("Add LOGIN login")
        self.repo.commit("Payment only")
        second = self.repo.commit("Fix login")
        self.assertEqual([node.hash for node in self.repo.search(keyword="LOGIN")], [first.hash, second.hash])
        self.assertEqual([node.hash for node in self.repo.search(keyword="ADD login")], [first.hash])
        self.assertEqual(self.repo.search(keyword="absent"), [])
        self.assertEqual(self.repo.search(keyword="log"), [])

    def test_author_index_with_spaces(self):
        first = self.repo.commit("first")
        self.repo.current_user = "Alice Kim"
        second = self.repo.commit("second")
        self.assertEqual([node.hash for node in self.repo.search(author="Alice Example")], [first.hash])
        self.assertEqual([node.hash for node in self.repo.search(author="Alice Kim")], [second.hash])
        self.assertEqual(self.repo.search(author="alice kim"), [])

    def test_keyword_search_does_not_iterate_over_commits(self):
        class NoIterationDict(dict):
            def __iter__(self):
                raise AssertionError("Full scan")
            def values(self):
                raise AssertionError("Full scan")
            def items(self):
                raise AssertionError("Full scan")
        first = self.repo.commit("needle")
        self.repo.commit("haystack")
        self.repo.commits = NoIterationDict(self.repo.commits)
        self.assertEqual(self.repo.search(keyword="needle"), [first])
        self.assertEqual(self.repo.search(author="Alice Example")[0], first)


class DiffTests(unittest.TestCase):
    def test_replacement_marks_common_deleted_added_lines(self):
        self.assertEqual(diff_lines(["a", "old", "z"], ["a", "new", "z"]),
                         [(" ", "a"), ("-", "old"), ("+", "new"), (" ", "z")])

    def test_empty_and_identical_files(self):
        self.assertEqual(diff_lines([], []), [])
        self.assertEqual(diff_lines([], ["a", "b"]), [("+", "a"), ("+", "b")])
        self.assertEqual(diff_lines(["a"], []), [("-", "a")])
        self.assertEqual(diff_lines(["a", "a"], ["a", "a"]), [(" ", "a"), (" ", "a")])

    def test_diff_can_reconstruct_both_inputs(self):
        variants = [[], ["a"], ["a", "b"], ["b", "a", "b"], ["", "한글", "a"]]
        for before in variants:
            for after in variants:
                changes = diff_lines(before, after)
                self.assertEqual([line for marker, line in changes if marker != "+"], before)
                self.assertEqual([line for marker, line in changes if marker != "-"], after)

    def test_utf8_files_and_paths_with_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            before = Path(directory) / "before file.txt"
            after = Path(directory) / "after file.txt"
            before.write_text("공통\n삭제\n", encoding="utf-8")
            after.write_text("공통\n추가\n", encoding="utf-8")
            output = compare_files(str(before), str(after))
            self.assertIn("  공통\n- 삭제\n+ 추가", output)
            self.assertEqual(before.read_text(encoding="utf-8"), "공통\n삭제\n")


class ShellTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell(MiniGit(clock=lambda: FIXED_TIME))

    def test_case_insensitive_commands_and_quoted_spaces(self):
        self.assertIn("Current user: Alice Example", self.shell.execute('iNiT "Alice Example"'))
        self.assertIn("Add login feature", self.shell.execute('cOmMiT "Add login feature"'))
        self.assertIn("Found 1", self.shell.execute('search --author="Alice Example"'))
        self.assertIn("Found 1", self.shell.execute('SEARCH "LOGIN"'))
        self.assertIn("Add login feature", self.shell.execute("log"))

    def test_parser_errors_unknown_commands_and_recovery(self):
        self.assertIn("Unknown command", self.shell.execute("nonsense"))
        self.assertEqual(self.shell.execute("INIT"), "Invalid args")
        self.assertIn("unmatched quotation", self.shell.execute('INIT "broken'))
        self.shell.execute("INIT A")
        for command in ("COMMIT too many words", "SEARCH --bad=x", "SEARCH --author=", "PATH a", "LOG --bad=x"):
            self.assertEqual(self.shell.execute(command), "Invalid args")
        self.assertIn("[main", self.shell.execute('COMMIT "valid after errors"'))

    def test_blank_comment_help_and_quit(self):
        self.assertEqual(self.shell.execute("  "), "")
        self.assertEqual(self.shell.execute("# ignored"), "")
        self.assertIn("DIFF", self.shell.execute("help"))
        self.assertEqual(self.shell.execute("quit"), "Bye.")
        self.assertFalse(self.shell.running)

    def test_unknown_branch_and_commit_messages(self):
        self.shell.execute("INIT A")
        self.assertEqual(self.shell.execute("SWITCH missing"), "Unknown branch: missing")
        self.assertEqual(self.shell.execute("ANCESTORS bad"), "Unknown commit: bad")

    def test_bad_file_and_invalid_utf8_do_not_crash(self):
        self.assertTrue(self.shell.execute("DIFF __missing__.txt __missing2__.txt").startswith("File error:"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.txt"
            path.write_bytes(b"\xff\xfe")
            command = "DIFF " + shlex_quote(str(path)) + " " + shlex_quote(str(path))
            self.assertTrue(self.shell.execute(command).startswith("File error:"))

    def test_benchmark_command_and_errors(self):
        self.assertIn("merge_sort", self.shell.execute("BENCHMARK 8 16"))
        for command in ("BENCHMARK 0", "BENCHMARK -2", "BENCHMARK abc"):
            self.assertEqual(self.shell.execute(command), "Invalid args")

    def test_batch_entrypoint_runs_all_bonus_commands(self):
        result = subprocess.run([sys.executable, "main.py", "--batch", "examples/demo.txt"],
                                cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("parents: 00000003, 00000002", result.stdout)
        self.assertIn("- 자료구조 시작", result.stdout)
        self.assertIn("+ Mini Git 구현", result.stdout)
        self.assertIn("insertion_sort", result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("Invalid args", result.stdout)
        self.assertTrue(result.stdout.rstrip().endswith("Bye."))

    def test_interactive_repl_prompt_and_eof(self):
        result = subprocess.run([sys.executable, "main.py"], cwd=ROOT, input="INIT A\nCOMMIT root\n",
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertIn("mini-git> ", result.stdout)
        self.assertIn("[main 00000001]", result.stdout)
        self.assertIn("Bye.", result.stdout)


def shlex_quote(value):
    import shlex
    return shlex.quote(value)


class BenchmarkTests(unittest.TestCase):
    def test_both_algorithms_and_each_size_are_measured(self):
        rows = run_benchmarks(sizes=(8, 16), repeat=2, seed=1)
        self.assertEqual([(row["size"], row["algorithm"]) for row in rows],
                         [(8, "merge_sort"), (8, "insertion_sort"),
                          (16, "merge_sort"), (16, "insertion_sort")])
        self.assertTrue(all(row["median_ms"] >= 0 for row in rows))
        self.assertIn("size,algorithm,repeat,median_ms,seed", render_csv(rows))

    def test_invalid_benchmark_parameters(self):
        for parameters in ({"sizes": ()}, {"sizes": (0,)}, {"repeat": 0}):
            with self.assertRaises(ValueError):
                run_benchmarks(**parameters)


if __name__ == "__main__":
    unittest.main()
