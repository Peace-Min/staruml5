#!/usr/bin/env python3
"""StarUML 5.0 파일을 고치는 명령줄 도구. LLM 이 쓰도록 만든 입구다.

  빈 프로젝트 만들기    python staruml5_edit.py new 새파일.uml --packages Class,ClassDiagram,SequenceDiagram
  종류 목록 보기        python staruml5_edit.py types
  종류의 속성 보기      python staruml5_edit.py describe UMLClass
  기존 시퀀스 되읽기    python staruml5_edit.py sequences 원본.uml
  편집 적용             python staruml5_edit.py apply 원본.uml 편집.json -o 결과.uml

원본 파일은 절대 고치지 않는다. 결과는 항상 새 파일로 쓰고, 쓴 뒤에 형식 검사를 한다.
검사에 실패하면 결과 파일을 남기지 않는다.

편집 파일(JSON) 형식:

  {"edits": [
    {"op": "create", "as": "c1", "type": "UMLClass", "in": "Class",
     "name": "LoanService", "attrs": {"Documentation": "설명"}},
    {"op": "create", "type": "UMLAttribute", "in": "@c1", "name": "maxLoans",
     "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate"}},
    {"op": "create", "type": "UMLDependency", "in": "Class",
     "refs": {"Client": "@c1", "Supplier": "Class::Catalog"}},
    {"op": "set", "target": "Class::Book", "attrs": {"Documentation": "..."}},
    {"op": "delete", "target": "guid:XXXXXXXXXXXXXXXXXXXXXXXX"}
  ]}

요소를 가리키는 방법은 세 가지다.
  "패키지::클래스"   이름 경로. 최상위(프로젝트)는 쓰지 않는다.
  "guid:..."         같은 이름이 여럿일 때.
  "@별칭"            같은 편집 파일 안에서 "as" 로 붙인 이름.

"in" 은 새 요소를 담을 부모다. 들어갈 자리는 종류에 맞춰 자동으로 고른다
(속성은 Attributes, 연산은 Operations). 자리가 여럿이면 "where" 로 지정한다.
프로젝트 바로 아래에 만들려면 "in": "/" 를 쓴다.
양방향 관계의 반대쪽은 자동으로 맞춘다. 한쪽만 적으면 된다.
StarUML 화면에서 만들 수 없는 조합(예: 패키지 바로 아래의 속성)은 거부한다.

클래스 다이어그램은 "class_diagram" 한 번으로 통째로 만든다. 클래스와 관계는 먼저 모델에
만들어 두고(create), 다이어그램은 그것을 참조해 상자와 선을 놓는다. 클래스를 새로 만들지 않는다.

    {"op": "class_diagram", "in": "ClassDiagram", "name": "대출 처리",
     "elements": ["@c1", "Class::Catalog", "Class::Book"]}

  elements   그릴 요소. 클래스, 인터페이스, 열거형, 액터, 패키지. 자리는 자동으로 잡는다
             (부모와 쓰는 쪽이 위). 자리를 직접 정하려면 elements 대신 "rows" 를 쓴다.
             "rows": [["@base"], ["@c1", "Class::Book"]]  위에서 아래로 줄, 줄 안은 왼쪽부터.
  relations  생략하면 그린 요소들 사이의 일반화, 실체화, 의존, 연관을 모델에서 찾아 모두 그린다.
             일부만 그리려면 관계를 가리키는 목록을, 선 없이 그리려면 [] 를 준다.
  members    false 면 속성 칸과 연산 칸을 숨기고 이름만 그린다. 기본은 true.

시퀀스 다이어그램은 "sequence" 한 번으로 통째로 만든다. 객체 상자, 생명선, 화살표,
번호 라벨까지 함께 만들어지므로 StarUML 에서 열면 바로 그림으로 보인다.

    {"op": "sequence", "in": "SequenceDiagram", "name": "도서 대출",
     "objects": [
       {"as": "who", "class": "Class::Librarian"},
       {"as": "svc", "class": "Class::LoanService"}
     ],
     "messages": [
       {"from": "who", "to": "svc", "name": "대출 요청", "kind": "send"},
       {"from": "svc", "to": "svc", "name": "대출 가능 여부 확인"},
       {"from": "svc", "to": "who", "name": "대출 결과", "kind": "return"}
     ],
     "fragments": [
       {"kind": "alt", "from": 2, "to": 3,
        "operands": [{"guard": "대출 가능", "to": 2}, {"guard": "한도 초과"}]}
     ]}

  objects    가로 순서대로 적는다. "class" 는 클래스나 액터, "name" 은 객체 이름(없어도 됨).
  messages   위에서 아래 순서대로 적는다. 이 순서가 곧 번호다.
             kind 는 call(기본, 활성 막대 표시) | send | return(점선) | create | destroy.
             from 과 to 가 같으면 자기 호출이다. call 에는 "operation" 으로 실제 연산을 연결할 수 있다.
             그 밖에 "arguments", "return", "iteration", "branch", "stereotype".
  fragments  alt, opt, loop 같은 묶음 상자. from, to 는 1부터 세는 메시지 번호다.
             칸이 하나면 operands 대신 "guard" 만 적는다.

새 리소스를 어디에 둘지 따로 지시받지 않았으면, 그 종류가 모여 있는 상위 패키지 바로 아래에
만든다. 하위 패키지를 새로 만들어 나누는 것은 사람이 정한다.

기존 시퀀스를 고칠 때는 sequences 로 되읽은 내용을 손본 뒤, 옛 것을 지우고 다시 만든다.

    {"op": "delete", "target": "guid:..."}     sequences 출력의 "set" 값
    {"op": "sequence", ...}
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str):
    if name in sys.modules:         # 모듈마다 따로 불러오면 DocError 가 서로 다른 클래스가 된다.
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


doc_mod = _load("staruml5_doc")
DocError = doc_mod.DocError


# ---------------------------------------------------------------- 편집 적용

def apply_edits(document, edits: list[dict]) -> list[str]:
    """편집 목록을 차례로 적용하고, 한 일을 한 줄씩 돌려준다."""
    aliases: dict[str, object] = {}
    log: list[str] = []

    def resolve(spec):
        if isinstance(spec, str) and spec.startswith("@"):
            if spec[1:] not in aliases:
                raise DocError(f"아직 만들지 않은 별칭입니다: {spec}")
            return aliases[spec[1:]]
        return document.find(spec)

    def resolve_refs(el_type: str, refs: dict) -> dict:
        out = {}
        for name, value in refs.items():
            if value is None:
                out[name] = None
            elif isinstance(value, list):
                out[name] = [resolve(v) for v in value]
            else:
                out[name] = resolve(value)
        return out

    for number, edit in enumerate(edits, 1):
        op = edit.get("op")
        try:
            if op == "create":
                attrs = dict(edit.get("attrs") or {})
                if "name" in edit:
                    attrs["Name"] = edit["name"]
                owner = resolve(edit["in"])
                el = document.create(
                    edit["type"], owner, edit.get("where"), attrs,
                    resolve_refs(edit["type"], edit.get("refs") or {}),
                    force=bool(edit.get("force")),
                )
                if edit.get("as"):
                    aliases[edit["as"]] = el
                if owner.name:
                    where = document.qualified_name(owner)
                elif owner.type == "UMLProject":
                    where = "(최상위)"
                else:
                    where = f"이름 없는 {owner.type}"
                log.append(f"만듦: {el.type} '{el.name}' → {where} 의 {el.slot}  guid:{el.guid}")
            elif op == "set":
                el = resolve(edit["target"])
                for name, value in (edit.get("attrs") or {}).items():
                    document.set_attr(el, name, value)
                for name, value in resolve_refs(el.type, edit.get("refs") or {}).items():
                    found = document.meta.slot(el.type, name)
                    if found and found[0] == "collections":
                        for one in value if isinstance(value, list) else [value]:
                            document.add_ref(el, name, one)
                    else:
                        document.set_ref(el, name, value)
                log.append(f"고침: {el.type} '{document.qualified_name(el)}'")
            elif op == "delete":
                el = resolve(edit["target"])
                label = f"{el.type} '{document.qualified_name(el)}'"
                count = document.delete(el)
                log.append(f"지움: {label} (안에 든 것 포함 {count}개)")
            elif op == "sequence":
                owner = resolve(edit["in"])
                made = _load("staruml5_seq").build_sequence(
                    document, owner, edit["name"], edit.get("objects") or [],
                    edit.get("messages") or [], edit.get("fragments"), resolve=resolve,
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                log.append(
                    f"만듦: 시퀀스 다이어그램 '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(객체 {len(edit.get('objects') or [])}, 메시지 {len(edit.get('messages') or [])}, "
                    f"묶음 {len(edit.get('fragments') or [])})  guid:{made.guid}"
                )
            elif op == "class_diagram":
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_class").build_class_diagram(
                    document, owner, edit["name"], edit.get("elements"), edit.get("rows"),
                    edit.get("relations", "auto"), bool(edit.get("members", True)), resolve=resolve,
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                view = made.owned["DiagramView"]
                shapes = [v for v in view.children()]
                lines = sum(1 for v in shapes if "Head" in v.refs)
                log.append(
                    f"만듦: 클래스 다이어그램 '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(상자 {len(shapes) - lines}, 선 {lines})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            else:
                raise DocError(f"모르는 op 입니다: {op!r} (create, set, delete, sequence, class_diagram 중 하나)")
        except KeyError as exc:
            raise DocError(f"{number}번째 편집에 {exc} 항목이 없습니다.") from None
        except DocError as exc:
            raise DocError(f"{number}번째 편집({op}): {exc}") from None
    return log


def validate_file(path: Path) -> list[str]:
    validator = _load("validate_uml")
    meta = validator.MetaModel(json.loads(doc_mod.DEFAULT_METAMODEL.read_text(encoding="utf-8")))
    return validator.check_file(path, meta, Counter(), Counter())


def cmd_apply(args) -> int:
    source, target = Path(args.source), Path(args.output)
    if target.resolve() == source.resolve():
        raise DocError("결과 파일이 원본과 같습니다. 원본은 덮어쓰지 않습니다.")
    if target.exists() and not args.force:
        raise DocError(f"결과 파일이 이미 있습니다: {target} (덮어쓰려면 --force)")

    data = json.loads(Path(args.edits).read_text(encoding="utf-8"))
    edits = data["edits"] if isinstance(data, dict) else data

    document = doc_mod.Document.load(source)
    before = sum(1 for _ in document.elements())
    log = apply_edits(document, edits)
    document.save(target, overwrite=True)

    errors = validate_file(target)
    # 다시 읽어서 한 번 더 썼을 때 같은 내용이 나오는지도 본다.
    again = doc_mod.Document.load(target)
    if (again.bom + again.to_text().encode("utf-8")) != target.read_bytes():
        errors.append("다시 읽어 쓴 결과가 저장한 내용과 다름")
    if errors:
        target.unlink()
        print(f"실패: 형식 검사에서 문제 {len(errors)}건. 결과 파일을 남기지 않았습니다.")
        for error in errors[:20]:
            print("  ", error)
        return 1

    for line in log:
        print(line)
    after = sum(1 for _ in document.elements())
    print(f"완료: 편집 {len(edits)}건, 요소 {before}개 → {after}개, 형식 검사 통과")
    print(f"결과 파일: {target}")
    return 0


def cmd_sequences(args) -> int:
    document = doc_mod.Document.load(args.source)
    found = _load("staruml5_seq").describe_sequences(document)
    print(json.dumps(found, ensure_ascii=False, indent=1))
    return 0


# ---------------------------------------------------------------- 종류 안내

def cmd_new(args) -> int:
    target = Path(args.output)
    if target.exists() and not args.force:
        raise DocError(f"결과 파일이 이미 있습니다: {target} (덮어쓰려면 --force)")
    document = doc_mod.Document.blank(args.title)
    project = document.roots[0][1]
    for name in [n.strip() for n in (args.packages or "").split(",") if n.strip()]:
        document.create("UMLPackage", project, attrs={"Name": name})
    document.save(target, overwrite=True)
    errors = validate_file(target)
    if errors:
        target.unlink()
        raise DocError("형식 검사 실패: " + "; ".join(errors[:5]))
    print(f"빈 프로젝트를 만들었습니다: {target} (요소 {len(document.index)}개, 형식 검사 통과)")
    return 0


def cmd_types(args) -> int:
    meta = doc_mod.MetaModel.load()
    names = sorted(
        n for n, c in meta.classes.items()
        if not c["abstract"] and (args.views or not n.endswith("View")) and n.startswith("UML")
    )
    print(f"만들 수 있는 종류 {len(names)}개" + ("" if args.views else " (화면 요소 제외, 보려면 --views)"))
    print(", ".join(names))
    return 0


def cmd_describe(args) -> int:
    meta = doc_mod.MetaModel.load()
    name = args.type
    if name not in meta.classes:
        raise DocError(f"메타모델에 없는 종류입니다: {name}")
    slots = meta.slots(name)
    print(f"{name}  (상속: {' > '.join(meta.chain(name))})")

    print("속성 (attrs):")
    for slot in slots["attributes"].values():
        if slot["derived"]:
            continue
        note = f"  기본값 {slot['default']}" if slot["default"] else ""
        if slot["type"] in meta.enums:
            note += f"  값: {' | '.join(meta.enums[slot['type']])}"
        print(f"  {slot['name']}: {slot['type']}{note}")

    print("참조 (refs):")
    for kind, many in (("references", ""), ("collections", "  여러 개")):
        for slot in slots[kind].values():
            if slot["derived"] or slot["composite"]:
                continue
            other = f"  (반대쪽 {slot['otherSide']} 자동)" if slot["otherSide"] else ""
            print(f"  {slot['name']} → {slot['type']}{many}{other}")

    print("안에 만들 수 있는 것 (이 종류를 in 으로 지정):")
    for kind, many in (("references", "하나"), ("collections", "여러 개")):
        for slot in slots[kind].values():
            if slot["composite"] and not slot["derived"]:
                print(f"  {slot['name']}: {slot['type']} {many}")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="StarUML 5.0 파일 편집 도구", epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("new", help="빈 프로젝트 파일을 만든다")
    p.add_argument("output")
    p.add_argument("--title", default="Untitled")
    p.add_argument("--packages", help="프로젝트 바로 아래에 만들 패키지 이름. 쉼표로 구분")
    p.add_argument("--force", action="store_true", help="결과 파일이 이미 있어도 덮어쓴다")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("apply", help="편집 파일을 적용해 새 파일로 저장")
    p.add_argument("source")
    p.add_argument("edits")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--force", action="store_true", help="결과 파일이 이미 있어도 덮어쓴다")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("sequences", help="파일의 시퀀스 다이어그램을 sequence 편집 형식으로 출력")
    p.add_argument("source")
    p.set_defaults(func=cmd_sequences)

    p = sub.add_parser("types", help="만들 수 있는 요소 종류 목록")
    p.add_argument("--views", action="store_true")
    p.set_defaults(func=cmd_types)

    p = sub.add_parser("describe", help="한 종류의 속성, 참조, 담을 수 있는 것")
    p.add_argument("type")
    p.set_defaults(func=cmd_describe)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except DocError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
