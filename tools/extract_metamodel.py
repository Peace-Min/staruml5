#!/usr/bin/env python3
"""StarUML 5.0 원본 소스에서 메타모델 정의를 뽑아 JSON 으로 저장한다.

StarUML 5.0 은 .uml 파일을 읽고 쓸 때 메타모델(요소 종류, 속성, 참조 목록)을
그대로 따라간다. 그 메타모델은 소스의 MetaModel.Define... 호출로 선언되어 있다.
이 스크립트는 그 호출만 골라 읽는다. 소스를 빌드하거나 실행하지 않는다.

사용법:
    python extract_metamodel.py <staruml/src 폴더> -o staruml5_metamodel.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# 메타모델을 선언하는 파일. 뒤 파일이 앞 파일의 클래스를 상속하므로 순서를 지킨다.
SOURCE_FILES = ["Core.pas", "ExtCore.pas", "ViewCore.pas", "UMLModels.pas", "UMLViews.pas"]

Q = r"'([^']*)'"
BOOL = r"(True|False)"
FIND = re.compile(rf"\bM\s*:=\s*MetaModel\.FindMetaClass\({Q}\)")
CLASS = re.compile(rf"MetaModel\.DefineMetaClass\(\s*(\w+)\s*,\s*{Q}\s*,\s*{BOOL}\s*\)")
ENUM = re.compile(rf"MetaModel\.DefineMetaEnumeration\({Q}\)")
LITERAL = re.compile(rf"MetaModel\.DefineMetaLiteral\(\s*E\s*,\s*{Q}\s*\)")
PRIMITIVE = re.compile(rf"MetaModel\.DefineMetaPrimitiveType\({Q}\)")
DATATYPE = re.compile(rf"MetaModel\.DefineMetaDataType\({Q}\)")
INHERIT = re.compile(rf"MetaModel\.DefineMetaInheritance\({Q}\s*,\s*{Q}\)")
ATTRIBUTE = re.compile(
    rf"MetaModel\.DefineMetaAttribute\(\s*M\s*,\s*{Q}\s*,\s*{Q}\s*,\s*{BOOL}\s*,\s*{BOOL}"
    rf"(?:\s*,\s*{Q})?\s*\)"
)
ASSOC_END = re.compile(
    rf"MetaModel\.DefineMeta(Reference|Collection)\(\s*M\s*,\s*{Q}\s*,\s*{Q}\s*,\s*{BOOL}\s*,\s*{BOOL}"
    rf"\s*,\s*(mak\w+)(?:\s*,\s*{Q}(?:\s*,\s*(mae\w+))?)?\s*\)"
)
ANY_DEFINE = re.compile(r"MetaModel\.DefineMeta\w+\(")


def extract(src_dir: Path) -> tuple[dict, list[str]]:
    meta = {"primitives": [], "dataTypes": [], "enumerations": {}, "classes": {}}
    problems: list[str] = []

    def klass(name: str) -> dict:
        return meta["classes"].setdefault(
            name,
            {"abstract": False, "super": None, "definedIn": "",
             "attributes": [], "references": [], "collections": []},
        )

    for file_name in SOURCE_FILES:
        current_class = None
        current_enum = None
        path = src_dir / file_name
        for line_no, raw in enumerate(path.read_text(encoding="latin-1").splitlines(), 1):
            line = raw.split("//", 1)[0]
            # 선언부(함수 원형, 구현 머리)는 호출이 아니므로 건너뛴다.
            if re.match(r"\s*(function|procedure)\b", line):
                continue

            found = FIND.search(line)
            if found:
                current_class = found.group(1)
                continue
            if not ANY_DEFINE.search(line):
                continue

            if m := CLASS.search(line):
                entry = klass(m.group(2))
                entry["abstract"] = m.group(3) == "True"
                entry["definedIn"] = file_name
            elif m := ENUM.search(line):
                current_enum = m.group(1)
                meta["enumerations"][current_enum] = []
            elif m := LITERAL.search(line):
                meta["enumerations"][current_enum].append(m.group(1))
            elif m := PRIMITIVE.search(line):
                meta["primitives"].append(m.group(1))
            elif m := DATATYPE.search(line):
                meta["dataTypes"].append(m.group(1))
            elif m := INHERIT.search(line):
                klass(m.group(2))["super"] = m.group(1)
            elif m := ATTRIBUTE.search(line):
                klass(current_class)["attributes"].append({
                    "name": m.group(1), "type": m.group(2),
                    "readOnly": m.group(3) == "True", "derived": m.group(4) == "True",
                    "default": m.group(5) or "",
                })
            elif m := ASSOC_END.search(line):
                key = "references" if m.group(1) == "Reference" else "collections"
                klass(current_class)[key].append({
                    "name": m.group(2), "type": m.group(3),
                    "readOnly": m.group(4) == "True", "derived": m.group(5) == "True",
                    "composite": m.group(6) == "makComposite",
                    "aggregate": m.group(6),
                    "otherSide": m.group(7) or "",
                    "otherSideKind": (m.group(8) or "maeReference") if m.group(7) else "",
                })
            else:
                problems.append(f"{file_name}:{line_no}: 해석하지 못한 정의: {raw.strip()}")

    for name, entry in meta["classes"].items():
        if entry["super"] and entry["super"] not in meta["classes"]:
            problems.append(f"{name}: 상위 클래스 {entry['super']} 가 정의되어 있지 않음")
        if not entry["definedIn"]:
            problems.append(f"{name}: DefineMetaClass 없이 쓰임")
    return meta, problems


CONTAIN_FUNC = re.compile(
    r"^function P(\w+)\.CanContainKind\(Kind: string\): Boolean;(.*?)^end;", re.M | re.S
)
CONTAIN_TOKEN = re.compile(
    r"IsKindOf\(Kind,\s*'(\w+)'\)|Result\s*:=\s*(True|False|inherited CanContainKind\(Kind\))"
)


def extract_containment(src_dir: Path) -> tuple[dict, list[str]]:
    """어떤 요소가 어떤 요소를 담을 수 있는지 정한 CanContainKind 함수들을 표로 옮긴다.

    StarUML 화면에서 요소를 만들 때 적용되는 규칙이다. 함수는 모두
    "이 종류면 허용/거부, 아니면 상위 규칙을 따름" 꼴이라 그대로 표가 된다.
    """
    table: dict = {}
    problems: list[str] = []
    for file_name in ("Core.pas", "ExtCore.pas", "UMLModels.pas"):
        text = (src_dir / file_name).read_text(encoding="latin-1")
        for match in CONTAIN_FUNC.finditer(text):
            name, body = match.group(1), match.group(2)
            if name == "Model":
                continue        # 기본 규칙: 메타모델에 담을 자리가 있으면 허용.
            rules, kinds, otherwise = [], [], None
            for kind, result in CONTAIN_TOKEN.findall(body):
                if kind:
                    kinds.append(kind)
                elif kinds:
                    if result.startswith("inherited"):
                        problems.append(f"{name}.CanContainKind: 조건 뒤에 inherited 가 옴")
                    rules.append({"kinds": kinds, "allow": result == "True"})
                    kinds = []
                else:
                    otherwise = "inherit" if result.startswith("inherited") else result == "True"
            if otherwise is None:
                problems.append(f"{name}.CanContainKind: 마지막 분기를 해석하지 못함")
            table[name] = {"rules": rules, "otherwise": otherwise}
    return table, problems


# 소스의 정의와 실제로 만드는 객체가 다른 자리. StarUML 은 실제 객체의 종류로 저장하고, 정의대로 쓴 파일은
# "Invalid class typecast" 로 열지 못한다. PUMLSwimlaneView.Setup 이 LabelView 를 만든다.
CORRECTIONS = {("UMLSwimlaneView", "NameLabel"): "LabelView"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("src_dir", help="StarUML 5.0 소스의 staruml/src 폴더")
    parser.add_argument("-o", "--output", default="staruml5_metamodel.json")
    args = parser.parse_args(argv)

    meta, problems = extract(Path(args.src_dir))
    for (name, slot), type_name in CORRECTIONS.items():
        next(r for r in meta["classes"][name]["references"] if r["name"] == slot)["type"] = type_name
    containment, more = extract_containment(Path(args.src_dir))
    problems += more
    for name in containment:
        if name not in meta["classes"]:
            problems.append(f"포함 규칙의 {name} 이 메타모델에 없음")
    meta = {
        "source": "StarUML 5.0 원본 소스 (staruml-src.zip, GPL) 의 MetaModel.Define... 호출",
        "files": SOURCE_FILES,
        **meta,
        "containment": containment,
    }
    Path(args.output).write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    classes = meta["classes"].values()
    print(f"classes={len(meta['classes'])} "
          f"(abstract={sum(c['abstract'] for c in classes)}) "
          f"attributes={sum(len(c['attributes']) for c in classes)} "
          f"references={sum(len(c['references']) for c in classes)} "
          f"collections={sum(len(c['collections']) for c in classes)} "
          f"enumerations={len(meta['enumerations'])} "
          f"literals={sum(len(v) for v in meta['enumerations'].values())} "
          f"containment_rules={len(containment)}")
    for problem in problems:
        print("PROBLEM:", problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
