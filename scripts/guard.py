#!/usr/bin/env python3
"""가드레일 훅: 위험한 Bash 명령을 실행 전에 사람에게 확인받는다.

Claude Code PreToolUse 훅으로 불린다(hooks/hooks.json). stdin으로 받은 JSON의 tool_input.command 를 보고,
배포·삭제·DB 변경·강제 푸시·병합이면 permissionDecision "ask" 를 출력한다. 아니면 아무것도 출력하지 않는다.
사람이 없는 실행(claude -p)에서는 ask 가 거부로 처리된다.

명령을 셸 문법으로 나눠(;, &&, ||, |) 조각마다 첫 낱말과 인자를 본다. 따옴표 안의 글자와 주석은
명령으로 보지 않는다. 단, DB 클라이언트(psql 등)에 넘기는 SQL 문자열은 안을 본다.
"""
import json
import re
import shlex
import sys

SQL_CHANGE = re.compile(r"\b(drop|truncate|alter|delete\s+from|update\s+\w+\s+set)\b", re.I)
DB_CLIENTS = {"psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "mongosh"}
SEPARATORS = {";", "&&", "||", "|", "&", "\n"}


def segments(cmd):
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|")
    lex.whitespace_split = True
    lex.commenters = "#"
    seg = []
    for tok in lex:
        if tok in SEPARATORS or set(tok) <= set(";&|"):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def strip_prefix(tokens):
    i = 0
    while i < len(tokens) and (re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tokens[i]) or tokens[i] in ("sudo", "env", "time", "command")):
        i += 1
    return tokens[i:]


def has_flag(args, *flags):
    for a in args:
        if a in flags:
            return True
        if a.startswith("-") and not a.startswith("--") and any(len(f) == 2 and f[1] in a[1:] for f in flags):
            return True
    return False


def segment_reason(tokens):
    t = strip_prefix(tokens)
    if not t:
        return None
    prog = t[0].rsplit("/", 1)[-1]
    args = t[1:]
    first = next((a for a in args if not a.startswith("-")), "")
    words = [a for a in args if not a.startswith("-")]

    if prog == "kubectl":
        verbs = {"delete", "apply", "replace", "patch", "scale", "rollout", "drain", "cordon", "edit", "set", "create"}
        if any(w in verbs for w in words):
            return "kubectl 로 클러스터 자원을 바꾸는 명령"
    if prog == "helm" and first in {"install", "upgrade", "uninstall", "rollback", "delete"}:
        return "helm 배포 변경"
    if prog in {"terraform", "tofu"} and first in {"apply", "destroy", "import"}:
        return f"{prog} 인프라 변경"
    if prog == "git":
        if first == "push" and (has_flag(args, "--force", "-f", "--force-with-lease", "--delete", "-d")
                                or any(w.startswith(":") or "+" in w[:1] for w in words[1:])):
            return "git 강제 푸시 또는 원격 브랜치 삭제"
        if first == "reset" and "--hard" in args:
            return "git reset --hard (작업 내용 삭제)"
        if first == "clean" and has_flag(args, "-f"):
            return "git clean -f (추적 안 된 파일 삭제)"
    if prog == "gh":
        pair = " ".join(words[:2])
        if pair in {"pr merge", "repo delete", "release delete"} or (pair == "repo edit" and "--visibility" in " ".join(args)):
            return f"gh {pair} (병합·삭제·공개 범위 변경)"
    if prog == "rm" and has_flag(args, "-r", "-R", "--recursive"):
        return "rm -r (폴더 삭제)"
    if prog == "docker":
        if words[:1] == ["compose"] and "down" in words and has_flag(args, "-v", "--volumes"):
            return "docker compose down -v (볼륨 데이터 삭제)"
        if words[:2] == ["volume", "rm"] or words[:2] == ["system", "prune"] or words[:2] == ["volume", "prune"]:
            return "docker 데이터 삭제"
    if prog == "vercel" and ("--prod" in args or first == "deploy"):
        return "vercel 배포"
    if prog in {"fly", "flyctl"} and first == "deploy":
        return "fly 배포"
    if prog == "railway" and first == "up":
        return "railway 배포"
    if prog == "netlify" and first == "deploy" and "--prod" in args:
        return "netlify 운영 배포"
    if prog == "wrangler" and first in {"deploy", "publish"}:
        return "wrangler 배포"
    if prog == "firebase" and first == "deploy":
        return "firebase 배포"
    if prog == "gcloud" and "deploy" in words:
        return "gcloud 배포"
    if prog == "aws" and (("s3" in words and "rm" in words) or "deploy" in words or "delete-stack" in words):
        return "aws 배포·삭제"
    if prog in DB_CLIENTS and any(SQL_CHANGE.search(a) for a in args):
        return f"{prog} 로 DB 구조·데이터 변경"
    if prog in {"gradle", "gradlew", "./gradlew", "mvn", "./mvnw", "mvnw"} or prog.endswith("gradlew") or prog.endswith("mvnw"):
        if any(re.search(r"flyway(Migrate|Clean)|liquibase:?update|flyway:(migrate|clean)", a) for a in args):
            return "DB 마이그레이션 실행"
    if prog in {"flyway", "liquibase"} and first in {"migrate", "clean", "update"}:
        return "DB 마이그레이션 실행"
    if prog in {"npx", "pnpm", "yarn", "bunx"} and "prisma" in words:
        if ("migrate" in words and ("deploy" in words or "reset" in words)) or "--force-reset" in args:
            return "prisma DB 변경"
    return None


def reason(cmd):
    try:
        for seg in segments(cmd):
            r = segment_reason(seg)
            if r:
                return r
        return None
    except ValueError:
        low = cmd.lower()
        if re.search(r"\b(kubectl\s+delete|terraform\s+(apply|destroy)|rm\s+-r|push\s+(-f|--force)|drop\s+table)\b", low):
            return "명령을 해석하지 못했지만 위험한 낱말이 있음"
        return None


def main():
    try:
        data = json.load(sys.stdin)
        cmd = data.get("tool_input", {}).get("command", "")
    except (ValueError, AttributeError):
        return 0
    r = reason(cmd) if isinstance(cmd, str) else None
    if r:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"a2z-factory 가드레일: {r}. 실행해도 되는지 확인이 필요합니다.",
        }}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
