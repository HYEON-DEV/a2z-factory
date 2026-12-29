"""scripts/next.py 테스트. 실행: python3 -m unittest discover -s tests"""
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "next.py"


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


nx = load("a2z_next", SCRIPT)
arch = load("fixture_architect", ROOT / "tests" / "test_check_architect.py")

STAGES = "spec, architect, build, verify, ship (design 건너뜀: 화면 변경 없음)"


def spec_text(issue="#12 (u)", stages=STAGES, state="승인 (2026-12-14)", unknown="없음", decision=None, eids=("E1",)):
    rows = "\n".join(f"| {e} | R1 | 입력 | 결과 |" for e in eids)
    return f"""# 할 일

이슈: {issue}
종류: 결함
단계: {stages}
위험: 없음
상태: {state}

## 요구

| 번호 | 요구 | 결정 | 이유 |
|---|---|---|---|
| R1 | 지운다 | 바로 | 간단함 |

## 기대값

| 번호 | 요구 | 입력·상황 | 기대 |
|---|---|---|---|
{rows}

## 전제

| 전제 | 상태 | 근거 |
|---|---|---|
| 로컬 | 확인됨 | 답변 |

{decision or "## 기술 결정" + chr(10)}
## 미확인

- {unknown}
"""


EVIDENCE = """# 할 일: 삭제

Closes #12

## 무엇이 바뀌었나
- 삭제

## 사람이 볼 것
- 없음

## 증거

| 기대값 | 종류 | 증거 | 결과 |
|---|---|---|---|
| E1 | 계산 | test_E1_delete | 통과 |

## 적대적 리뷰
- 모델: fable
- 동시 삭제 → 기각: 한 명만 씀

## 미실행
- 없음
"""

JUDGE = """
## 출시 판단

- 보안 점검(fable): 바로 고칠 것 0

### 출시 중단
- 없음

### 조건부 출시
- 없음

### 출시 후 개선
- 없음
"""


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name).resolve()
        self.repo, self.wt = root / "app", root / "app-wt" / "12-delete"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        self.write(self.repo, "docs/spec.md", "- [할 일](spec/todo.md)\n")
        self.write(self.repo, "CLAUDE.md", "- 테스트: `exit 9`\n")
        self.write(self.repo, ".gitignore", ".a2z/tmp/\n")
        self.commit(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, base, name, text):
        p = base / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def commit(self, repo):
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "c")

    def open(self, branch="fix/12-delete"):
        git(self.repo, "worktree", "add", "-q", "-b", branch, str(self.wt))

    def work(self):
        return nx.collect(self.repo, github=False)["works"][0]

    def stage(self):
        n = self.work()["next"]
        return n["stage"], n["who"]

    def upto_build(self):
        self.write(self.wt, "docs/spec/todo.md", spec_text(decision=arch.build()))
        self.write(self.wt, "src/app.py", "x = 1\n")
        self.write(self.wt, "tests/test_app.py", "def test_E1_delete(): pass\n")

    def evidence(self, text):
        return self.write(self.wt, ".a2z/tmp/evidence/todo/pr-body.md", text)


