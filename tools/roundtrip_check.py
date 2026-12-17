#!/usr/bin/env python3
"""파일을 읽어서 고치지 않고 다시 썼을 때 원본과 바이트 단위로 같은지 확인한다.

같다면 이 도구의 쓰기 규칙이 StarUML 이 실제로 쓰는 방식과 일치한다는 뜻이다.

사용법:
    python roundtrip_check.py 파일1.uml [파일2.unt ...]
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "skills" / "staruml5" / "scripts"      # 도구가 있는 곳
_spec = importlib.util.spec_from_file_location("staruml5_doc", HERE / "staruml5_doc.py")
doc_mod = importlib.util.module_from_spec(_spec)
sys.modules["staruml5_doc"] = doc_mod
_spec.loader.exec_module(doc_mod)


def check(path: Path, meta) -> str | None:
    original = path.read_bytes()
    document = doc_mod.Document.load(path, meta)
    produced = document.bom + document.to_text().encode("utf-8")
    if produced == original:
        return None
    a, b = original.decode("utf-8", "replace").splitlines(), produced.decode("utf-8", "replace").splitlines()
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return f"{i}번째 줄부터 다름\n      원본: {x[:150]}\n      결과: {y[:150]}"
    return f"줄 수가 다름 (원본 {len(a)}, 결과 {len(b)}) 또는 줄바꿈 차이"


def main(argv: list[str]) -> int:
    meta = doc_mod.MetaModel.load()
    failed = 0
    total_bytes = 0
    for name in argv:
        path = Path(name)
        total_bytes += path.stat().st_size
        problem = check(path, meta)
        if problem:
            failed += 1
            print(f"DIFF {path.name}: {problem}")
        else:
            print(f"same {path.name}")
    print(f"files={len(argv)} identical={len(argv) - failed} different={failed} bytes={total_bytes}")
    return 1 if failed else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
