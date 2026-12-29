#!/usr/bin/env python3
"""열린 작업마다 다음 단계를 알려 준다 (AI 없음, 읽기만 한다).

저장소의 worktree 를 모두 보고, 기본 브랜치가 아닌 것마다 다음 단계 하나를 정한다.
1. PR 이 있으면 PR 상태로 정한다.
2. 없으면 기능 스펙 머리의 "단계:" 순서대로 계약 검사를 해서 처음으로 안 끝난 단계다.

테스트는 돌리지 않는다. 원격을 새로 받아 오지도 않는다(git fetch 는 부르는 쪽이 한다).

종료 코드: 0 성공, 2 git 저장소가 아님

사용: python3 scripts/next.py [--repo <서비스 저장소>] [--json] [--no-github]
"""
import argparse
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mdlib import issue_number, section  # noqa: E402

DONE, INCOMPLETE, INVALID = 0, 1, 2
STATE = {DONE: "완료", INCOMPLETE: "미완", INVALID: "형식 오류"}
CI_BAD = {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}
CI_WAIT = {"PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING", "REQUESTED"}


def load(name):
    spec = importlib.util.spec_from_file_location("a2z_" + name.replace("-", "_"), HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C = {n: load(f"check-{n}") for n in ("start", "intake", "spec", "design", "architect", "build", "verify", "ship", "deploy", "operate")}


def git(repo, *args):
    """성공하면 출력, 실패하면 None. -z 출력을 위해 앞뒤 줄바꿈만 뗀다."""
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip("\n") if r.returncode == 0 else None


def is_ancestor(repo, a, b):
    """a 가 b 에 들어 있으면 True, 아니면 False, 커밋을 모르면 None."""
    r = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", a, b], capture_output=True)
    return {0: True, 1: False}.get(r.returncode)


def worktrees(repo):
    out, cur = [], {}
    for item in (git(repo, "worktree", "list", "--porcelain", "-z") or "").split("\0"):
        if not item:
            if cur:
                out.append(cur)
            cur = {}
            continue
        key, _, val = item.partition(" ")
        cur[key] = val
    if cur:
        out.append(cur)
    for w in out:
        w["branch"] = w["branch"].removeprefix("refs/heads/") if "branch" in w else None
    return out


def default_branch(repo):
    found = C["intake"].default_branch(repo)
    if found:
        return found
    for name in ("main", "master"):
        if git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{name}"):
            return name
    return None


def base_ref(repo, default):
    remote = f"refs/remotes/origin/{default}"
    return remote if git(repo, "rev-parse", "--verify", "-q", remote) else default


def changed_files(wt, base):
    """기준 커밋 이후 바뀐 파일. 커밋한 것, 커밋하지 않은 것, 새 파일을 모두 넣는다."""
    names = set()
    for args in (("diff", "--name-only", "-z", base), ("ls-files", "-o", "--exclude-standard", "-z")):
        names |= {n for n in (git(wt, *args) or "").split("\0") if n}
    return sorted(names)


def is_code(name):
    return not (name.startswith(("docs/", ".a2z/")) or name.endswith(".md") or name == ".gitignore")


def find_spec(wt, files, branch):
    """이번 작업의 기능 스펙. (경로, 설명) 을 돌려주고, 하나로 정할 수 없으면 경로가 None 이다."""
    cand = []
    for n in files:
        if re.fullmatch(r"docs/spec/[^/]+\.md", n) and (wt / n).is_file():
            text = (wt / n).read_text(encoding="utf-8")
            if "단계" in C["intake"].header(text):
                cand.append((n, issue_number(text)))
    hit = [n for n, num in cand if num is not None and re.search(rf"(?<!\d){num}(?!\d)", branch)]
    if len(hit) == 1:
        return hit[0], None
    if len(cand) == 1:
        return cand[0][0], None
    if not cand:
        return None, "이 브랜치에서 바뀐 기능 스펙에 intake 머리 줄이 없음"
    return None, "이번 작업의 기능 스펙을 하나로 정할 수 없음: " + ", ".join(n for n, _ in cand)


def screen_text(text):
    return "\n".join(section(text.splitlines(), "화면", 2) or []).strip()


def decision_text(text):
    out, inside = [], False
    for line in text.splitlines():
        if re.match(r"^#{1,2} ", line):
            inside = line.startswith("## 기술 결정")
        if inside:
            out.append(line)
    return "\n".join(out).strip()


def newest(wt, files):
    return max(((wt / f).stat().st_mtime for f in files if (wt / f).is_file()), default=0)


def check_stage(name, wt, spec, text, base_text, base, code_files):
    """(판정, 메시지). 이번 작업에서 한 것인지까지 본다."""
    path = wt / spec
    if name == "spec":
        return C["spec"].check(text)
    if name == "design":
        dm = wt / "DESIGN.md"
        code, msgs = C["design"].check(text, dm.read_text(encoding="utf-8") if dm.is_file() else None)
        if code == DONE and not code_files and base_text and screen_text(text) == screen_text(base_text):
            return INCOMPLETE, ["예전 작업의 화면 절만 있음: 이번 요구에 맞는지 아직 보지 않음"]
        return code, msgs
    if name == "architect":
        code, msgs = C["architect"].check(text, C["architect"].load_perspectives())
        if code == DONE and not code_files and base_text and decision_text(text) == decision_text(base_text):
            return INCOMPLETE, ["예전 작업의 기술 결정만 있음: 이번 요구에 맞는지 아직 보지 않음"]
        return code, msgs
    if name == "build":
        if not code_files:
            return INCOMPLETE, ["코드 변경이 아직 없음"]
        return C["build"].check(path, wt, base, run=False)
    ev = wt / ".a2z" / "tmp" / "evidence" / path.stem
    body = ev / "pr-body.md"
    if not body.is_file():
        return INCOMPLETE, ["증거와 PR 본문 초안이 아직 없음"]
    body_text = body.read_text(encoding="utf-8")
    if name == "verify":
        code, msgs = C["verify"].check(text, body_text, ev)
        if code == DONE and newest(wt, code_files) > body.stat().st_mtime:
            return INCOMPLETE, ["증거를 모은 뒤 코드가 바뀜"]
        return code, msgs
    return C["ship"].check_pr(body_text, issue_number(text))


def unknown_items(text):
    lines = section(text.splitlines(), "미확인", 2) or []
    items = [l.strip()[1:].strip() for l in lines if l.strip().startswith("-")]
    return [i for i in items if i and i != "없음"]


def step(stage, who, action, reasons=(), command=None):
    return {"stage": stage, "who": who, "action": action, "reasons": list(reasons), "command": command}


def next_from_stages(wt, spec, text, base_text, base, code_files):
    code, msgs = C["intake"].check_spec(text)
    if code != DONE:
        return [], step("intake", "에이전트", "기능 스펙 머리 줄 고치기", msgs)
    order, _ = C["intake"].parse_stages(C["intake"].header(text)["단계"])
    results = []
    for name in order:
        code, msgs = check_stage(name, wt, spec, text, base_text, base, code_files)
        results.append({"stage": name, "state": STATE[code], "messages": msgs})
        if code == DONE:
            continue
        cmd = f"/a2z-flow:{name} {spec}" + (f" --base {base}" if name == "verify" else "")
        if name == "spec" and code == INCOMPLETE:
            items = unknown_items(text)
            if items:
                return results, step(name, "사람", "미확인 정하기", items, cmd)
            return results, step(name, "사람", "스펙 승인", msgs, cmd)
        if name == "ship" and code == INCOMPLETE:
            return results, step("build", "에이전트", "출시 중단 항목 고치기", msgs, f"/a2z-flow:build {spec}")
        if name == "verify" and code == INCOMPLETE and any("실패" in m for m in msgs):
            return results, step("build", "에이전트", "실패한 기대값 고치기", msgs, f"/a2z-flow:build {spec}")
        if name == "build" and not code_files and "architect" in order:
            msgs = msgs + ["기술 결정을 사람이 승인했는지는 파일에 남지 않음: 시작 전에 확인"]
        return results, step(name, "에이전트", f"{name} 하기", msgs, cmd)
    return results, step("ship", "사람", "PR 만들기 승인", ["출시 판단까지 끝났고 PR 이 없음"], f"/a2z-flow:ship {spec}")


def ci_state(pr):
    vals = {(c.get("conclusion") or c.get("state") or c.get("status") or "").upper()
            for c in pr.get("statusCheckRollup") or []}
    if vals & CI_BAD:
        return "실패"
    if vals & CI_WAIT:
        return "진행 중"
    return "통과" if vals else "없음"


def next_from_pr(pr, head, dirty, deploy):
    n = pr["number"]
    if pr["state"] == "MERGED":
        left = []
        if dirty:
            left.append("커밋하지 않은 변경이 있음")
        if head != pr.get("headRefOid"):
            left.append("PR 에 들어간 커밋과 worktree 의 커밋이 다름")
        if left:
            return step("정리", "사람", f"PR #{n} 병합 뒤 남은 변경을 어떻게 할지 정하기", left)
        if deploy["pending"](pr):
            return step("deploy", "사람", f"PR #{n} 배포", [deploy["reason"]], f"/a2z-flow:deploy {n}")
        return step("정리", "사람", "worktree 와 브랜치 정리", [f"PR #{n} 이 병합됐고 남은 변경이 없음"])
    if pr["state"] == "CLOSED":
        return step("정리", "사람", f"PR #{n} 이 병합 없이 닫힘: 다시 열지 버릴지 정하기")
    if pr.get("mergeable") == "CONFLICTING":
        return step("ship", "에이전트", f"PR #{n} 충돌 풀기", ["고친 뒤 verify 를 다시 해야 증거가 맞음"])
    ci = ci_state(pr)
    if ci == "실패":
        return step("build", "에이전트", f"PR #{n} CI 실패 고치기")
    if pr.get("reviewDecision") == "CHANGES_REQUESTED":
        return step("build", "에이전트", f"PR #{n} 수정 요청 반영")
    if dirty or head != pr.get("headRefOid"):
        return step("ship", "사람", f"PR #{n} 에 올리지 않은 변경 확인", ["worktree 가 PR 과 다름"])
    if ci == "진행 중":
        return step("ship", "대기", f"PR #{n} CI 기다리기")
    if pr.get("isDraft"):
        return step("ship", "사람", f"PR #{n} 초안을 리뷰 가능으로 바꿀지 정하기")
    return step("ship", "사람", f"PR #{n} 병합할지 판단", [f"CI: {ci}"])


def gh_json(repo, *args):
    """(값, 오류). gh 가 실패하면 값은 None 이다."""
    try:
        r = subprocess.run(["gh", *args], cwd=repo, capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return None, f"gh 실행 실패: {type(e).__name__}"
    if r.returncode != 0:
        return None, (r.stderr.strip().splitlines() or ["알 수 없는 오류"])[0]
    return json.loads(r.stdout), None


PR_FIELDS = "number,state,url,title,headRefName,headRefOid,isDraft,mergeable,reviewDecision,statusCheckRollup,mergeCommit,isCrossRepository"


def deploy_info(repo, base):
    """배포 상태. deploy-* 태그가 있을 때만 배포됐는지 안다."""
    choice = C["deploy"].deploy_choice(repo)
    tag = (git(repo, "tag", "--list", "deploy-*", "--sort=-creatordate") or "").split("\n")[0]
    info = {"choice": choice, "last_tag": tag or None, "undeployed": None}
    if tag:
        n = git(repo, "rev-list", "--count", "--first-parent", f"{tag}..{base}")
        info["undeployed"] = int(n) if n else None

    def pending(pr):
        if choice == "none":
            return False
        oid = (pr.get("mergeCommit") or {}).get("oid")
        return not (tag and oid and is_ancestor(repo, oid, tag))

    if choice is None:
        reason = "배포 방법이 아직 정해지지 않음"
    elif tag:
        reason = f"마지막 배포 {tag} 에 이 PR 이 들어 있지 않거나 확인할 수 없음"
    else:
        reason = "deploy-* 태그가 없어 배포했는지 알 수 없음"
    return info, {"pending": pending, "reason": reason}


def operate_info(repo, choice):
    if choice in (None, "none"):
        return None
    r = subprocess.run([sys.executable, str(HERE / "check-operate.py"), "--repo", str(repo)], capture_output=True, text=True)
    lines = r.stdout.splitlines()
    return {"state": lines[0] if lines else "모름", "messages": [l.lstrip("- ") for l in lines[1:]]}


def inspect(wt_info, main_repo, base, prs, deploy):
    wt = pathlib.Path(wt_info["worktree"])
    branch = wt_info["branch"]
    work = {"worktree": str(wt), "branch": branch, "title": None, "dirty": None, "issue": None, "kind": None, "risk": None, "spec": None,
            "stages": [], "pr": None, "files": [], "notes": []}
    if "prunable" in wt_info or not wt.is_dir():
        work["next"] = step("정리", "사람", "폴더가 없는 worktree 기록 정리", [wt_info.get("prunable") or "폴더 없음"])
        return work
    if branch is None:
        work["next"] = step("확인", "사람", "브랜치 없이 열린 worktree 확인", ["detached HEAD"])
        return work
    mb = git(wt, "merge-base", base, "HEAD")
    if mb is None:
        work["next"] = step("확인", "사람", "기준 브랜치와 공통 커밋이 없음")
        return work
    files = changed_files(wt, mb)
    work["files"] = files
    dirty = bool(git(wt, "status", "--porcelain"))
    work["dirty"] = dirty
    head = git(wt, "rev-parse", "HEAD")
    behind = git(wt, "rev-list", "--count", f"HEAD..{base}")
    if behind and int(behind):
        work["notes"].append(f"기본 브랜치보다 커밋 {behind}개 뒤처짐")
    spec, why = find_spec(wt, files, branch)
    if spec:
        text = (wt / spec).read_text(encoding="utf-8")
        h = C["intake"].header(text)
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), None)
        work.update(title=title, spec=spec, issue=issue_number(text), kind=h.get("종류"), risk=h.get("위험"))
    pr = prs.get(branch)
    if pr:
        work["pr"] = {k: pr.get(k) for k in ("number", "state", "url", "title")}
        work["next"] = next_from_pr(pr, head, dirty, deploy)
        return work
    if not files:
        work["next"] = step("확인", "사람", "시작 전이거나 이미 병합된 작업인지 확인", ["기본 브랜치와 다른 점이 없음"])
        return work
    if not spec:
        work["next"] = step("intake", "사람", "이 브랜치를 작업으로 이을지 정하기", [why])
        return work
    base_text = git(wt, "show", f"{mb}:{spec}")
    code_files = [f for f in files if is_code(f)]
    work["stages"], work["next"] = next_from_stages(wt, spec, text, base_text, mb, code_files)
    if dirty and work["next"]["stage"] == "ship":
        work["next"]["reasons"].append("커밋하지 않은 변경이 있음: PR 전에 커밋해야 함")
    return work


