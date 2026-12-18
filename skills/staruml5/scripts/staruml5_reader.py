#!/usr/bin/env python3
"""구세대 StarUML 5.0 프로젝트 파일(.uml)을 LLM이 읽기 좋은 텍스트로 바꾼다.

읽기 전용이다. 원본 파일은 건드리지 않고, StarUML 설치도 필요 없다.
Python 기본 라이브러리만 쓴다.

사용법:
    python staruml5_reader.py 모델.uml                  # Markdown 개요
    python staruml5_reader.py 모델.uml --format mermaid # 클래스 구조를 Mermaid로
    python staruml5_reader.py 모델.uml -o 결과.md
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

NS = "{http://www.staruml.com}"


def local(tag: str) -> str:
    """네임스페이스를 뗀 태그 이름.

    오픈소스로 바뀌기 전에 저장된 파일은 네임스페이스 주소가 다르다
    (plasticsoftware.com). StarUML 5.0 도 태그 이름만 보고 읽으므로 똑같이 한다.
    """
    return tag.rsplit("}", 1)[-1]


def child_named(elem, name: str):
    return next((c for c in elem if local(c.tag) == name), None)
INDEXED = re.compile(r"^(.*)\[(\d+)\]$")
XML_DECL_BYTES = re.compile(rb"\s*<\?xml\b[^>]*\?>")
XML_DECL_TEXT = re.compile(r"\s*<\?xml\b[^>]*\?>")
ENCODING_IN_DECL = re.compile(rb"encoding\s*=\s*[\"']([A-Za-z0-9._-]+)[\"']")

VISIBILITY = {"vkPublic": "+", "vkProtected": "#", "vkPrivate": "-", "vkPackage": "~"}


class ReaderError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 읽기 실패."""


@dataclass(eq=False)
class Node:
    guid: str
    type: str
    slot: str
    parent: "Node | None"
    attrs: dict[str, str] = field(default_factory=dict)
    refs: dict[str, str] = field(default_factory=dict)
    children: list["Node"] = field(default_factory=list)

    @property
    def name(self) -> str:
        return clean(self.attrs.get("Name", ""))

    @property
    def kind(self) -> str:
        return self.type[3:] if self.type.startswith("UML") else self.type

    @property
    def is_view(self) -> bool:
        # 화면 배치 정보다. 모델 내용이 아니라서 출력에서 뺀다.
        return self.type.endswith("View")

    @property
    def is_diagram(self) -> bool:
        return self.type.endswith("Diagram")


@dataclass
class Project:
    roots: list[Node]
    nodes: list[Node]
    index: dict[str, Node]
    subunits: list[str]
    warnings: list[str]


def clean(value: str) -> str:
    return " ".join((value or "").split())


# ---------------------------------------------------------------- 읽기

def load_text(path: Path, warnings: list[str]) -> str:
    """파일을 직접 디코딩한다.

    XML 파서(expat)는 CP949 같은 다중 바이트 인코딩을 읽지 못한다.
    그래서 선언된 인코딩으로 먼저 문자열로 바꾼 뒤 파서에 넘긴다.
    """
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        encoding, raw = "utf-8", raw[3:]
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    else:
        encoding = "utf-8"
        decl = XML_DECL_BYTES.match(raw)
        found = ENCODING_IN_DECL.search(decl.group(0)) if decl else None
        if found:
            encoding = found.group(1).decode("ascii")

    for candidate in (encoding, "cp949"):
        try:
            text = raw.decode(candidate)
        except (LookupError, UnicodeDecodeError):
            continue
        if candidate != encoding:
            warnings.append(
                f"선언된 인코딩({encoding})으로 읽지 못해 {candidate}로 읽었습니다."
            )
        break
    else:
        text = raw.decode("utf-8", errors="replace")
        warnings.append("인코딩을 알 수 없어 일부 글자가 깨졌을 수 있습니다.")

    return XML_DECL_TEXT.sub("", text, count=1)


