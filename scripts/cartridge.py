#!/usr/bin/env python3
"""슬롯에 끼울 카트리지를 고른다.

우선순위
1. 호출 인자 --cartridge <이름> (이번 한 번만)
2. 서비스 저장소의 .a2z/cartridges.yml 의 "<슬롯>: <이름>" 줄
3. default

이름은 둘 중 하나여야 한다.
- 플러그인 안의 카트리지: cartridges/<슬롯>/<이름>/procedure.md
- 외부 스킬 어댑터: adapters/<이름>.md

출력: {"slot", "cartridge", "kind": "builtin" | "adapter", "path"} 한 줄 JSON
종료 코드: 0 성공, 2 오류 (모르는 슬롯·이름, 설정 형식 오류)

사용: python3 scripts/cartridge.py <슬롯> [--repo <서비스 저장소>] [--cartridge <이름>]
"""
import argparse
import json
import pathlib
import re
import sys

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
CONFIG = pathlib.Path(".a2z") / "cartridges.yml"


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


def resolve(slot, repo, plugin=PLUGIN, override=None):
    plugin = pathlib.Path(plugin)
    slot_dir = plugin / "cartridges" / slot
    if not slot_dir.is_dir():
        raise CartridgeError(f"모르는 슬롯: {slot}")
    name = override or read_config(repo).get(slot, "default")
    builtin = slot_dir / name / "procedure.md"
    adapter = plugin / "adapters" / f"{name}.md"
    if builtin.is_file():
        return {"slot": slot, "cartridge": name, "kind": "builtin", "path": str(builtin)}
    if adapter.is_file():
        return {"slot": slot, "cartridge": name, "kind": "adapter", "path": str(adapter)}
    have = sorted(p.name for p in slot_dir.iterdir() if (p / "procedure.md").is_file())
    have += sorted(p.stem for p in (plugin / "adapters").glob("*.md") if p.stem != "README")
    raise CartridgeError(f"'{slot}' 슬롯에 '{name}' 카트리지가 없음. 고를 수 있는 것: {', '.join(have)}")


def main(argv):
    ap = argparse.ArgumentParser(description="슬롯에 끼울 카트리지를 고른다")
    ap.add_argument("slot")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--cartridge")
    a = ap.parse_args(argv)
    try:
        print(json.dumps(resolve(a.slot, a.repo, PLUGIN, a.cartridge), ensure_ascii=False))
        return 0
    except CartridgeError as e:
        print(f"오류: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