def start_info(repo):
    """start 가 쓴 목차의 상태와 아직 열지 않은 기능. 목차가 없거나 예전 형식이면 None."""
    toc = repo / "docs" / "spec.md"
    if not toc.is_file():
        return None
    text = toc.read_text(encoding="utf-8")
    if section(text.splitlines(), "방식", 2) is None:
        return None
    code, msgs = C["start"].check(text)
    return {"state": STATE[code], "messages": msgs, "planned": C["start"].planned(text)}


def overlaps(works):
    """열린 작업 둘 이상이 같이 고치는 파일. 목차 docs/spec.md 는 모두 고치므로 뺀다."""
    by = {}
    for w in works:
        if w["pr"] and w["pr"]["state"] != "OPEN":
            continue
        for f in w["files"]:
            if f != "docs/spec.md":
                by.setdefault(f, []).append(w["branch"])
    return {f: b for f, b in sorted(by.items()) if len(b) > 1}


def collect(repo, github=True):
    trees = [w for w in worktrees(repo) if "bare" not in w]
    main_repo = pathlib.Path(trees[0]["worktree"])
    unknown, prs, open_prs, issues = [], {}, [], []
    default = default_branch(main_repo)
    if default is None:
        return {"works": [], "service": None, "issues": [], "open_prs": [], "overlaps": {},
                "unknown": ["기본 브랜치를 찾을 수 없음 (커밋이 없거나 main/master 가 아님)"]}
    base = base_ref(main_repo, default)
    if github and git(main_repo, "remote"):
        got, err = gh_json(main_repo, "pr", "list", "--state", "all", "--limit", "200", "--json", PR_FIELDS)
        if err:
            unknown.append(f"PR 상태를 모름: {err}")
        for pr in got or []:                      # 최신순이라 같은 브랜치는 처음 것이 최신
            if not pr.get("isCrossRepository"):
                prs.setdefault(pr["headRefName"], pr)
        got, err = gh_json(main_repo, "issue", "list", "--state", "open", "--limit", "100", "--json", "number,title,labels,createdAt,url")
        if err:
            unknown.append(f"이슈 목록을 모름: {err}")
        issues = got or []
    elif github:
        unknown.append("원격이 없어 PR 과 이슈를 보지 않음")
    info, deploy = deploy_info(main_repo, base)
    works = [inspect(w, main_repo, base, prs, deploy) for w in trees if w["branch"] != default]
    taken = {w["issue"] for w in works}
    branches = {w["branch"] for w in works}
    open_prs = [{k: p[k] for k in ("number", "title", "url", "headRefName")} for b, p in prs.items()
                if p["state"] == "OPEN" and b not in branches]
    names = [w["branch"] or "" for w in works] + [p["headRefName"] for p in open_prs]
    free = [{**{k: i[k] for k in ("number", "title", "url", "createdAt")}, "labels": [l["name"] for l in i.get("labels") or []]}
            for i in issues if i["number"] not in taken
            and not any(re.search(rf"(?<!\d){i['number']}(?!\d)", n) for n in names)]
    return {"works": works, "service": {"default_branch": default, "start": start_info(main_repo), "deploy": info, "operate": operate_info(main_repo, info["choice"])},
            "issues": free, "open_prs": open_prs, "overlaps": overlaps(works), "unknown": unknown}


