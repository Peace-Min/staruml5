#!/usr/bin/env python3
"""StarUML 5.0 파일(.uml, .unt)을 읽어 고치고 다시 쓰는 모듈.

저장 방식은 StarUML 5.0 소스(Core.pas 의 PElement.Store, PXMLObjectWriter)를
그대로 따른다.
  - 요소마다 속성, 단일 참조, 목록 순으로 쓴다. 상위 종류의 항목이 먼저다.
  - 값이 기본값과 같으면 쓰지 않는다. 목록 개수(#이름)도 0 이면 쓰지 않는다.
  - 양방향 관계는 양쪽에 모두 쓴다. 이 모듈이 반대쪽을 자동으로 맞춘다.

고치지 않고 다시 쓰면 원본과 바이트 단위로 같아야 한다. 이것으로 쓰기 규칙을 검증한다.
"""
from __future__ import annotations

import base64
import json
import re
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

INDEXED = re.compile(r"^(.*)\[(\d+)\]$")
PRIMITIVE_XML_TYPE = {"Integer": "integer", "Boolean": "boolean", "Real": "real", "String": "string"}
EXTENDED = ("ExtendedAttributeCount", "ExtendedAttributeKey", "ExtendedAttributeValue")
DEFAULT_METAMODEL = Path(__file__).resolve().parent / "staruml5_metamodel.json"
# 자식이 부모를 가리키는 참조는 파일에 저장된다. 실제 파일 35개에서 예외는 이것 하나였다
# (화면 요소의 OwnerDiagramView 는 한 번도 저장되지 않음).
BACKREFS_NOT_STORED = {("OwnedViews", "OwnerDiagramView")}