def parse_project(path: str | Path) -> Project:
    path = Path(path)
    warnings: list[str] = []
    try:
        text = load_text(path, warnings)
    except OSError as exc:
        raise ReaderError(f"파일을 열 수 없습니다: {exc}") from exc

    # 외부에서 받은 파일일 수 있으므로 엔티티 확장 공격의 통로인 DTD를 거부한다.
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ReaderError("DTD가 들어 있는 파일은 읽지 않습니다.")

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ReaderError(f"XML로 읽을 수 없습니다: {exc}") from exc

    body = child_named(root, "BODY")
    if body is None:
        raise ReaderError(
            "StarUML 5.0 형식이 아닙니다(XPD:BODY 없음). "
            "현행 StarUML의 .mdj 파일은 이 도구의 대상이 아닙니다."
        )

    project = Project(roots=[], nodes=[], index={}, subunits=[], warnings=warnings)
    header = child_named(root, "HEADER")
    subunits = child_named(header, "SUBUNITS") if header is not None else None
    if subunits is not None:
        project.subunits = [clean(e.text) for e in subunits.iter() if clean(e.text or "")]

    for elem in body:
        if local(elem.tag) == "OBJ":
            project.roots.append(_build(elem, None, project))
    return project


def _build(elem: ET.Element, parent: Node | None, project: Project) -> Node:
    node = Node(
        guid=elem.get("guid", ""),
        type=elem.get("type", ""),
        slot=elem.get("name", ""),
        parent=parent,
    )
    project.nodes.append(node)
    if node.guid:
        project.index[node.guid] = node
    for child in elem:
        tag = local(child.tag)
        if tag == "ATTR":
            name = child.get("name", "")
            # "#OwnedElements" 같은 항목은 개수일 뿐이라 버린다.
            if not name.startswith("#"):
                node.attrs[name] = child.text or ""
        elif tag == "REF":
            node.refs[child.get("name", "")] = (child.text or "").strip()
        elif tag == "OBJ":
            node.children.append(_build(child, node, project))
    return node


# ---------------------------------------------------------------- 이름과 참조

def qualified_name(node: Node) -> str:
    parts = []
    cur: Node | None = node
    while cur is not None and cur.type != "UMLProject":
        if cur.name:
            parts.append(cur.name)
        cur = cur.parent
    return "::".join(reversed(parts))


def ref_label(target: Node, index: dict[str, Node] | None = None) -> str:
    if target.name:
        return f"`{qualified_name(target)}`"
    # 시퀀스 다이어그램의 객체는 이름 없이 클래스만 지정된 경우가 많다.
    # 그럴 때는 UML 표기대로 ":클래스" 로 부른다.
    for ref_name in ("Classifier", "Participant", "Base"):
        classifier = (index or {}).get(target.refs.get(ref_name, ""))
        if classifier is not None and classifier.name:
            return f"`:{classifier.name}` ({target.kind})"
    owner = qualified_name(target.parent) if target.parent else ""
    return f"(이름 없는 {target.kind}" + (f", `{owner}` 안)" if owner else ")")


def forward_refs(node: Node, index: dict[str, Node]) -> list[tuple[str, Node | None]]:
    """의미 있는 참조만 고른다.

    파일에는 같은 관계가 양쪽에 중복 저장된다. 예를 들어 상속은
    Generalization.Child 가 클래스를 가리키고, 클래스의 Generalizations[0] 이
    다시 그 Generalization 을 가리킨다. 뒤쪽(목록 형태의 역참조)을 숨긴다.
    """
    result: list[tuple[str, Node | None]] = []
    for ref_name, guid in node.refs.items():
        if not guid or ref_name.startswith("Views["):
            continue
        target = index.get(guid)
        if target is None:
            result.append((ref_name, None))
            continue
        if target.is_view or target is node.parent:
            continue
        if INDEXED.match(ref_name) and node.guid in target.refs.values():
            continue
        result.append((ref_name, target))
    return result


# ---------------------------------------------------------------- Markdown

def _type_text(node: Node, index: dict[str, Node], used_attrs: set, used_refs: set) -> str:
    expr = clean(node.attrs.get("TypeExpression", ""))
    target = index.get(node.refs.get("Type_", ""))
    used_attrs.add("TypeExpression")
    if target is not None:
        used_refs.add("Type_")
    return expr or (target.name if target is not None else "")


def _visibility(node: Node, used_attrs: set) -> str:
    used_attrs.add("Visibility")
    return VISIBILITY.get(node.attrs.get("Visibility", ""), "")