class StageTest(RepoCase):
    def test_no_work(self):
        d = nx.collect(self.repo, github=False)
        self.assertEqual(d["works"], [])
        self.assertIn("- 없음", nx.render(d))

    def test_untouched_branch(self):
        self.open()
        self.assertEqual(self.stage(), ("확인", "사람"))

    def test_branch_without_intake(self):
        self.open()
        self.write(self.wt, "src/app.py", "x = 1\n")
        self.assertEqual(self.stage(), ("intake", "사람"))

    def test_spec_unknown_then_approval(self):
        self.open()
        self.write(self.wt, "docs/spec/todo.md", spec_text(state="초안", unknown="(intake) 재현 정보"))
        w = self.work()
        self.assertEqual((w["issue"], w["next"]["action"]), (12, "미확인 정하기"))
        self.assertEqual(w["next"]["reasons"], ["(intake) 재현 정보"])
        self.write(self.wt, "docs/spec/todo.md", spec_text(state="초안"))
        self.assertEqual(self.work()["next"]["action"], "스펙 승인")

    def test_new_feature_goes_to_architect_then_build(self):
        self.open()
        self.write(self.wt, "docs/spec/todo.md", spec_text())
        self.assertEqual(self.stage()[0], "architect")
        self.write(self.wt, "docs/spec/todo.md", spec_text(decision=arch.build()))
        w = self.work()
        self.assertEqual(w["next"]["stage"], "build")
        self.assertTrue(any("승인" in r for r in w["next"]["reasons"]))

    def test_old_decision_and_tests_do_not_count(self):
        """예전 작업의 기술 결정과 테스트가 main 에 있어도 이번 작업의 architect 는 아직이다."""
        self.write(self.repo, "docs/spec/todo.md", spec_text(issue="#3 (u)", decision=arch.build()))
        self.write(self.repo, "tests/test_app.py", "def test_E1_delete(): pass\n")
        self.commit(self.repo)
        self.open()
        self.write(self.wt, "docs/spec/todo.md", spec_text(decision=arch.build()))
        self.assertEqual(self.stage()[0], "architect")
        self.write(self.wt, "src/app.py", "x = 2\n")
        self.assertEqual(self.stage()[0], "verify")

    def test_build_missing_marker_and_never_runs_tests(self):
        self.open()
        self.upto_build()
        self.write(self.wt, "docs/spec/todo.md", spec_text(decision=arch.build(), eids=("E1", "E2")))
        w = self.work()
        self.assertEqual(w["next"]["stage"], "build")
        self.assertTrue(any("E2" in r for r in w["next"]["reasons"]))
        self.write(self.wt, "docs/spec/todo.md", spec_text(decision=arch.build()))
        self.assertEqual(self.stage()[0], "verify")   # 테스트 명령은 exit 9 라 돌렸다면 build 에 머문다

    def test_verify_ship_and_pr(self):
        self.open()
        self.upto_build()
        w = self.work()
        self.assertIn("--base " + git(self.repo, "rev-parse", "main"), w["next"]["command"])
        self.assertEqual((w["title"], w["dirty"]), ("할 일", True))
        self.evidence(EVIDENCE)
        self.assertTrue(any("커밋하지 않은" in r for r in self.work()["next"]["reasons"]))
        self.assertEqual(self.stage(), ("ship", "에이전트"))
        self.evidence(EVIDENCE + JUDGE)
        self.assertEqual(self.stage(), ("ship", "사람"))
        self.commit(self.wt)
        w = self.work()
        self.assertEqual((w["dirty"], len(w["next"]["reasons"])), (False, 1))
        self.evidence(EVIDENCE + JUDGE.replace("### 출시 중단\n- 없음", "### 출시 중단\n- 남의 것이 지워짐"))
        self.assertEqual(self.stage()[0], "build")

    def test_failed_evidence_goes_back_to_build(self):
        self.open()
        self.upto_build()
        self.evidence(EVIDENCE.replace("| 통과 |", "| 실패 |"))
        self.assertEqual(self.stage()[0], "build")

    def test_stale_evidence(self):
        self.open()
        self.upto_build()
        p = self.evidence(EVIDENCE + JUDGE)
        os.utime(p, (1, 1))
        w = self.work()
        self.assertEqual(w["next"]["stage"], "verify")
        self.assertIn("코드가 바뀜", w["next"]["reasons"][0])

    def test_bad_header(self):
        self.open()
        self.write(self.wt, "docs/spec/todo.md", spec_text(stages="spec, build"))
        self.assertEqual(self.stage()[0], "intake")

    def test_two_specs_picks_issue_in_branch(self):
        self.open()
        self.write(self.wt, "docs/spec/todo.md", spec_text())
        self.write(self.wt, "docs/spec/other.md", spec_text(issue="#5 (u)"))
        self.assertEqual(self.work()["spec"], "docs/spec/todo.md")
        self.write(self.wt, "docs/spec/todo.md", spec_text(issue="#6 (u)"))
        w = self.work()
        self.assertIsNone(w["spec"])
        self.assertIn("하나로 정할 수 없음", w["next"]["reasons"][0])

    def test_missing_folder_and_detached(self):
        self.open()
        os.rename(self.wt, str(self.wt) + "-moved")
        self.assertIn("폴더가 없는", self.work()["next"]["action"])
        os.rename(str(self.wt) + "-moved", self.wt)
        git(self.wt, "checkout", "-q", "--detach")
        self.assertIn("브랜치 없이", self.work()["next"]["action"])

    def test_behind_and_overlap(self):
        self.open()
        self.upto_build()
        second = self.wt.parent / "13-x"
        git(self.repo, "worktree", "add", "-q", "-b", "feat/13-x", str(second))
        self.write(second, "src/app.py", "y = 1\n")
        self.write(self.repo, "a.txt", "a")
        self.commit(self.repo)
        d = nx.collect(self.repo, github=False)
        self.assertEqual(d["overlaps"], {"src/app.py": ["fix/12-delete", "feat/13-x"]})
        self.assertIn("1개 뒤처짐", d["works"][0]["notes"][0])

    def test_planned_features_from_toc(self):
        self.assertIsNone(nx.collect(self.repo, github=False)["service"]["start"])   # 예전 형식 목차
        toc = load("fixture_start", ROOT / "tests" / "test_check_start.py").TOC
        self.write(self.repo, "docs/spec.md", toc)
        d = nx.collect(self.repo, github=False)
        self.assertEqual(len(d["service"]["start"]["planned"]), 2)
        self.assertIn("- 메모 자동 넣기", nx.render(d))
        self.write(self.repo, "docs/spec.md", toc.replace("승인 (2026-12-29)", "초안"))
        self.assertIn("서비스 목차(start): 미완", nx.render(nx.collect(self.repo, github=False)))

    def test_same_result_from_worktree(self):
        self.open()
        self.assertEqual(nx.collect(self.wt, github=False)["works"], nx.collect(self.repo, github=False)["works"])


