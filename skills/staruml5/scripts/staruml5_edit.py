#!/usr/bin/env python3
"""StarUML 5.0 파일을 고치는 명령줄 도구. LLM 이 쓰도록 만든 입구다.

  빈 프로젝트 만들기    python staruml5_edit.py new 새파일.uml --packages Library
  종류 목록 보기        python staruml5_edit.py types
  종류의 속성 보기      python staruml5_edit.py describe UMLClass
  기존 시퀀스 되읽기    python staruml5_edit.py sequences 원본.uml
  기존 유스케이스 되읽기 python staruml5_edit.py usecases 원본.uml
  기존 액티비티 되읽기  python staruml5_edit.py activities 원본.uml
  기존 상태 되읽기      python staruml5_edit.py statecharts 원본.uml
  기존 협력 되읽기      python staruml5_edit.py collaborations 원본.uml
  편집 적용             python staruml5_edit.py apply 원본.uml 편집.json -o 결과.uml

원본 파일은 절대 고치지 않는다. 결과는 항상 새 파일로 쓰고, 쓴 뒤에 형식 검사를 한다.
검사에 실패하면 결과 파일을 남기지 않는다.

편집 파일(JSON) 형식. 아래의 Library 는 예시 파일의 패키지 이름이다. 실제 경로는 파일마다 다르니
읽기 도구(staruml5_reader.py)의 결과에서 찾아 쓴다.

  {"edits": [
    {"op": "create", "as": "c1", "type": "UMLClass", "in": "Library",
     "name": "LoanService", "attrs": {"Documentation": "설명"}},
    {"op": "create", "type": "UMLAttribute", "in": "@c1", "name": "maxLoans",
     "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate"}},
    {"op": "create", "type": "UMLDependency", "in": "Library",
     "refs": {"Client": "@c1", "Supplier": "Library::Catalog"}},
    {"op": "set", "target": "Library::Book", "attrs": {"Documentation": "..."}},
    {"op": "delete", "target": "guid:XXXXXXXXXXXXXXXXXXXXXXXX"}
  ]}

요소를 가리키는 방법은 세 가지다.
  "패키지::클래스"   이름 경로. 최상위(프로젝트)는 쓰지 않는다.
  "guid:..."         같은 이름이 여럿일 때. 읽기 결과의 다이어그램 목록과 적용 출력에 나온다.
  "@별칭"            같은 편집 파일 안에서 "as" 로 붙인 이름.

"in" 은 새 요소를 담을 부모다. 들어갈 자리는 종류에 맞춰 자동으로 고른다
(속성은 Attributes, 연산은 Operations). 자리가 여럿이면 "where" 로 지정한다.
프로젝트 바로 아래에 만들려면 "in": "/" 를 쓴다.
양방향 관계의 반대쪽은 자동으로 맞춘다. 한쪽만 적으면 된다.
StarUML 화면에서 만들 수 없는 조합(예: 패키지 바로 아래의 속성)은 거부한다.

delete 는 그 요소에 걸린 관계와 그 요소를 그린 상자와 선도 함께 지운다. 같은 경로에 모델 요소와
다이어그램이 함께 있으면(패키지와 같은 이름의 다이어그램) 거부하고 guid 를 알려 준다.

클래스 다이어그램은 "class_diagram" 한 번으로 통째로 만든다. 클래스와 관계는 먼저 모델에
만들어 두고(create), 다이어그램은 그것을 참조해 상자와 선을 놓는다. 클래스를 새로 만들지 않는다.

    {"op": "class_diagram", "in": "Library", "name": "대출 처리",
     "elements": ["@c1", "Library::Catalog", "Library::Book"]}

  elements   그릴 요소. 클래스, 인터페이스, 열거형, 액터, 패키지. 자리는 자동으로 잡는다
             (부모와 쓰는 쪽이 위). 자리를 직접 정하려면 elements 대신 "rows" 를 쓴다.
             "rows": [["@base"], ["@c1", "Library::Book"]]  위에서 아래로 줄, 줄 안은 왼쪽부터.
  relations  생략하면 그린 요소들 사이의 일반화, 실체화, 의존, 연관을 모델에서 찾아 모두 그린다.
             일부만 그리려면 관계를 가리키는 목록을, 선 없이 그리려면 [] 를 준다.
  members    false 면 속성 칸과 연산 칸을 숨기고 이름만 그린다. 기본은 true.
  hide_empty true 면 내용이 없는 칸을 숨긴다. 기본은 false(StarUML 처럼 빈 칸도 그린다).
             숨긴 칸은 나중에 속성을 추가해도 그림에 나오지 않는다.

유스케이스 다이어그램("usecase_diagram")도 같은 방식이고, 액티비티 다이어그램("activity")은 노드와 화살표까지
한 번에 만든다. 둘의 항목은 references/edit-format.md 에 있다.

    {"op": "usecase_diagram", "in": "Library", "name": "대출 업무", "boundary": "도서관 시스템",
     "elements": ["Library::Clerk", "Library::도서 대출"]}
    {"op": "activity", "in": "Library", "name": "대출 절차",
     "nodes": [{"as": "s", "kind": "initial"}, {"as": "a", "name": "대출 신청"}, {"as": "e", "kind": "final"}],
     "flows": [{"from": "s", "to": "a"}, {"from": "a", "to": "e"}]}

시퀀스 다이어그램은 "sequence" 한 번으로 통째로 만든다. 객체 상자, 생명선, 화살표,
번호 라벨까지 함께 만들어지므로 StarUML 에서 열면 바로 그림으로 보인다.

    {"op": "sequence", "in": "Library", "name": "도서 대출",
     "objects": [
       {"as": "who", "class": "Library::Librarian"},
       {"as": "svc", "class": "Library::LoanService"},
       {"as": "pay", "name": "결제 서버"}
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

  objects    가로 순서대로 적는다. "class" 는 모델에 있는 클래스나 액터, "name" 은 객체 이름이다.
             둘 중 하나는 있어야 한다. 모델에 없는 참여자(외부 시스템 등)는 "name" 만 준다.
  messages   위에서 아래 순서대로 적는다. 이 순서가 곧 번호다.
             kind 는 call(기본, 활성 막대 표시) | send | return(점선) | create | destroy.
             from 과 to 가 같으면 자기 호출이다. call 에는 "operation" 으로 실제 연산을 연결할 수 있다.
             그 밖에 "arguments", "return", "iteration", "branch", "stereotype".
  fragments  alt, opt, loop 같은 묶음 상자. from, to 는 1부터 세는 메시지 번호다.
             칸이 하나면 operands 대신 "guard" 만 적는다.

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

# 상자와 선으로 된 다이어그램. op -> (다이어그램 종류, 알릴 때 쓰는 이름)
BOX_DIAGRAMS = {
    "class_diagram": ("UMLClassDiagram", "클래스 다이어그램"),
    "component_diagram": ("UMLComponentDiagram", "컴포넌트 다이어그램"),
    "deployment_diagram": ("UMLDeploymentDiagram", "배치 다이어그램"),
}


def apply_edits(document, edits: list[dict]) -> list[str]:
    """편집 목록을 차례로 적용하고, 한 일을 한 줄씩 돌려준다."""
    aliases: dict[str, object] = {}
    log: list[str] = []

    def resolve(spec, exact=False):
        if isinstance(spec, str) and spec.startswith("@"):
            if spec[1:] not in aliases:
                raise DocError(f"아직 만들지 않은 별칭입니다: {spec}")
            return aliases[spec[1:]]
        return document.find(spec, exact=exact)

    existed = set(document.index)            # 이번 편집 전에 이미 있던 요소
    grew: dict[tuple[str, str], str] = {}    # (클래스 guid, 칸) -> 칸의 이름. 새 속성, 연산이 생긴 곳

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
                twin = next((c for c in owner.children()
                             if attrs.get("Name") and c.type == edit["type"] and c.name == attrs["Name"]), None)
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
                if twin is not None:
                    log.append(f"  알림: 같은 자리에 같은 이름의 {el.type} '{el.name}' 이(가) 이미 있었습니다 "
                               f"(guid:{twin.guid}). 이제 둘입니다. 이미 있는 것을 쓰려던 것이면 이 편집을 뺍니다.")
                if el.type in MEMBER_COMPARTMENT:
                    grew[(owner.guid, MEMBER_COMPARTMENT[el.type][0])] = MEMBER_COMPARTMENT[el.type][1]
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
                # 같은 경로에 패키지와 다이어그램이 함께 있으면 어느 쪽인지 guid 로 받는다.
                el = resolve(edit["target"], exact=True)
                label = f"{el.type} '{document.qualified_name(el)}'"
                is_diagram = el.type.endswith("Diagram")
                was_default = is_diagram and el.attrs.get("DefaultDiagram") == "True"
                whole = bool(edit.get("with_contents"))
                if whole:
                    count = _load("staruml5_activity").delete_with_contents(document, el)
                    document.last_delete_also = {}
                else:
                    count = document.delete(el)
                log.append(f"지움: {label} (안에 든 것 포함 {count}개)")
                if whole:
                    log.append("  이 그림에만 있던 노드, 화살표, 구획도 모델에서 지웠습니다.")
                elif is_diagram:
                    log.append("  그림만 지웠습니다. 모델의 요소(클래스, 관계, 패키지)는 그대로입니다.")
                if was_default:
                    log.append("  알림: 프로젝트를 열 때 처음 보이는 기본 다이어그램이었습니다. 이제 기본 다이어그램이 "
                               "없습니다. StarUML 에서 다른 다이어그램을 기본으로 정할 수 있습니다.")
                if document.last_delete_also:
                    listed = ", ".join(f"{kind} {n}" for kind, n in sorted(document.last_delete_also.items()))
                    log.append(f"  함께 지움(이 요소에 걸린 관계와 이 요소를 그린 그림): {listed}")
            elif op in ("sequence", "sequence_role"):
                owner = resolve(edit["in"])
                made = _load("staruml5_seq").build_sequence(
                    document, owner, edit["name"], edit.get("objects") or [],
                    edit.get("messages") or [], edit.get("fragments"), resolve=resolve,
                    roles=op == "sequence_role" or bool(edit.get("roles")),
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                log.append(
                    f"만듦: {'역할 기반 ' if made.type == 'UMLCollaboration' else ''}시퀀스 다이어그램 '{edit['name']}' → "
                    f"{document.qualified_name(owner)} "
                    f"(객체 {len(edit.get('objects') or [])}, 메시지 {len(edit.get('messages') or [])}, "
                    f"묶음 {len(edit.get('fragments') or [])})  guid:{made.guid}"
                )
            elif op in BOX_DIAGRAMS:
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_class").build_class_diagram(
                    document, owner, edit["name"], edit.get("elements"), edit.get("rows"),
                    edit.get("relations", "auto"), bool(edit.get("members", True)), resolve=resolve,
                    hide_empty=bool(edit.get("hide_empty", False)), kind=BOX_DIAGRAMS[op][0],
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                view = made.owned["DiagramView"]
                shapes = [v for v in view.children()]
                lines = sum(1 for v in shapes if "Head" in v.refs)
                log.append(
                    f"만듦: {BOX_DIAGRAMS[op][1]} '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(상자 {len(shapes) - lines}, 선 {lines})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            elif op == "usecase_diagram":
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_usecase").build_usecase_diagram(
                    document, owner, edit["name"], edit.get("elements"), edit.get("columns"),
                    edit.get("right"), edit.get("boundary"), edit.get("relations", "auto"), resolve=resolve,
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                shapes = [v for v in made.owned["DiagramView"].children() if "Model" in v.refs]
                lines = sum(1 for v in shapes if "Head" in v.refs)
                log.append(
                    f"만듦: 유스케이스 다이어그램 '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(상자 {len(shapes) - lines}, 선 {lines})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            elif op == "activity":
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_activity").build_activity(
                    document, owner, edit["name"], edit["nodes"], edit.get("flows") or [], edit.get("lanes"),
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                log.append(
                    f"만듦: 액티비티 다이어그램 '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(노드 {len(edit['nodes'])}, 화살표 {len(edit.get('flows') or [])}, "
                    f"구획 {len(edit.get('lanes') or [])})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            elif op == "statechart":
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_state").build_statechart(
                    document, owner, edit["name"], edit["states"], edit.get("transitions") or [],
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                log.append(
                    f"만듦: 상태 다이어그램 '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(상태 {len(edit['states'])}, 전이 {len(edit.get('transitions') or [])})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            elif op in ("collaboration", "collaboration_role"):
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_collab").build_collaboration(
                    document, owner, edit["name"], edit.get("objects") or [], edit.get("messages") or [],
                    edit.get("links"), resolve=resolve, roles=op == "collaboration_role",
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                log.append(
                    f"만듦: {'역할 기반 ' if op == 'collaboration_role' else ''}협력 다이어그램 '{edit['name']}' → "
                    f"{document.qualified_name(owner)} (객체 {len(edit.get('objects') or [])}, "
                    f"메시지 {len(edit.get('messages') or [])})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            elif op == "composite_structure":
                owner = resolve(edit["in"])
                made, notes = _load("staruml5_structure").build_composite_structure(
                    document, owner, edit["name"], resolve(edit["class"]), edit.get("parts"), edit.get("ports"),
                    edit.get("connectors", "auto"), resolve=resolve,
                )
                if edit.get("as"):
                    aliases[edit["as"]] = made
                shapes = [v for v in made.owned["DiagramView"].children() if "Model" in v.refs]
                lines = sum(1 for v in shapes if "Head" in v.refs)
                log.append(
                    f"만듦: 복합 구조 다이어그램 '{edit['name']}' → {document.qualified_name(owner)} "
                    f"(상자 {len(shapes) - lines}, 연결자 {lines})  guid:{made.guid}"
                )
                log.extend("  알림: " + note for note in notes)
            else:
                raise DocError(f"모르는 op 입니다: {op!r} "
                               f"(create, set, delete, class_diagram, component_diagram, deployment_diagram, "
                               f"usecase_diagram, sequence, sequence_role, collaboration, collaboration_role, activity, statechart, "
                               f"composite_structure 중 하나)")
        except KeyError as exc:
            raise DocError(f"{number}번째 편집에 {exc} 항목이 없습니다.") from None
        except DocError as exc:
            raise DocError(f"{number}번째 편집({op}): {exc}") from None
    log.extend(_hidden_member_notes(document, existed, grew))
    return log


# 클래스 안에 새로 생기면 상자의 어느 칸에 그려지는가: {종류: (칸, 칸의 이름)}
MEMBER_COMPARTMENT = {
    "UMLAttribute": ("AttributeCompartment", "속성"),
    "UMLOperation": ("OperationCompartment", "연산"),
    "UMLEnumerationLiteral": ("EnumerationLiteralCompartment", "리터럴"),
}


def _hidden_member_notes(document, existed: set, grew: dict) -> list[str]:
    """속성이나 연산을 추가한 클래스가, 그 칸을 숨긴 채 이미 그려져 있으면 알린다.

    StarUML 에서 칸을 숨긴 상자(Suppress Attributes/Operations)는 모델에 속성이 생겨도 그리지 않는다.
    알리지 않으면 모델과 그림이 조용히 어긋난다.
    """
    hidden: dict[tuple[str, str], list[str]] = {}
    for view in document.elements():
        if view.guid not in existed or "Model" not in view.refs:
            continue
        for (model, slot) in grew:
            compartment = view.owned.get(slot) if view.refs["Model"].guid == model else None
            if compartment is None or compartment.attrs.get("Visible") != "False":
                continue
            diagram = view
            while diagram is not None and not diagram.type.endswith("Diagram"):
                diagram = diagram.parent
            hidden.setdefault((model, slot), []).append(diagram.name if diagram is not None else "?")
    notes = []
    for (model, slot), diagrams in hidden.items():
        if model not in document.index:
            continue
        shown = ", ".join(f"'{name}'" for name in diagrams[:5]) + (" 등" if len(diagrams) > 5 else "")
        notes.append(f"알림: '{document.index[model].name}' 은(는) {grew[(model, slot)]} 칸을 숨긴 채 그려져 있어, "
                     f"새 {grew[(model, slot)]}은 그 그림에는 보이지 않습니다: {shown}. "
                     f"보이게 하려면 그 다이어그램을 다시 만들거나 StarUML 에서 그 상자의 숨김을 끕니다.")
    return notes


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


def cmd_usecases(args) -> int:
    document = doc_mod.Document.load(args.source)
    print(json.dumps(_load("staruml5_usecase").describe_usecases(document), ensure_ascii=False, indent=1))
    return 0


def cmd_activities(args) -> int:
    document = doc_mod.Document.load(args.source)
    found = _load("staruml5_activity").describe_activities(document)
    print(json.dumps(found, ensure_ascii=False, indent=1))
    return 0


def cmd_statecharts(args) -> int:
    document = doc_mod.Document.load(args.source)
    print(json.dumps(_load("staruml5_state").describe_statecharts(document), ensure_ascii=False, indent=1))
    return 0


def cmd_collaborations(args) -> int:
    document = doc_mod.Document.load(args.source)
    print(json.dumps(_load("staruml5_collab").describe_collaborations(document), ensure_ascii=False, indent=1))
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
    p.add_argument("--title", default="Untitled", help="프로젝트 이름. 모델 탐색기의 맨 위에 보인다")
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

    p = sub.add_parser("usecases", help="파일에 있는 유스케이스 다이어그램을 편집과 같은 형식으로 되읽기")
    p.add_argument("source")
    p.set_defaults(func=cmd_usecases)

    p = sub.add_parser("activities", help="파일에 있는 액티비티 다이어그램을 편집과 같은 형식으로 되읽기")
    p.add_argument("source")
    p.set_defaults(func=cmd_activities)

    p = sub.add_parser("collaborations", help="파일에 있는 협력 다이어그램을 편집과 같은 형식으로 되읽기")
    p.add_argument("source")
    p.set_defaults(func=cmd_collaborations)

    p = sub.add_parser("statecharts", help="파일에 있는 상태 다이어그램을 편집과 같은 형식으로 되읽기")
    p.add_argument("source")
    p.set_defaults(func=cmd_statecharts)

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
