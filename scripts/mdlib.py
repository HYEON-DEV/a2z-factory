"""계약 검사 스크립트들이 같이 쓰는 마크다운 읽기 도구."""
import re


def table_rows(lines):
    """마크다운 표의 데이터 행을 칸 목록으로 돌려준다. 머리글과 구분선은 건너뛴다."""
    rows = []
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows[1:]  # 첫 행은 머리글


def section(lines, title, level):
    """제목(level 개의 #) 아래부터 같은 수준 이상의 다음 제목 전까지."""
    out, inside = [], False
    pat = re.compile(r"^(#{1,%d}) " % level)
    for line in lines:
        if inside and pat.match(line):
            break
        if inside:
            out.append(line)
        elif line.strip() == "#" * level + " " + title:
            inside = True
    return out if inside else None


def issue_number(text):
    """기능 스펙 머리의 '이슈: #<번호>' 줄에서 번호를 돌려준다. 없거나 로컬 요청이면 None."""
    for line in text.splitlines():
        if line.startswith("## "):
            break
        m = re.match(r"^이슈\s*:\s*#(\d+)\b", line.strip())
        if m:
            return int(m.group(1))
    return None
