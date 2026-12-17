#!/usr/bin/env python3
"""StarUML 5.0 파일(.uml, .unt)이 메타모델 규칙을 지키는지 검사한다.

StarUML 에서 열어 보기 전에 파일이 형식에 맞는지 미리 확인하는 용도다.
쓰기 도구가 만든 파일을 걸러 내는 안전망으로도 쓴다.

사용법:
    python validate_uml.py 파일1.uml [파일2.unt ...]

규칙표는 이 스크립트 옆의 staruml5_metamodel.json 을 쓴다. 다른 것을 쓰려면 --metamodel 로 준다.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("staruml5_reader", HERE / "staruml5_reader.py")
reader = importlib.util.module_from_spec(_spec)
sys.modules["staruml5_reader"] = reader
_spec.loader.exec_module(reader)

local = reader.local
INDEXED = re.compile(r"^(.*)\[(\d+)\]$")
# StarUML 이 저장하지 않는 부모 참조. 실제 파일 35개에서 확인한 유일한 예외다.
BACKREFS_NOT_STORED = {("OwnedViews", "OwnerDiagramView")}
PRIMITIVE_XML_TYPE = {"Integer": "integer", "Boolean": "boolean", "Real": "real", "String": "string"}


class MetaModel:
    def __init__(self, data: dict):
        self.classes = data["classes"]
        self.enums = data["enumerations"]
        self._slots: dict[str, dict] = {}

    def is_a(self, name: str, ancestor: str) -> bool:
        while name:
            if name == ancestor:
                return True
            name = self.classes.get(name, {}).get("super")
        return False

    def slots(self, class_name: str) -> dict:
        """상속받은 것까지 합친 속성, 참조, 컬렉션 목록."""
        if class_name in self._slots:
            return self._slots[class_name]
        merged = {"attributes": {}, "references": {}, "collections": {}}
        chain = []
        cur = class_name
        while cur:
            chain.append(cur)
            cur = self.classes[cur]["super"]
        for name in reversed(chain):
            for kind in merged:
                for slot in self.classes[name][kind]:
                    merged[kind][slot["name"]] = slot
        self._slots[class_name] = merged
        return merged


def check_file(path: Path, meta: MetaModel, stats: Counter, mismatches: Counter) -> list[str]:
    errors: list[str] = []
    text = reader.load_text(path, [])
    root = ET.fromstring(text)
    body = reader.child_named(root, "BODY")
    if body is None:
        return ["XPD:BODY 가 없음"]

    objects: dict[str, ET.Element] = {}
    for obj in body.iter():
        if local(obj.tag) != "OBJ":
            continue
        guid = obj.get("guid", "")
        if guid in objects:
            errors.append(f"guid 중복: {guid}")
        objects[guid] = obj

    def visit(obj: ET.Element, where: str) -> None:
        type_name = obj.get("type", "")
        stats["objects"] += 1
        if type_name not in meta.classes:
            errors.append(f"{where}: 메타모델에 없는 종류 {type_name}")
            return
        # 소스에서 추상으로 선언된 종류도 StarUML 자신이 객체로 저장한다
        # (예: UMLNameCompartmentView). 그래서 오류로 보지 않고 세기만 한다.
        if meta.classes[type_name]["abstract"]:
            stats["objects_of_abstract_kind"] += 1
        slots = meta.slots(type_name)
        counts: dict[str, int] = {}
        seen: Counter = Counter()

        for child in obj:
            tag = local(child.tag)
            name = child.get("name", "")
            base, index = name, None
            if m := INDEXED.match(name):
                base, index = m.group(1), int(m.group(2))
            here = f"{where}/{type_name}.{name}"

            if tag == "ATTR":
                stats["attrs"] += 1
                if name.startswith("#"):
                    if name[1:] not in slots["collections"]:
                        errors.append(f"{here}: 없는 컬렉션의 개수")
                    counts[name[1:]] = int(child.text or 0)
                elif base in ("ExtendedAttributeKey", "ExtendedAttributeValue") or name == "ExtendedAttributeCount":
                    pass
                elif name not in slots["attributes"]:
                    errors.append(f"{here}: 메타모델에 없는 속성")
                else:
                    slot = slots["attributes"][name]
                    expected = PRIMITIVE_XML_TYPE.get(slot["type"], slot["type"])
                    if child.get("type") != expected:
                        errors.append(f"{here}: 타입이 {child.get('type')} (기대값 {expected})")
                    if slot["type"] in meta.enums and (child.text or "") not in meta.enums[slot["type"]]:
                        errors.append(f"{here}: 열거값 {child.text!r} 이 정의에 없음")
                    if slot["derived"]:
                        errors.append(f"{here}: 저장되지 않아야 할 파생 속성")
            elif tag in ("REF", "OBJ"):
                kind = "collections" if index is not None else "references"
                slot = slots[kind].get(base)
                if slot is None:
                    errors.append(f"{here}: 메타모델에 없는 {'컬렉션' if index is not None else '참조'}")
                    if tag == "OBJ":
                        visit(child, here)
                    continue
                if index is not None:
                    seen[base] += 1
                if (tag == "OBJ") != slot["composite"]:
                    errors.append(f"{here}: {'소유' if slot['composite'] else '참조'} 관계인데 {tag} 로 저장됨")
                if tag == "OBJ":
                    # 자식이 부모를 가리키는 참조(예: Namespace, Owner)도 저장되어 있어야 한다.
                    c_type = child.get("type", "")
                    if (slot["otherSide"] and c_type in meta.classes
                            and (base, slot["otherSide"]) not in BACKREFS_NOT_STORED):
                        back_slot = meta.slots(c_type)["references"].get(slot["otherSide"])
                        if back_slot and not back_slot["derived"] and not back_slot["composite"]:
                            stats["owner_backrefs"] += 1
                            stored = [
                                (c.text or "").strip() for c in child
                                if local(c.tag) == "REF" and c.get("name") == slot["otherSide"]
                            ]
                            if stored != [obj.get("guid")]:
                                stats["owner_backrefs_missing"] += 1
                                errors.append(f"{here}: 자식의 {slot['otherSide']} 가 부모를 가리키지 않음")
                    # 선언된 타입과 실제 타입이 다른 경우가 StarUML 이 저장한 파일에도 있다
                    # (화면 요소의 라벨). 읽을 때 강제되지 않으므로 세기만 한다.
                    if child.get("type") in meta.classes and not meta.is_a(child.get("type"), slot["type"]):
                        stats["owned_type_differs_from_declared"] += 1
                        mismatches[(type_name, base, child.get("type"), slot["type"])] += 1
                    visit(child, here)
                else:
                    stats["refs"] += 1
                    target = objects.get((child.text or "").strip())
                    if target is None:
                        stats["refs_outside_file"] += 1
                        continue
                    if not meta.is_a(target.get("type", ""), slot["type"]):
                        stats["ref_type_differs_from_declared"] += 1
                        mismatches[(type_name, base, target.get("type"), slot["type"])] += 1
                    # 반대쪽에도 같은 관계가 저장되어 있는지 본다.
                    other = slot["otherSide"]
                    if other and target.get("type") in meta.classes:
                        t_slots = meta.slots(target.get("type"))
                        o_slot = t_slots["references"].get(other) or t_slots["collections"].get(other)
                        if o_slot and not o_slot["derived"] and not o_slot["composite"]:
                            back = [
                                (c.text or "").strip() for c in target
                                if local(c.tag) == "REF"
                                and re.sub(r"\[\d+\]$", "", c.get("name", "")) == other
                            ]
                            stats["two_sided_refs"] += 1
                            if obj.get("guid") not in back:
                                stats["two_sided_refs_missing_back"] += 1
                                errors.append(f"{here}: 반대쪽 {target.get('type')}.{other} 에 되돌아오는 참조가 없음")
            else:
                errors.append(f"{here}: 알 수 없는 태그 {tag}")

        for name, declared in counts.items():
            if seen[name] != declared:
                errors.append(f"{where}/{type_name}.#{name}: 개수 {declared} 인데 실제 {seen[name]}")
        for name, actual in seen.items():
            if name not in counts:
                errors.append(f"{where}/{type_name}.{name}: 개수 항목(#{name}) 없음")

    for top in body:
        if local(top.tag) == "OBJ":
            visit(top, path.name)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--metamodel", default=str(Path(__file__).resolve().parent / "staruml5_metamodel.json"))
    parser.add_argument("--max-errors", type=int, default=15)
    args = parser.parse_args(argv)

    meta = MetaModel(json.loads(Path(args.metamodel).read_text(encoding="utf-8")))
    stats: Counter = Counter()
    mismatches: Counter = Counter()
    failed = 0
    for name in args.files:
        errors = check_file(Path(name), meta, stats, mismatches)
        if errors:
            failed += 1
            print(f"FAIL {name}: {len(errors)} errors")
            for error in errors[: args.max_errors]:
                print("   ", error)
        else:
            print(f"ok   {name}")
    for (owner, slot, actual, declared), count in mismatches.most_common(12):
        print(f"note: {owner}.{slot} 은 {declared} 로 선언됐지만 실제 {actual} ({count}회)")
    print(f"files={len(args.files)} failed={failed} " + " ".join(f"{k}={v}" for k, v in sorted(stats.items())))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