def _typed_signature(node: Node, index: dict[str, Node], used_attrs: set, used_refs: set) -> str:
    text = _visibility(node, used_attrs) + node.name
    type_text = _type_text(node, index, used_attrs, used_refs)
    if type_text:
        text += f": {type_text}"
    return text


def _operation_signature(node: Node, index: dict[str, Node], used_attrs: set) -> str:
    params, returns = [], ""
    for child in node.children:
        if child.type != "UMLParameter":
            continue
        scratch_a: set = set()
        scratch_r: set = set()
        if child.attrs.get("DirectionKind") == "pdkReturn":
            returns = _type_text(child, index, scratch_a, scratch_r)
        else:
            params.append(_typed_signature(child, index, scratch_a, scratch_r))
    text = f"{_visibility(node, used_attrs)}{node.name}({', '.join(params)})"
    return text + (f": {returns}" if returns else "")


def _describe(node: Node, index: dict[str, Node]) -> tuple[str, bool]:
    """한 요소를 한 줄로 만든다. 두 번째 값은 덧붙일 정보가 있었는지 여부."""
    used_attrs = {"Name", "StereotypeProfile", "StereotypeName", "Documentation"}
    used_refs: set = set()

    if node.type in ("UMLAttribute", "UMLParameter"):
        text = _typed_signature(node, index, used_attrs, used_refs)
        if node.type == "UMLParameter":
            used_attrs.add("DirectionKind")
    elif node.type == "UMLOperation":
        text = _operation_signature(node, index, used_attrs)
    else:
        text = node.name

    head = f"{node.kind} `{text}`" if text else node.kind
    stereotype = clean(node.attrs.get("StereotypeName", ""))
    if stereotype:
        head += f" «{stereotype}»"

    # 특별히 다루지 않은 속성과 참조도 그대로 내보낸다. 조용히 버리지 않기 위해서다.
    extras = [
        f"{key}={clean(value)}"
        for key, value in node.attrs.items()
        if key not in used_attrs and clean(value)
    ]
    for ref_name, target in forward_refs(node, index):
        if ref_name in used_refs:
            continue
        label = ref_label(target, index) if target is not None else "(이 파일에 없는 요소)"
        extras.append(f"{ref_name} → {label}")

    doc = clean(node.attrs.get("Documentation", ""))
    line = head
    if extras:
        line += f" ({', '.join(extras)})"
    if doc:
        line += f": {doc}"
    return line, bool(extras or doc)


def has_view(node: Node) -> bool:
    return any(name.startswith("Views[") for name in node.refs)


def off_diagram_guids(project: Project) -> set[str]:
    """모델에는 있지만 어느 다이어그램에도 그려지지 않은 요소.

    StarUML 에서 다이어그램의 요소를 지우면 그림에서만 사라지고 모델에는 남는다.
    그런 요소를 사람이 보는 그림과 구분하려고 표시한다. 원래 그림이 없는 종류
    (동작, 컨테이너 등)는 제외하려고, 이 파일에서 한 번이라도 그려진 종류만 따진다.
    """
    drawable = {n.type for n in project.nodes if has_view(n)}
    # 시퀀스 다이어그램에 그려진 객체의 클래스는 그 객체를 통해 그림에 나와 있다.
    drawn_as_object = {n.refs.get("Classifier") for n in project.nodes if n.type == "UMLObject" and has_view(n)}
    return {
        n.guid for n in project.nodes
        if n.type in drawable and not has_view(n) and not n.is_view and n.guid not in drawn_as_object
    }


OFF_DIAGRAM_MARK = " [다이어그램에 없음]"


def _render(node: Node, depth: int, out: list[str], index: dict[str, Node],
            off_diagram: frozenset = frozenset()) -> None:
    line, _ = _describe(node, index)
    if node.guid in off_diagram:
        line += OFF_DIAGRAM_MARK
    out.append("  " * depth + "- " + line)
    for child in node.children:
        if child.is_view or child.is_diagram:
            continue
        # 매개변수는 연산 시그니처에 이미 들어 있다. 설명 등 추가 정보가 있을 때만 따로 쓴다.
        if node.type == "UMLOperation" and child.type == "UMLParameter":
            if not (_describe(child, index)[1] or child.children):
                continue
        _render(child, depth + 1, out, index, off_diagram)


def _views_under(node: Node):
    for child in node.children:
        yield child
        yield from _views_under(child)


