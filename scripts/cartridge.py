#!/usr/bin/env python3
"""슬롯에 끼울 카트리지를 고른다.

우선순위
1. 호출 인자 --cartridge <이름> (이번 한 번만)
2. 서비스 저장소의 .a2z/cartridges.yml 의 "<슬롯>: <이름>" 줄
3. default

이름은 셋 중 하나여야 한다.
- 플러그인 안의 카트리지: cartridges/<슬롯>/<이름>/procedure.md
- 비공개 카트리지: ~/.a2z/cartridges/<슬롯>/<이름>/procedure.md
  (공개 플러그인에 둘 수 없는 것: 회사·개인 환경에 묶인 배포 방법 등. A2Z_PRIVATE_CARTRIDGES 로 위치를 바꾼다)
- 외부 스킬 어댑터: adapters/<이름>.md (파일의 '- 슬롯:' 줄에 적힌 슬롯에만)

출력: {"slot", "cartridge", "kind": "builtin" | "private" | "adapter", "path", "configured"} 한 줄 JSON
  configured 는 설정 파일이나 인자로 정해졌는지다. false 면 default 를 고른 것이 아니라 아직 정하지 않은 것이다.
--choices: 그 슬롯에서 고를 수 있는 카트리지 목록을 JSON 배열로 출력한다.
종료 코드: 0 성공, 2 오류 (모르는 슬롯·이름, 설정 형식 오류)

사용: python3 scripts/cartridge.py <슬롯> [--repo <서비스 저장소>] [--cartridge <이름>] [--choices]
"""
import argparse
import json
import os
import pathlib
import re
import sys

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
CONFIG = pathlib.Path(".a2z") / "cartridges.yml"


def private_root():
    return pathlib.Path(os.environ.get("A2Z_PRIVATE_CARTRIDGES", pathlib.Path.home() / ".a2z" / "cartridges"))


class CartridgeError(Exception):
    pass


def read_config(repo):
    path = pathlib.Path(repo) / CONFIG
    if not path.is_file():
        return {}
    out = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"([a-z][a-z0-9-]*)\s*:\s*([A-Za-z0-9._-]+)", line)
        if not m:
            raise CartridgeError(f"{path}:{n} 형식은 '<슬롯>: <카트리지>' 한 쌍이어야 함: {raw!r}")
        out[m.group(1)] = m.group(2)
    return out


def adapter_slots(path):
    """어댑터 파일의 '- 슬롯: <슬롯>[, <슬롯>]' 줄에서 끼울 수 있는 슬롯을 읽는다."""
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s*슬롯:\s*(.+)$", line.strip())
        if m:
            return {x.strip() for x in re.split(r"[,\s]+", m.group(1)) if x.strip()}
    return set()


def choices(slot, plugin=PLUGIN, private=None):
    plugin = pathlib.Path(plugin)
    private = pathlib.Path(private) if private else private_root()
    out = []
    for kind, base in (("builtin", plugin / "cartridges" / slot), ("private", private / slot)):
        if base.is_dir():
            for d in sorted(base.iterdir()):
                if (d / "procedure.md").is_file():
                    out.append({"cartridge": d.name, "kind": kind, "path": str(d / "procedure.md")})
    for a in sorted((plugin / "adapters").glob("*.md")):
        if a.stem != "README" and slot in adapter_slots(a):
            out.append({"cartridge": a.stem, "kind": "adapter", "path": str(a)})
    return out


def resolve(slot, repo, plugin=PLUGIN, override=None, private=None):
    plugin = pathlib.Path(plugin)
    private = pathlib.Path(private) if private else private_root()
    if not (plugin / "cartridges" / slot).is_dir() and not (private / slot).is_dir():
        raise CartridgeError(f"모르는 슬롯: {slot}")
    config = read_config(repo)
    configured = bool(override) or slot in config
    name = override or config.get(slot, "default")
    for c in choices(slot, plugin, private):
        if c["cartridge"] == name:
            return {"slot": slot, **c, "configured": configured}
    have = ", ".join(c["cartridge"] for c in choices(slot, plugin, private))
    raise CartridgeError(f"'{slot}' 슬롯에 '{name}' 카트리지가 없음. 고를 수 있는 것: {have}")


def main(argv):
    ap = argparse.ArgumentParser(description="슬롯에 끼울 카트리지를 고른다")
    ap.add_argument("slot")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--cartridge")
    ap.add_argument("--choices", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.choices:
            print(json.dumps(choices(a.slot), ensure_ascii=False))
        else:
            print(json.dumps(resolve(a.slot, a.repo, PLUGIN, a.cartridge), ensure_ascii=False))
        return 0
    except CartridgeError as e:
        print(f"오류: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
