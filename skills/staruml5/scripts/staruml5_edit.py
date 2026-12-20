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

편집 파일(JSON)의 형식과 op 마다 받는 항목은 references/edit-format.md 에 있다(SKILL.md 와 같은 폴더).
op 가 읽지 않는 항목(오타 등)이 있으면 그 편집을 거부한다. 되읽기 결과에만 있는 delete, set, not_read,
class_name 과 "_" 로 시작하는 메모 항목은 받아서 버린다.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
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
        if not isinstance(edit, dict):
            raise DocError(f"{number}번째 편집이 {{...}} 형태가 아닙니다 (받은 것: {type(edit).__name__}).")
        edit = _track(edit)
        op = edit.get("op")
        try:
            for key in LIST_KEYS:
                if key in edit and edit[key] is not None and not isinstance(edit[key], list) \
                        and not (key == "relations" and edit[key] is False):
                    raise DocError(f"{key} 는 목록([...])이어야 합니다 (받은 것: {type(edit[key]).__name__} "
                                   f"{json.dumps(edit[key], ensure_ascii=False)[:40]}).")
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
                log.extend(_cut_notes(document, getattr(document, "last_delete_cut", [])))
            elif op in ("sequence", "sequence_role"):
                owner = resolve(edit["in"])
                made = _load("staruml5_seq").build_sequence(
                    document, owner, edit["name"], edit.get("objects") or [],
                    edit.get("messages") or [], edit.get("fragments"), resolve=resolve,
                    roles=bool(edit.get("roles")) or op == "sequence_role",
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
            unused = _unused(edit)
            if unused:
                raise DocError("쓰이지 않은 항목이 있습니다: " + ", ".join(unused[:8])
                               + ". 이름이 틀렸거나(예: attrs 를 attr 로) 이 op 가 받지 않는 항목입니다. "
                               "references/edit-format.md 에서 이 op 의 항목을 확인합니다.")
        except KeyError as exc:
            raise DocError(f"{number}번째 편집에 {exc} 항목이 없습니다.") from None
        except DocError as exc:
            raise DocError(f"{number}번째 편집({op}): {exc}") from None
    log.extend(_hidden_member_notes(document, existed, grew))
    return log


class _Seen(dict):
    """편집 항목 중 도구가 실제로 읽은 키를 기록하는 dict. 오타 난 키가 조용히 무시되지 않게 한다."""

    def __init__(self, *args):
        super().__init__(*args)
        self.read: set = set()

    def get(self, key, default=None):
        self.read.add(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.read.add(key)
        return super().__getitem__(key)

    def __contains__(self, key):
        self.read.add(key)
        return super().__contains__(key)


# 목록이어야 하는 항목. 문자열 하나를 주면 글자 하나씩 도는 엉뚱한 오류가 나므로 먼저 막는다.
LIST_KEYS = ("elements", "rows", "relations", "objects", "messages", "fragments", "nodes", "flows", "lanes",
             "states", "transitions", "links", "parts", "ports", "connectors", "columns", "right")
FREE_FORM = {"attrs", "refs"}            # 속성 이름을 사용자가 정하는 칸. 안의 키는 검사하지 않는다.
# 되읽기 결과에만 있는 키. 되읽은 것을 그대로 넘겨도 되게 받아서 버린다. "_" 로 시작하는 키는 메모로 본다.
READBACK_ONLY = {"class_name", "not_read", "delete", "set"}


def _track(value, key=None):
    if key in FREE_FORM:
        return value
    if isinstance(value, dict):
        return _Seen({k: _track(v, k) for k, v in value.items()})
    if isinstance(value, list):
        return [_track(v, key) for v in value]
    return value


def _unused(value, path: str = "") -> list[str]:
    found = []
    if isinstance(value, _Seen):
        for key, item in dict.items(value):
            where = f"{path}.{key}" if path else str(key)
            if key in READBACK_ONLY or key in FREE_FORM or str(key).startswith("_"):
                continue
            if key not in value.read:
                found.append(where)
            else:
                found += _unused(item, where)
    elif isinstance(value, list):
        for number, item in enumerate(value, 1):
            found += _unused(item, f"{path}[{number}]")
    return found


def _cut_notes(document, cut: list) -> list[str]:
    """지운 요소를 가리키던 참조가 끊긴 요소(남아 있는 것)와, 그것이 그려진 다이어그램을 알린다.

    예: 클래스를 지우면 시퀀스와 협력의 객체는 클래스를 잃어 이름 없는 상자가 되고, 그 클래스의 연산을
    부르던 메시지는 연산 연결을 잃는다. 알리지 않으면 그림이 깨진 것을 모른 채 끝난다.
    """
    if not cut:
        return []
    kinds: dict[str, int] = {}
    diagrams: set[str] = set()
    for element, name in cut:
        key = f"{element.type.removeprefix('UML')}의 {name}"
        kinds[key] = kinds.get(key, 0) + 1
        for holder in (element, element.parent):
            for ref in (holder.cols.get("Views", []) if holder is not None else []):
                view = document.index.get(ref.guid)
                while view is not None and not view.type.endswith("Diagram"):
                    view = view.parent
                if view is not None:
                    diagrams.add(view.name)
    listed = ", ".join(f"{k} {n}개" for k, n in sorted(kinds.items()))
    notes = [f"  알림: 지운 요소를 가리키던 참조가 끊겼습니다: {listed}."]
    if diagrams:
        notes.append("  이 다이어그램에서 이름 없는 상자나 연산이 끊긴 메시지로 보입니다: "
                     + ", ".join(f"'{d}'" for d in sorted(diagrams))
                     + ". 다시 그리거나 다른 요소를 가리키게 고칩니다.")
    return notes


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
    if isinstance(data, dict) and "edits" not in data:
        if "op" not in data:
            raise DocError('편집 파일은 {"edits": [...]} 이나 편집의 목록 [...] 이어야 합니다.')
        data = [data]                       # 편집 하나만 쓴 파일도 받는다
    edits = data["edits"] if isinstance(data, dict) else data
    if not isinstance(edits, list):
        raise DocError('"edits" 는 편집의 목록 [...] 이어야 합니다.')

    document = doc_mod.Document.load(source)
    before = sum(1 for _ in document.elements())
    old_diagrams = {e.guid for e in document.elements() if e.type.endswith("Diagram")}
    log = apply_edits(document, edits)
    # 임시 파일에 쓰고 검사를 통과하면 그때 결과 이름으로 바꾼다. --force 로 덮어쓸 때 검사에 실패해도
    # 원래 있던 결과 파일은 그대로 남는다.
    staged = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    document.save(staged, overwrite=True)
    try:
        errors = validate_file(staged)
        # 다시 읽어서 한 번 더 썼을 때 같은 내용이 나오는지도 본다.
        again = doc_mod.Document.load(staged)
        if (again.bom + again.to_text().encode("utf-8")) != staged.read_bytes():
            errors.append("다시 읽어 쓴 결과가 저장한 내용과 다름")
        if not errors:
            os.replace(staged, target)
    finally:
        if staged.exists():
            staged.unlink()
    if errors:
        print(f"실패: 형식 검사에서 문제 {len(errors)}건. 결과 파일을 쓰지 않았습니다"
              + (" (원래 있던 결과 파일은 그대로입니다)." if target.exists() else "."))
        for error in errors[:20]:
            print("  ", error)
        return 1

    for line in log:
        print(line)
    after = sum(1 for _ in document.elements())
    print(f"완료: 편집 {len(edits)}건, 요소 {before}개 → {after}개, 형식 검사 통과")
    print(f"결과 파일: {target.resolve()}")
    for line in _capture_hint(document, edits, old_diagrams, target.resolve()):
        print(line)
    return 0


DRAW_OPS = {"sequence", "sequence_role", "usecase_diagram", "activity", "statechart", "collaboration",
            "collaboration_role", "composite_structure"} | set(BOX_DIAGRAMS)


def _capture_hint(document, edits: list, old_diagrams: set, target: Path) -> list[str]:
    """그림을 그린 편집이 있으면 캡처 명령과 다음 할 일을 알려 준다.

    LLM 이 캡처를 건너뛰거나 PNG 를 사용자에게 넘기지 않는 일이 있어서, 문서가 아니라 도구 출력에 둔다.
    고를 다이어그램은 guid 로 준다. 이름은 한글일 때 명령줄에서 깨질 수 있지만 guid 는 ASCII 다."""
    names = {e.get("name") for e in edits if isinstance(e, dict) and e.get("op") in DRAW_OPS}
    if not names:
        return []
    drawn = [e for e in document.elements() if e.type.endswith("Diagram")
             and (e.guid not in old_diagrams or e.name in names)]
    if not drawn:
        return []
    shots = target.with_name(target.stem + "_shots")
    script = HERE / "capture_diagrams.ps1"
    guids = ",".join(e.guid for e in drawn)
    listed = ", ".join(f"'{e.name}'" for e in drawn)
    return [
        f"다음 단계: 그린 다이어그램 {len(drawn)}개({listed})를 캡처해 겹침을 확인하고, PNG 를 사용자에게 넘긴다. "
        "캡처를 못 하면 이유와 아래 명령을 사용자에게 알린다.",
        f'  캡처 명령: powershell -NoProfile -ExecutionPolicy Bypass -File "{script}" "{target}" '
        f'-OutDir "{shots}" -Guid "{guids}" -Check',
    ]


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
    staged = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    document.save(staged, overwrite=True)
    try:
        errors = validate_file(staged)
        if not errors:
            os.replace(staged, target)
    finally:
        if staged.exists():
            staged.unlink()
    if errors:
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