PACKAGE_TYPES = ("UMLPackage", "UMLModel", "UMLSubsystem", "UMLProject")


def _diagram_line(diagram: Node, index: dict[str, Node]) -> str:
    shown: list[Node] = []
    seen: set[str] = set()
    for view in _views_under(diagram):
        guid = view.refs.get("Model", "")
        target = index.get(guid)
        if target is None or target.is_view or guid in seen:
            continue
        seen.add(guid)
        shown.append(target)

    named = [f"{t.kind} `{t.name}`" for t in shown if t.name]
    unnamed = Counter(t.kind for t in shown if not t.name)
    owner = qualified_name(diagram.parent) if diagram.parent else ""
    # guid 를 함께 적는다. 다이어그램은 패키지와 이름이 같은 경우가 많아 이름 경로로는 가리킬 수 없을 때가 있다.
    line = f"- `{diagram.name or '(이름 없음)'}` ({diagram.kind}"
    line += f", 위치: `{owner}`" if owner else ""
    # 액티비티, 상태, 시퀀스, 협력은 그래프나 묶음 안에 든다. 같은 곳에 새 다이어그램을 만들 때 편집의 "in" 에
    # 그대로 쓸 패키지를 따로 적는다. 위치와 같으면(클래스 다이어그램 등) 적지 않는다.
    package = diagram.parent
    while package is not None and package.type not in PACKAGE_TYPES:
        package = package.parent
    if package is not None and package is not diagram.parent:
        where = qualified_name(package) if package.type != "UMLProject" else ""
        line += f", 패키지: `{where}`" if where else ", 패키지: (최상위)"
    line += f", guid:{diagram.guid}"
    if diagram.type in ("UMLSequenceDiagram", "UMLSequenceRoleDiagram",
                        "UMLCollaborationDiagram", "UMLCollaborationRoleDiagram"):
        # 시퀀스와 협력은 그림만이 아니라 객체와 메시지까지 든 묶음(CollaborationInstanceSet, 역할 기반이면
        # Collaboration)을 지워야 한다. staruml5_edit.py sequences, collaborations 가 "set" 으로 내는 값과 같다.
        holder = diagram.parent
        while holder is not None and holder.type not in ("UMLCollaborationInstanceSet", "UMLCollaboration"):
            holder = holder.parent
        if holder is not None:
            line += f", 지울 때는 guid:{holder.guid}"
    line += ")"
    if named:
        line += ": " + ", ".join(named)
    if unnamed:
        line += " / 이름 없는 요소: " + ", ".join(f"{k} {n}개" for k, n in unnamed.items())
    return line


def to_markdown(project: Project, source_name: str = "") -> str:
    index = project.index
    model_nodes = [n for n in project.nodes if not n.is_view]
    diagrams = [n for n in model_nodes if n.is_diagram]
    elements = [n for n in model_nodes if not n.is_diagram and n.type != "UMLProject"]

    title = next((clean(r.attrs.get("Title", "")) for r in project.roots if r.attrs.get("Title")), "")
    out = [f"# StarUML 5 모델: {title or source_name or '(제목 없음)'}", ""]
    if source_name:
        out.append(f"원본 파일: {source_name}")
    counts = Counter(n.kind for n in elements)
    out.append("요소 수: " + ", ".join(f"{kind} {count}" for kind, count in counts.most_common()))
    out.append(f"다이어그램 수: {len(diagrams)}")
    out.append("화면 배치 정보(좌표, 색, 글꼴)는 뺐습니다. 값이 기본값과 같으면 파일에 저장되지 않습니다. 가시성 기호가 없으면 public 입니다.")

    notes = list(project.warnings)
    if project.subunits:
        notes.append(
            "분리 저장된 유닛 파일이 있습니다. 이 도구는 유닛 파일을 읽지 않으므로 "
            "그 안의 요소는 빠져 있습니다: " + ", ".join(project.subunits)
        )
    missing = sum(
        1 for n in elements for _, target in forward_refs(n, index) if target is None
    )
    if missing:
        notes.append(f"이 파일 안에서 찾지 못한 참조가 {missing}개 있습니다.")
    off_diagram = frozenset(off_diagram_guids(project))
    if off_diagram:
        notes.append(
            f"모델에는 있지만 어느 다이어그램에도 그려지지 않은 요소가 {len(off_diagram)}개 있습니다. "
            f"아래 목록에서{OFF_DIAGRAM_MARK} 로 표시했습니다. 그림에서만 지운 흔적일 수도 있고, "
            "다른 요소가 참조만 하는 정상 요소일 수도 있습니다."
        )
    if notes:
        out += ["", "## 주의"] + [f"- {note}" for note in notes]

    out += ["", "## 다이어그램"]
    out += [_diagram_line(d, index) for d in diagrams] or ["- 없음"]

    out += ["", "## 모델"]
    for root in project.roots:
        tops = [root] if root.type != "UMLProject" else root.children
        for top in tops:
            if not top.is_view and not top.is_diagram:
                _render(top, 0, out, index, off_diagram)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- Mermaid