def render(d):
    out = ["# 열린 작업", ""]
    if d["works"]:
        out += ["| 브랜치 | 다음 | 누가 | 할 일 | 이유 |", "|---|---|---|---|---|"]
        for w in d["works"]:
            n = w["next"]
            why = " / ".join(n["reasons"] + w["notes"]).replace("|", "\\|") or "-"
            out.append(f"| {w['branch'] or w['worktree']} | {n['stage']} | {n['who']} | {n['action']} | {why} |")
    else:
        out.append("- 없음")
    s = d["service"]
    if s:
        dep = s["deploy"]
        left = "모름" if dep["undeployed"] is None else f"{dep['undeployed']}개"
        out += ["", "# 서비스", "", f"- 배포 방법: {dep['choice'] or '미정'}, 마지막 배포: {dep['last_tag'] or '기록 없음'}, 배포 안 된 커밋: {left}"]
        if s["start"] and s["start"]["state"] != "완료":
            out.append(f"- 서비스 목차(start): {s['start']['state']}" + "".join(f" / {m}" for m in s["start"]["messages"]))
        if s["operate"]:
            out.append(f"- 운영 준비: {s['operate']['state']}" + "".join(f" / {m}" for m in s["operate"]["messages"]))
    planned = (s or {}).get("start") or {"planned": []}
    for title, rows in (("같이 고치는 파일", [f"{f}: {', '.join(b)}" for f, b in d["overlaps"].items()]),
                        ("worktree 없는 열린 PR", [f"#{p['number']} {p['title']}" for p in d["open_prs"]]),
                        ("시작하지 않은 이슈", [f"#{i['number']} {i['title']}" for i in d["issues"]]),
                        ("만들 기능 (목차 순서)", planned["planned"]),
                        ("확인하지 못한 것", d["unknown"])):
        if rows:
            out += ["", f"# {title}", ""] + [f"- {r}" for r in rows]
    return "\n".join(out)


def main(argv):
    ap = argparse.ArgumentParser(description="열린 작업의 다음 단계")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-github", action="store_true")
    a = ap.parse_args(argv)
    if git(a.repo, "rev-parse", "--git-dir") is None:
        print(f"오류: git 저장소가 아님: {a.repo}")
        return 2
    d = collect(a.repo, github=not a.no_github)
    print(json.dumps(d, ensure_ascii=False, indent=2) if a.json else render(d))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
