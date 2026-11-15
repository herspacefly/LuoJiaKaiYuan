"""Reproduce the historical queue-read race and check the repaired source.

Only trusted synthetic API data is used. The patch is applied inside a temporary
copy, never to infra/. These checks do not run Gitea, a Runner or any container.
"""
import ast
import copy
from pathlib import Path
import subprocess
from types import SimpleNamespace
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = ROOT / "infra/runner/actions_suite.py"
PATCH = HERE / "coordination.patch"
HEAD = "1" * 40


class Refused(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


class Fixture:
    def __init__(self, snapshots):
        self.snapshots = iter(snapshots)
        self.reads = 0
        self.base = "/repos/synthetic/reviewed"
        self.api = self

    def call(self, method, path):
        if method != "GET" or path != self.base + "/actions/runs":
            raise AssertionError("unexpected synthetic API call")
        self.reads += 1
        return {"workflow_runs": next(self.snapshots)}


def bounded_wait(callback, timeout=60):
    # No sleeps or network. Four attempts model the production bounded wait.
    if timeout != 60:
        raise AssertionError("unexpected queue wait budget")
    for _ in range(4):
        value = callback()
        if value:
            return value
    raise Refused("bounded wait expired")


def row(head=HEAD, event="pull_request", status="queued", conclusion=None):
    return {"id": 8, "head_sha": head, "event": event, "status": status, "conclusion": conclusion}


class QueueRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory()
        cls.root = Path(cls.workspace.name)
        source = cls.root / "infra/runner/actions_suite.py"
        source.parent.mkdir(parents=True)
        original = subprocess.check_output(['git', 'show', '58f40fa71228beaed116fff6d4c1cb6f79a1a832:infra/runner/actions_suite.py'], cwd=ROOT)
        source.write_bytes(original)
        cls.original_source = original.decode()
        # A temporary source copy is the only mutation performed by git apply.
        subprocess.run(["git", "apply", "--check", str(PATCH)], cwd=cls.root, check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["git", "apply", str(PATCH)], cwd=cls.root, check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        parsed = ast.parse(SOURCE.read_text())
        helpers = [node for node in parsed.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                   and node.name in {'wait_candidate_queued', 'QueueRefused'}]
        namespace = {"demo": SimpleNamespace(require=require, Refused=Refused), "wait_for": bounded_wait, 'copy': copy}
        exec(compile(ast.Module(body=helpers, type_ignores=[]), str(SOURCE), "exec"), namespace)
        cls.helper = staticmethod(namespace["wait_candidate_queued"])

    @classmethod
    def tearDownClass(cls):
        cls.workspace.cleanup()

    def test_original_single_read_refuses_delayed_exact_candidate(self):
        parsed = ast.parse(self.original_source)
        function = next(node for node in parsed.body if isinstance(node, ast.FunctionDef)
                        and node.name == "run_candidate")
        attempt = next(node for node in function.body if isinstance(node, ast.Try))
        start = next(i for i, node in enumerate(attempt.body) if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == "queued" for target in node.targets))
        original_check = attempt.body[start:start + 3]
        fixture = Fixture([[row(head="2" * 40)], [row()]])
        namespace = {"fixture": fixture, "candidate": {"head": HEAD}, "event": "pull_request",
                     "demo": SimpleNamespace(require=require)}
        with self.assertRaisesRegex(Refused, "not queued"):
            exec(compile(ast.Module(body=original_check, type_ignores=[]), "original-queue-check", "exec"), namespace)
        self.assertEqual(fixture.reads, 1)

    def test_patch_waits_for_exact_candidate_not_old_success(self):
        fixture = Fixture([[row(head="2" * 40, status="completed", conclusion="success")], [], [row()]])
        result = self.helper(fixture, {"head": HEAD}, "pull_request")
        self.assertEqual(result, [row()])
        self.assertEqual(fixture.reads, 3)

    def test_wrong_event_does_not_satisfy_wait(self):
        fixture = Fixture([[row(event="push")], [row()]])
        self.assertEqual(self.helper(fixture, {"head": HEAD}, "pull_request"), [row()])
        self.assertEqual(fixture.reads, 2)

    def test_timeout_is_bounded_and_refused(self):
        fixture = Fixture([[], [], [], []])
        with self.assertRaisesRegex(Refused, "wait expired"):
            self.helper(fixture, {"head": HEAD}, "pull_request")
        self.assertEqual(fixture.reads, 4)

    def test_duplicate_exact_candidates_refused(self):
        fixture = Fixture([[row(), {**row(), "id": 9}]])
        with self.assertRaisesRegex(Refused, "duplicate"):
            self.helper(fixture, {"head": HEAD}, "pull_request")

    def test_running_candidate_is_not_a_queue_success(self):
        fixture = Fixture([[row(status="in_progress")]])
        with self.assertRaisesRegex(Refused, "already started"):
            self.helper(fixture, {"head": HEAD}, "pull_request")

    def test_completed_candidate_is_not_replayed(self):
        fixture = Fixture([[row(status="completed", conclusion="success")]])
        with self.assertRaisesRegex(Refused, "already started"):
            self.helper(fixture, {"head": HEAD}, "pull_request")


if __name__ == "__main__":
    unittest.main()