def pr(**kw):
    return {"number": 7, "state": "OPEN", "headRefOid": "h", "mergeable": "MERGEABLE", "statusCheckRollup": [], **kw}


class PrTest(unittest.TestCase):
    def go(self, p, head="h", dirty=False, pending=True):
        n = nx.next_from_pr(p, head, dirty, {"pending": lambda _: pending, "reason": "r"})
        return n["stage"], n["who"]

    def test_open(self):
        self.assertEqual(self.go(pr()), ("ship", "사람"))
        self.assertEqual(self.go(pr(mergeable="CONFLICTING")), ("ship", "에이전트"))
        self.assertEqual(self.go(pr(reviewDecision="CHANGES_REQUESTED")), ("build", "에이전트"))
        self.assertEqual(self.go(pr(statusCheckRollup=[{"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}])), ("build", "에이전트"))
        self.assertEqual(self.go(pr(statusCheckRollup=[{"conclusion": "", "status": "IN_PROGRESS"}])), ("ship", "대기"))
        self.assertEqual(self.go(pr(statusCheckRollup=[{"state": "ERROR"}])), ("build", "에이전트"))

    def test_local_change_not_in_pr(self):
        self.assertIn("올리지 않은", nx.next_from_pr(pr(), "other", False, {})["action"])
        self.assertIn("올리지 않은", nx.next_from_pr(pr(), "h", True, {})["action"])

    def test_merged(self):
        self.assertEqual(self.go(pr(state="MERGED")), ("deploy", "사람"))
        self.assertEqual(self.go(pr(state="MERGED"), pending=False), ("정리", "사람"))
        for kw in ({"dirty": True}, {"head": "later"}):
            n = nx.next_from_pr(pr(state="MERGED"), kw.get("head", "h"), kw.get("dirty", False),
                                {"pending": lambda _: False, "reason": ""})
            self.assertIn("남은 변경", n["action"])

    def test_closed(self):
        self.assertIn("병합 없이", nx.next_from_pr(pr(state="CLOSED"), "h", False, {})["action"])


class GithubTest(RepoCase):
    def collect(self, prs, issues):
        git(self.repo, "remote", "add", "origin", "x") if not git(self.repo, "remote") else None
        with mock.patch.object(nx, "gh_json", side_effect=[prs, issues]):
            return nx.collect(self.repo)

    def test_failure_is_unknown_not_empty(self):
        self.open()
        self.upto_build()
        d = self.collect((None, "HTTP 401"), (None, "HTTP 401"))
        self.assertEqual(len(d["unknown"]), 2)
        self.assertIn("PR 상태를 모름: HTTP 401", nx.render(d))

    def test_free_issues_and_loose_pr(self):
        self.open()
        self.write(self.wt, "docs/spec/todo.md", spec_text())
        issues = [{"number": n, "title": f"i{n}", "url": "u", "createdAt": "t", "labels": []} for n in (1, 12, 20)]
        prs = [pr(headRefName="feat/20-x", title="t", url="u"),
               pr(headRefName="fix/12-delete", title="남의 포크", url="u", isCrossRepository=True)]
        d = self.collect((prs, None), (issues, None))
        self.assertEqual([i["number"] for i in d["issues"]], [1])
        self.assertEqual([p["headRefName"] for p in d["open_prs"]], ["feat/20-x"])
        self.assertIsNone(d["works"][0]["pr"])

    def test_deploy_pending_by_tag(self):
        self.write(self.repo, ".a2z/cartridges.yml", "deploy: local-compose\n")
        self.commit(self.repo)
        oid = git(self.repo, "rev-parse", "HEAD")
        info, dep = nx.deploy_info(self.repo, "main")
        self.assertTrue(dep["pending"]({"mergeCommit": {"oid": oid}}))
        self.assertIsNone(info["undeployed"])
        git(self.repo, "tag", "deploy-1")
        info, dep = nx.deploy_info(self.repo, "main")
        self.assertFalse(dep["pending"]({"mergeCommit": {"oid": oid}}))
        self.assertEqual(info["undeployed"], 0)
        self.assertTrue(dep["pending"]({"mergeCommit": {"oid": "0" * 40}}))
        self.write(self.repo, ".a2z/cartridges.yml", "deploy: none\n")
        self.assertFalse(nx.deploy_info(self.repo, "main")[1]["pending"]({"mergeCommit": {"oid": "0" * 40}}))


class CliTest(RepoCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_json_and_read_only(self):
        self.open()
        self.upto_build()
        before = git(self.wt, "status", "--porcelain")
        r = self.run_cli("--repo", str(self.repo), "--json", "--no-github")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["works"][0]["next"]["stage"], "verify")
        self.assertEqual(git(self.wt, "status", "--porcelain"), before)

    def test_not_a_repo_and_empty_repo(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_cli("--repo", d).returncode, 2)
            git(d, "init", "-q")
            r = self.run_cli("--repo", d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("기본 브랜치를 찾을 수 없음", r.stdout)


if __name__ == "__main__":
    unittest.main()