class DocError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류."""


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def html_encode(value: str) -> str:
    # Delphi 의 HTMLEncode 와 같은 네 글자만 바꾼다.
    return (value.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def new_guid() -> str:
    # StarUML 은 16바이트 GUID 뒤에 0 두 바이트를 붙여 Base64 24글자로 만든다.
    return base64.b64encode(uuid.uuid4().bytes + b"\x00\x00").decode("ascii")


# ---------------------------------------------------------------- 메타모델

class MetaModel:
    def __init__(self, data: dict):
        self.classes: dict = data["classes"]
        # 소스의 선언은 LabelView 지만 StarUML 이 실제로 만드는 것은 EdgeLabelView 다
        # (실제 파일 5개의 선 571개에서 예외 없음). 선언대로 두면 선의 라벨을 만들 수 없다.
        for reference in self.classes.get("UMLGeneralEdgeView", {}).get("references", []):
            if reference["name"] in ("NameLabel", "StereotypeLabel", "PropertyLabel"):
                reference["type"] = "EdgeLabelView"
        self.enums: dict = data["enumerations"]
        self.containment: dict = data.get("containment", {})
        self._chain: dict[str, list[str]] = {}
        self._slots: dict[str, dict] = {}

    @classmethod
    def load(cls, path: str | Path = DEFAULT_METAMODEL) -> "MetaModel":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def chain(self, class_name: str) -> list[str]:
        """최상위 종류부터 자신까지. 저장 순서가 이 순서를 따른다."""
        if class_name not in self._chain:
            names, cur = [], class_name
            while cur:
                if cur not in self.classes:
                    raise DocError(f"메타모델에 없는 종류입니다: {cur}")
                names.append(cur)
                cur = self.classes[cur]["super"]
            self._chain[class_name] = names[::-1]
        return self._chain[class_name]

    def is_a(self, class_name: str, ancestor: str) -> bool:
        return class_name in self.classes and ancestor in self.chain(class_name)

    def can_contain(self, owner_type: str, child_type: str) -> bool:
        """StarUML 화면에서 owner 아래에 child 를 만들 수 있는지 (소스의 CanContainKind).

        가장 구체적인 종류의 규칙부터 보고, 해당 사항이 없으면 상위 종류의 규칙을 따른다.
        """
        for name in reversed(self.chain(owner_type)):
            rule = self.containment.get(name)
            if rule is None:
                continue
            for branch in rule["rules"]:
                if any(self.is_a(child_type, kind) for kind in branch["kinds"]):
                    return branch["allow"]
            if rule["otherwise"] != "inherit":
                return rule["otherwise"]
        return True

    def depth(self, class_name: str) -> int:
        return len(self.chain(class_name))

    def slots(self, class_name: str) -> dict:
        """저장 순서대로 정리한 속성, 단일 참조, 목록."""
        if class_name not in self._slots:
            merged = {"attributes": {}, "references": {}, "collections": {}}
            for name in self.chain(class_name):
                for kind in merged:
                    for slot in self.classes[name][kind]:
                        merged[kind][slot["name"]] = slot
            self._slots[class_name] = merged
        return self._slots[class_name]

    def slot(self, class_name: str, name: str) -> tuple[str, dict] | None:
        slots = self.slots(class_name)
        for kind in ("attributes", "references", "collections"):
            if name in slots[kind]:
                return kind, slots[kind][name]
        return None


# ---------------------------------------------------------------- 문서 모델

@dataclass(eq=False)
class Ref:
    guid: str
    pathname: str | None = None


@dataclass(eq=False)
class Element:
    guid: str
    type: str
    parent: "Element | None" = None
    slot: str = ""                        # 부모 안에서의 자리 이름 (예: OwnedElements)
    attrs: dict[str, str] = field(default_factory=dict)
    attr_types: dict[str, str] = field(default_factory=dict)   # 메타모델에 없는 속성용
    refs: dict[str, Ref] = field(default_factory=dict)
    owned: dict[str, "Element"] = field(default_factory=dict)
    cols: dict[str, list] = field(default_factory=dict)        # Ref 또는 Element 의 목록
    extended: list[tuple[str, str, str]] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.attrs.get("Name", "")

    def children(self):
        yield from self.owned.values()
        for items in self.cols.values():
            for item in items:
                if isinstance(item, Element):
                    yield item

    def walk(self):
        yield self
        for child in self.children():
            yield from child.walk()

    def __repr__(self) -> str:
        return f"<{self.type} {self.name!r} {self.guid}>"


def carry(entry: dict, element, label: str, attrs=(), slots=(), refs=()) -> list[str]:
    """되읽기 도우미. 설명과 스테레오타입을 entry 에 담고, 담지 못한 것의 이름을 돌려준다.

    되읽은 그림을 지우고 다시 만들면 entry 에 없는 값은 사라진다. 그래서 attrs(되읽기가 따로 담는 속성),
    slots(따로 담거나 다시 만드는 하위 요소), refs(다시 거는 참조) 밖의 것은 모두 "잃을 것"으로 센다.
    StarUML 은 기본값과 다른 속성만 저장하므로, 파일에 적힌 속성은 모두 사람이 정한 값이다.
    """
    if element.attrs.get("Documentation"):
        entry["doc"] = element.attrs["Documentation"]
    if element.attrs.get("StereotypeName") and "stereotype" not in entry:
        entry["stereotype"] = element.attrs["StereotypeName"]
    kept = {"Name", "Documentation", "StereotypeName", *attrs}
    lost = [a for a, v in element.attrs.items() if a not in kept and v != "" and not a.startswith("#")]
    lost += [s for s in element.owned if s not in slots]
    lost += [s for s, items in element.cols.items()
             if s not in slots and any(isinstance(i, Element) for i in items)]
    above, up = set(), element.parent
    while up is not None:                     # 부모를 가리키는 역참조는 다시 만들 때 저절로 생긴다
        above.add(up.guid)
        up = up.parent
    lost += [r for r, target in element.refs.items() if r not in refs and target.guid not in above]
    if element.extended:
        lost.append("확장 속성")
    return [f"{label or element.type}: {what}" for what in lost]


class Document:
    def __init__(self, meta: MetaModel):
        self.meta = meta
        self.head = ""          # <XPD:BODY> 줄까지. 원본 그대로 둔다.
        self.tail = ""          # </XPD:BODY> 부터 끝까지. 원본 그대로 둔다.
        self.newline = "\r\n"
        self.bom = b""
        self.prefix = "XPD"
        self.roots: list[tuple[str, Element]] = []
        self.index: dict[str, Element] = {}
        self.source: Path | None = None

    @classmethod
    def blank(cls, title: str = "Untitled", meta: MetaModel | None = None) -> "Document":
        """빈 프로젝트. StarUML 5.0 이 저장하는 머리와 꼬리를 그대로 쓴다."""
        doc = cls(meta or MetaModel.load())
        nl = doc.newline
        doc.head = nl.join([
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<XPD:PROJECT xmlns:XPD="http://www.staruml.com" version="1">',
            "<XPD:HEADER>", "<XPD:SUBUNITS>", "</XPD:SUBUNITS>",
            "<XPD:PROFILES>", "<XPD:PROFILE>UMLStandard</XPD:PROFILE>", "</XPD:PROFILES>",
            "</XPD:HEADER>", "<XPD:BODY>", "",
        ])
        doc.tail = "</XPD:BODY>" + nl + "</XPD:PROJECT>" + nl
        project = Element(guid=new_guid(), type="UMLProject", parent=None, slot="DocumentElement")
        project.attrs["Title"] = title
        project.attr_types["Title"] = "string"
        doc.index[project.guid] = project
        doc.roots.append(("DocumentElement", project))
        return doc

    # ------------------------------------------------------------ 읽기

    @classmethod
    def load(cls, path: str | Path, meta: MetaModel | None = None) -> "Document":
        doc = cls(meta or MetaModel.load())
        doc.source = Path(path)
        raw = doc.source.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            doc.bom, raw = raw[:3], raw[3:]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DocError(f"UTF-8 파일이 아닙니다: {exc}") from exc
        if "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise DocError("DTD가 들어 있는 파일은 읽지 않습니다.")
        doc.newline = "\r\n" if "\r\n" in text else "\n"

        open_tag = re.search(r"<(\w+):BODY>[ \t]*\r?\n?", text)
        close_tag = re.search(r"</(\w+):BODY>", text)
        if not open_tag or not close_tag:
            raise DocError("StarUML 5.0 형식이 아닙니다(XPD:BODY 없음).")
        doc.prefix = open_tag.group(1)
        doc.head = text[: open_tag.end()]
        doc.tail = text[close_tag.start():]

        try:
            root = ET.fromstring(re.sub(r"^\s*<\?xml\b[^>]*\?>", "", text, count=1))
        except ET.ParseError as exc:
            raise DocError(f"XML로 읽을 수 없습니다: {exc}") from exc
        body = next(c for c in root if local(c.tag) == "BODY")
        for elem in body:
            if local(elem.tag) == "OBJ":
                doc.roots.append((elem.get("name", ""), doc._read(elem, None, elem.get("name", ""))))
        return doc

    def _read(self, elem: ET.Element, parent: Element | None, slot: str) -> Element:
        node = Element(guid=elem.get("guid", ""), type=elem.get("type", ""), parent=parent, slot=slot)
        if node.guid in self.index:
            raise DocError(f"guid 가 중복됩니다: {node.guid}")
        self.index[node.guid] = node
        for child in elem:
            tag, name = local(child.tag), child.get("name", "")
            base = INDEXED.match(name)
            if tag == "ATTR":
                if name.startswith("#"):
                    continue                      # 개수는 쓸 때 다시 센다.
                if name == EXTENDED[0] or (base and base.group(1) in EXTENDED):
                    node.extended.append((name, child.get("type", ""), child.text or ""))
                    continue
                node.attrs[name] = child.text or ""
                node.attr_types[name] = child.get("type", "")
            elif tag == "REF":
                ref = Ref((child.text or "").strip(), child.get("pathname"))
                if base:
                    node.cols.setdefault(base.group(1), []).append(ref)
                else:
                    node.refs[name] = ref
            elif tag == "OBJ":
                if base:
                    owned = self._read(child, node, base.group(1))
                    node.cols.setdefault(base.group(1), []).append(owned)
                else:
                    node.owned[name] = self._read(child, node, name)
        return node

    # ------------------------------------------------------------ 쓰기

    def to_text(self) -> str:
        lines: list[str] = []
        for key, element in self.roots:
            self._write(element, key, lines)
        nl = self.newline
        body = "".join(line + nl for line in lines)
        return self.head + body + self.tail

    def save(self, path: str | Path, overwrite: bool = False) -> Path:
        path = Path(path)
        if path.exists() and not overwrite:
            raise DocError(f"이미 있는 파일은 덮어쓰지 않습니다: {path}")
        path.write_bytes(self.bom + self.to_text().encode("utf-8"))
        return path

    def _text(self, value: str) -> str:
        return html_encode(value).replace("\r\n", "\n").replace("\n", self.newline)

    def _write(self, el: Element, key: str, lines: list[str]) -> None:
        p = self.prefix
        lines.append(f'<{p}:OBJ name="{key}" type="{el.type}" guid="{el.guid}">')
        known = el.type in self.meta.classes
        slots = self.meta.slots(el.type) if known else {"attributes": {}, "references": {}, "collections": {}}

        def attr(name: str, xml_type: str, value: str) -> None:
            lines.append(f'<{p}:ATTR name="{name}" type="{xml_type}">{self._text(value)}</{p}:ATTR>')

        def ref(name: str, item: Ref) -> None:
            path = f' pathname="{html_encode(item.pathname)}"' if item.pathname is not None else ""
            lines.append(f'<{p}:REF name="{name}"{path}>{item.guid}</{p}:REF>')

        for name, slot in slots["attributes"].items():
            if name in el.attrs:
                attr(name, PRIMITIVE_XML_TYPE.get(slot["type"], slot["type"]), el.attrs[name])
        for name in el.attrs:                      # 메타모델에 없는 속성은 읽은 그대로 둔다.
            if name not in slots["attributes"]:
                attr(name, el.attr_types.get(name, "string"), el.attrs[name])

        for name in slots["references"]:
            if name in el.owned:
                self._write(el.owned[name], name, lines)
            elif name in el.refs:
                ref(name, el.refs[name])
        for name, item in el.refs.items():
            if name not in slots["references"]:
                ref(name, item)
        for name, item in el.owned.items():
            if name not in slots["references"]:
                self._write(item, name, lines)

        ordered = list(slots["collections"]) + [n for n in el.cols if n not in slots["collections"]]
        for name in ordered:
            items = el.cols.get(name)
            if not items:
                continue
            attr("#" + name, "integer", str(len(items)))
            for i, item in enumerate(items):
                if isinstance(item, Element):
                    self._write(item, f"{name}[{i}]", lines)
                else:
                    ref(f"{name}[{i}]", item)

        for name, xml_type, value in el.extended:
            attr(name, xml_type, value)
        lines.append(f"</{p}:OBJ>")

    # ------------------------------------------------------------ 찾기

    def elements(self):
        for _, root in self.roots:
            yield from root.walk()

    def qualified_name(self, el: Element) -> str:
        parts, cur = [], el
        while cur is not None and cur.type != "UMLProject":
            if cur.name:
                parts.append(cur.name)
            cur = cur.parent
        return "::".join(reversed(parts))

    def find(self, spec: "str | Element", exact: bool = False) -> Element:
        """guid:XXXX 또는 '패키지::클래스' 같은 경로로 요소를 찾는다.

        exact 는 지울 대상을 찾을 때 쓴다. 같은 경로에 모델 요소와 다이어그램이 함께 있으면
        모델 요소를 고르지 않고 거부한다. 다이어그램을 지우려다 같은 이름의 패키지를 지우는 일을 막는다.
        """
        if isinstance(spec, Element):
            return spec
        if spec.startswith("guid:"):
            if spec[5:] not in self.index:
                raise DocError(f"그런 guid 가 없습니다: {spec[5:]}")
            return self.index[spec[5:]]
        if spec in ("", "/"):
            return self.roots[0][1]
        current = [root for _, root in self.roots]
        # 최상위 요소(UMLProject)는 경로에 쓰지 않으므로 그 아래에서 찾기 시작한다.
        candidates = [c for root in current for c in root.children()] or current
        found: list[Element] = []
        for i, part in enumerate(spec.split("::")):
            found = [c for c in candidates if c.name == part]
            # 다이어그램은 자신이 그리는 패키지나 유스케이스와 이름이 같은 경우가 많다.
            # 이름 경로는 모델 요소를 먼저 가리키고, 다이어그램은 다른 후보가 없을 때만 고른다.
            elements_only = [c for c in found if not c.type.endswith("Diagram")]
            last = i == spec.count("::")
            if exact and last and elements_only and len(elements_only) < len(found):
                listed = ", ".join(f"guid:{f.guid} ({f.type})" for f in found[:6])
                raise DocError(f"'{spec}' 경로에 모델 요소와 다이어그램이 함께 있습니다. "
                               f"어느 것인지 guid 로 지정하세요: {listed}")
            found = elements_only or found
            if not found:
                raise DocError(f"경로를 찾을 수 없습니다: {spec} ('{part}' 없음)")
            candidates = [c for f in found for c in f.children()]
        if len(found) > 1:
            listed = ", ".join(f"guid:{f.guid} ({f.type})" for f in found[:6])
            raise DocError(f"같은 경로의 요소가 {len(found)}개입니다. guid 로 지정하세요: {listed}")
        return found[0]

    # ------------------------------------------------------------ 고치기

    def _slot(self, el: Element, name: str, kinds: tuple[str, ...]) -> dict:
        found = self.meta.slot(el.type, name)
        if found is None or found[0] not in kinds:
            raise DocError(f"{el.type} 에는 '{name}' 이(가) 없습니다.")
        if found[1]["derived"]:
            raise DocError(f"{el.type}.{name} 은 계산되는 값이라 저장하지 않습니다.")
        return found[1]

    def set_attr(self, el: Element, name: str, value) -> None:
        slot = self._slot(el, name, ("attributes",))
        if isinstance(value, bool):
            value = "True" if value else "False"
        value = str(value)
        kind = slot["type"]
        if kind in self.meta.enums and value not in self.meta.enums[kind]:
            raise DocError(f"{el.type}.{name} 에 쓸 수 있는 값: {', '.join(self.meta.enums[kind])}")
        if kind == "Boolean" and value not in ("True", "False"):
            raise DocError(f"{el.type}.{name} 은 True 또는 False 여야 합니다.")
        if kind == "Integer":
            try:
                int(value)
            except ValueError:
                raise DocError(f"{el.type}.{name} 은 정수여야 합니다.") from None
        if value == self._default(slot):
            el.attrs.pop(name, None)             # 기본값은 저장하지 않는다.
        else:
            el.attrs[name] = value

    @staticmethod
    def _default(slot: dict) -> str:
        if slot["default"]:
            return slot["default"]
        return {"Integer": "0", "Boolean": "False", "Real": "0"}.get(slot["type"], "")

    def _other_side(self, el: Element, slot: dict, target: Element) -> tuple[str, dict] | None:
        if not slot["otherSide"]:
            return None
        found = self.meta.slot(target.type, slot["otherSide"])
        if found is None or found[1]["derived"] or found[1]["composite"]:
            return None
        return found

    def _link_back(self, el: Element, slot: dict, target: Element) -> None:
        other = self._other_side(el, slot, target)
        if other is None:
            return
        kind, o_slot = other
        if kind == "collections":
            items = target.cols.setdefault(o_slot["name"], [])
            if not any(isinstance(i, Ref) and i.guid == el.guid for i in items):
                items.append(Ref(el.guid))
        else:
            target.refs[o_slot["name"]] = Ref(el.guid)

    def _unlink_back(self, el: Element, slot: dict, target: Element) -> None:
        other = self._other_side(el, slot, target)
        if other is None:
            return
        kind, o_slot = other
        if kind == "collections":
            items = target.cols.get(o_slot["name"], [])
            items[:] = [i for i in items if not (isinstance(i, Ref) and i.guid == el.guid)]
        elif target.refs.get(o_slot["name"]) and target.refs[o_slot["name"]].guid == el.guid:
            del target.refs[o_slot["name"]]

    def _check_type(self, el: Element, slot: dict, target: Element) -> None:
        if not isinstance(target, Element):
            raise DocError(f"{el.type}.{slot['name']} 에는 요소를 지정해야 합니다.")
        if slot["type"] not in self.meta.classes:
            return      # 소스의 선언이 없는 종류를 가리키는 자리 (EdgeLabelView.HostEdge 의 "PEdgeView").
        if not self.meta.is_a(target.type, slot["type"]):
            raise DocError(
                f"{el.type}.{slot['name']} 에는 {slot['type']} 종류만 올 수 있습니다 "
                f"(받은 것: {target.type})."
            )

    def set_ref(self, el: Element, name: str, target: "Element | None") -> None:
        """단일 참조를 바꾼다. 반대쪽도 함께 맞춘다."""
        slot = self._slot(el, name, ("references",))
        if slot["composite"]:
            raise DocError(f"{el.type}.{name} 은 소유 관계입니다. create 로 만드세요.")
        old = el.refs.pop(name, None)
        if old is not None and old.guid in self.index:
            self._unlink_back(el, slot, self.index[old.guid])
        if target is not None:
            self._check_type(el, slot, target)
            el.refs[name] = Ref(target.guid)
            self._link_back(el, slot, target)

    def add_ref(self, el: Element, name: str, target: Element) -> None:
        """참조 목록에 하나 더한다. 반대쪽도 함께 맞춘다."""
        slot = self._slot(el, name, ("collections",))
        if slot["composite"]:
            raise DocError(f"{el.type}.{name} 은 소유 관계입니다. create 로 만드세요.")
        self._check_type(el, slot, target)
        items = el.cols.setdefault(name, [])
        if not any(isinstance(i, Ref) and i.guid == target.guid for i in items):
            items.append(Ref(target.guid))
        self._link_back(el, slot, target)

    def owning_slot(self, owner: Element, type_name: str, where: str | None = None) -> tuple[str, dict]:
        """owner 가 type_name 요소를 담을 자리를 고른다."""
        slots = self.meta.slots(owner.type)
        if where:
            found = self.meta.slot(owner.type, where)
            if found is None or not found[1].get("composite"):
                raise DocError(f"{owner.type}.{where} 은 요소를 담는 자리가 아닙니다.")
            if not self.meta.is_a(type_name, found[1]["type"]):
                raise DocError(f"{owner.type}.{where} 에는 {found[1]['type']} 종류만 담을 수 있습니다.")
            return found
        options = [
            (kind, slot)
            for kind in ("collections", "references")
            for slot in slots[kind].values()
            if slot["composite"] and not slot["derived"] and self.meta.is_a(type_name, slot["type"])
        ]
        if not options:
            raise DocError(f"{owner.type} 안에는 {type_name} 을(를) 만들 수 없습니다.")
        # 가장 구체적인 자리를 고른다. 예: 속성은 OwnedElements 가 아니라 Attributes 에 들어간다.
        best = max(self.meta.depth(slot["type"]) for _, slot in options)
        top = [o for o in options if self.meta.depth(o[1]["type"]) == best]
        if len(top) > 1:
            names = ", ".join(slot["name"] for _, slot in top)
            raise DocError(f"{type_name} 이 들어갈 자리가 여럿입니다. where 로 고르세요: {names}")
        return top[0]

    def create(self, type_name: str, owner: Element, where: str | None = None,
               attrs: dict | None = None, refs: dict | None = None, force: bool = False) -> Element:
        """owner 아래에 새 요소를 만든다.

        StarUML 화면에서 만들 수 없는 조합은 거부한다. 파일 형식으로는 가능하지만
        StarUML 이 다루기 어색한 모델이 되기 때문이다. force 로 끌 수 있다.
        """
        if type_name not in self.meta.classes:
            raise DocError(f"메타모델에 없는 종류입니다: {type_name}")
        kind, slot = self.owning_slot(owner, type_name, where)
        is_screen_part = type_name.endswith(("View", "Diagram")) or owner.type.endswith(("View", "Diagram"))
        if not force and not is_screen_part and not self.meta.can_contain(owner.type, type_name):
            raise DocError(
                f"StarUML 규칙상 {owner.type} 안에는 {type_name} 을(를) 만들 수 없습니다 "
                '(그래도 만들려면 "force": true).'
            )
        guid = new_guid()
        while guid in self.index:
            guid = new_guid()
        el = Element(guid=guid, type=type_name, parent=owner, slot=slot["name"])
        if kind == "collections":
            owner.cols.setdefault(slot["name"], []).append(el)
        else:
            if slot["name"] in owner.owned:
                raise DocError(f"{owner.type}.{slot['name']} 자리는 이미 차 있습니다.")
            owner.owned[slot["name"]] = el
        self.index[guid] = el
        # 자식에서 부모를 가리키는 참조 (예: Namespace, Owner) 도 파일에 저장된다.
        if slot["otherSide"] and (slot["name"], slot["otherSide"]) not in BACKREFS_NOT_STORED:
            back = self.meta.slot(type_name, slot["otherSide"])
            if back and back[0] == "references" and not back[1]["derived"]:
                el.refs[slot["otherSide"]] = Ref(owner.guid)
        try:
            for name, value in (attrs or {}).items():
                self.set_attr(el, name, value)
            for name, target in (refs or {}).items():
                found = self.meta.slot(type_name, name)
                if found and found[0] == "collections":
                    for one in target if isinstance(target, (list, tuple)) else [target]:
                        self.add_ref(el, name, one)
                else:
                    self.set_ref(el, name, target)
        except DocError:
            self.delete(el)          # 반쯤 만들어진 요소를 남기지 않는다.
            raise
        return el

    # 한쪽 끝을 잃으면 뜻이 없어지는 요소: {종류: 끝을 가리키는 참조}. StarUML 도 함께 지운다.
    _ENDS = {
        "UMLGeneralization": ("Child", "Parent"), "UMLDependency": ("Client", "Supplier"),
        "UMLInclude": ("Base", "Addition"), "UMLExtend": ("Base", "Extension"),
        "UMLMessage": ("Sender", "Receiver"), "UMLStimulus": ("Sender", "Receiver"),
        "UMLTransition": ("Source", "Target"),
        "View": ("Model",), "EdgeView": ("Head", "Tail"),
    }

    def _orphaned_by(self, doomed: set[str]) -> list[Element]:
        """doomed 가 사라지면 끝을 잃는 관계와, 가리킬 모델을 잃는 그림 요소."""
        found = []
        for other in self.elements():
            if other.guid in doomed or other.parent is None:
                continue
            lost = lambda names: any(n in other.refs and other.refs[n].guid in doomed for n in names)
            if other.type == "UMLAssociationEnd":
                if lost(("Participant",)) and other.parent.guid not in doomed:
                    found.append(other.parent)           # 끝 하나를 잃은 연관은 통째로 지운다
                continue
            for ancestor in self.meta.chain(other.type):
                if ancestor in self._ENDS and lost(self._ENDS[ancestor]):
                    found.append(other)
                    break
        return found

    def delete(self, el: Element) -> int:
        """요소와 그 안의 모든 것을 지우고, 이를 가리키던 참조도 함께 지운다.

        지워진 요소에 걸려 있던 관계와 그 요소를 그린 그림 요소도 함께 지운다. 남겨 두면 끝이 없는
        관계와 모델이 없는 상자가 파일에 남는다. 함께 지운 것은 last_delete_also 에 종류별로 남긴다.
        """
        if el.parent is None:
            raise DocError("최상위 요소는 지울 수 없습니다.")
        tops, doomed = [el], {e.guid for e in el.walk()}
        also: dict[str, int] = {}
        while True:
            extra = [e for e in self._orphaned_by(doomed) if e.guid not in doomed]
            if not extra:
                break
            for one in extra:
                if one.guid in doomed:
                    continue
                tops.append(one)
                also[one.type] = also.get(one.type, 0) + 1
                doomed |= {e.guid for e in one.walk()}
        self.last_delete_also = also
        for top in tops:
            parent = top.parent
            if parent is None or parent.guid in doomed:
                continue                                 # 부모가 함께 사라진다
            if parent.owned.get(top.slot) is top:
                del parent.owned[top.slot]
            else:
                parent.cols[top.slot] = [i for i in parent.cols.get(top.slot, []) if i is not top]
        for guid in doomed:
            del self.index[guid]
        # 남는 모델 요소가 지운 것을 가리키던 참조(객체의 클래스, 메시지의 연산 ...)는 끊긴다. 그림에서는 이름 없는
        # 상자나 연결 없는 메시지로 보이므로 알릴 수 있게 남긴다. 목록 참조는 역참조라 세지 않는다.
        self.last_delete_cut = [(other, name) for other in self.elements() if not other.type.endswith("View")
                                for name, r in other.refs.items() if r.guid in doomed]
        for other in self.elements():
            for name in [n for n, r in other.refs.items() if r.guid in doomed]:
                del other.refs[name]
            for name, items in other.cols.items():
                items[:] = [i for i in items if not (isinstance(i, Ref) and i.guid in doomed)]
        return len(doomed)