CLASSIFIER_ANNOTATION = {
    "UMLClass": "",
    "UMLInterface": "<<interface>>",
    "UMLEnumeration": "<<enumeration>>",
}


def to_mermaid(project: Project) -> str:
    """클래스 구조만 Mermaid classDiagram 으로 내보낸다."""
    index = project.index
    ids: dict[str, str] = {}
    taken: set[str] = set()
    lines = ["classDiagram"]

    for node in project.nodes:
        if node.type not in CLASSIFIER_ANNOTATION:
            continue
        # Mermaid 식별자는 ASCII 만 쓰고, 실제 이름은 표시용 라벨로 붙인다.
        base = re.sub(r"[^A-Za-z0-9_]", "_", node.name).strip("_")
        if not base or base[0].isdigit():
            base = f"C_{base}" if base else "Unnamed"
        ident, n = base, 2
        while ident in taken:
            ident, n = f"{base}_{n}", n + 1
        taken.add(ident)
        ids[node.guid] = ident

        label = node.name.replace('"', "'") or "(이름 없음)"
        lines.append(f'  class {ident}["{label}"]')
        if CLASSIFIER_ANNOTATION[node.type]:
            lines.append(f"  {CLASSIFIER_ANNOTATION[node.type]} {ident}")
        for child in node.children:
            if child.type == "UMLAttribute":
                lines.append(f"  {ident} : {_typed_signature(child, index, set(), set())}")
            elif child.type == "UMLOperation":
                lines.append(f"  {ident} : {_operation_signature(child, index, set())}")

    skipped: Counter = Counter()

    def end(node: Node, ref_name: str) -> str | None:
        return ids.get(node.refs.get(ref_name, ""))

    for node in project.nodes:
        if node.type == "UMLGeneralization":
            child, parent = end(node, "Child"), end(node, "Parent")
            arrow = f"  {parent} <|-- {child}" if child and parent else None
        elif node.type == "UMLRealization":
            client, supplier = end(node, "Client"), end(node, "Supplier")
            arrow = f"  {supplier} <|.. {client}" if client and supplier else None
        elif node.type == "UMLDependency":
            client, supplier = end(node, "Client"), end(node, "Supplier")
            arrow = f"  {client} ..> {supplier}" if client and supplier else None
        elif node.type == "UMLAssociation":
            ends = [end(c, "Participant") for c in node.children if c.type == "UMLAssociationEnd"]
            arrow = None
            if len(ends) == 2 and all(ends):
                arrow = f"  {ends[0]} -- {ends[1]}"
                if node.name:
                    arrow += f" : {node.name}"
        else:
            continue
        if arrow:
            lines.append(arrow)
        else:
            skipped[node.kind] += 1

    for kind, count in skipped.items():
        lines.append(f"  %% 그리지 못한 {kind}: {count}개 (양 끝이 클래스가 아니거나 찾지 못함)")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- 명령행

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="구세대 StarUML 5.0 .uml 파일을 읽기 쉬운 텍스트로 바꿉니다(읽기 전용)."
    )
    parser.add_argument("path", help="StarUML 5.0 프로젝트 파일(.uml)")
    parser.add_argument("--format", choices=("md", "mermaid"), default="md")
    parser.add_argument("-o", "--output", help="결과를 저장할 파일. 없으면 화면에 출력")
    args = parser.parse_args(argv)

    try:
        project = parse_project(args.path)
    except ReaderError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2

    if args.format == "mermaid":
        text = to_mermaid(project)
    else:
        text = to_markdown(project, Path(args.path).name)

    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
