#!/usr/bin/env python3
"""운영 관측 수집 (AI 없음).

서비스 docs/runbook.md 의 "## 관측" 절에 적힌 "- <소스>: `<명령>`" 줄을 저장소 루트에서 차례로 실행하고
결과를 표로 낸다. 명령의 종료 코드가 0이면 정상이다.

operate 스킬이 매일 보고 전에 돌리고, 서비스 저장소의 GitHub Actions 예약 실행이 알림용으로 돌린다.
operate setup 이 이 파일을 서비스 저장소 .a2z/bin/ 에 복사하므로 표준 라이브러리만 쓰고 다른 파일에 기대지 않는다.

종료 코드: 0 모두 정상, 1 하나 이상 이상, 2 runbook 이나 관측 절이 없음

사용: python3 ops-collect.py [--repo <서비스 저장소>] [--json] [--timeout <초>]
"""
import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys

SOURCE = re.compile(r"^-\s*([^:`]+?)\s*:\s*`([^`]+)`")


def sources(runbook_text):
    out, inside = [], False
    for line in runbook_text.splitlines():
        if re.match(r"^#{1,2} ", line):
            inside = line.strip() == "## 관측"
            continue
        if inside:
            m = SOURCE.match(line.strip())
            if m:
                out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def collect(runbook_text, repo, timeout=60):
    results = []
    for name, cmd in sources(runbook_text):
        start = datetime.datetime.now()
        try:
            r = subprocess.run(cmd, shell=True, cwd=repo, capture_output=True, text=True, timeout=timeout)
            code, out = r.returncode, (r.stdout + r.stderr)
        except subprocess.TimeoutExpired:
            code, out = 124, f"{timeout}초 안에 끝나지 않음"
        tail = " / ".join(l.strip() for l in out.strip().splitlines()[-3:])[:300]
        results.append({"source": name, "command": cmd, "exit": code, "tail": tail,
                        "seconds": round((datetime.datetime.now() - start).total_seconds(), 1)})
    return results


def table(results):
    lines = ["| 소스 | 상태 | 종료 코드 | 출력 끝 |", "|---|---|---|---|"]
    for r in results:
        state = "정상" if r["exit"] == 0 else "이상"
        tail = r["tail"].replace("|", "\\|") or "-"
        lines.append(f"| {r['source']} | {state} | {r['exit']} | {tail} |")
    return "\n".join(lines)


def main(argv):
    ap = argparse.ArgumentParser(description="운영 관측 수집")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args(argv)
    rb = pathlib.Path(a.repo) / "docs" / "runbook.md"
    if not rb.is_file():
        print(f"runbook 이 없음: {rb}")
        return 2
    text = rb.read_text(encoding="utf-8")
    if not sources(text):
        print("runbook '## 관측' 절에 '- <소스>: `<명령>`' 줄이 없음")
        return 2
    results = collect(text, a.repo, a.timeout)
    if a.json:
        print(json.dumps(results, ensure_ascii=False))
    else:
        print(f"관측 수집 {datetime.datetime.now().astimezone().isoformat(timespec='minutes')}\n")
        print(table(results))
    return 0 if all(r["exit"] == 0 for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
