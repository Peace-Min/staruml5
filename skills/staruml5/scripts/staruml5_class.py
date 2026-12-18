#!/usr/bin/env python3
"""StarUML 5.0 클래스 다이어그램을 통째로 만든다.

그림은 모델을 참조만 한다. 클래스, 속성, 연산, 관계는 먼저 모델에 만들어 두고(선언),
여기서는 그것을 가리키는 상자와 선을 다이어그램에 놓는다. 같은 클래스를 여러 다이어그램에
그려도 모델의 클래스는 하나다.

파일에 들어가는 구조 (StarUML 이 저장한 실제 파일에서 확인):

    패키지
      UMLClassDiagram > UMLClassDiagramView
        UMLClassView (Model -> 클래스)
          NameCompartment > NameLabel, StereotypeLabel, PropertyLabel
          AttributeCompartment, OperationCompartment, TemplateParameterCompartment (Model -> 클래스)
        UMLDependencyView / UMLGeneralizationView / UMLRealizationView / UMLAssociationView
          (Model -> 관계, Head, Tail -> 상자) > 라벨들

속성과 연산의 글자는 파일에 없다. StarUML 이 그릴 때 모델에서 읽어 칸 안에 쓴다. 상자의 크기도
그릴 때 최소 크기로 다시 맞추고, 선의 양 끝도 상자 경계에 다시 붙인다(RecalcRectilinear).
그래서 여기서는 자리를 잡는 데 필요한 만큼만 계산한다.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


seq = _load("staruml5_seq")
DocError = _load("staruml5_doc").DocError
label_width, LINE_HEIGHT = seq.label_width, seq.LINE_HEIGHT
LINE_COLOR, FILL_COLOR, HALF_PI = seq.LINE_COLOR, seq.FILL_COLOR, seq.HALF_PI

# 소스(UMLViews.pas)의 상수
COMPARTMENT_MARGIN = 5          # COMPARTMENT_LEFT_MARGIN, RIGHT 같음
COMPARTMENT_TOP_BOTTOM = 4      # COMPARTMENT_TOP_MARGIN, BOTTOM 같음
COMPARTMENT_INTERVAL = 2
MIN_SIZE = {"UMLPackageView": (50, 40)}
DEFAULT_MIN_SIZE = (40, 30)     # CLASSIFIER_MINWIDTH, CLASSIFIER_MINHEIGHT

# 배치
LEFT, TOP = 40, 40
H_GAP = 50                      # 같은 줄의 상자 사이
V_GAP = 70                      # 줄 사이. 꺾인 선의 가로 구간과 끝 라벨이 들어갈 자리다.
TRACK_STEP = 12                 # 같은 줄 사이를 지나는 가로 구간끼리의 간격
PASS_GAP = 26                   # 상자와, 그 옆을 지나가는 선 사이
PASS_STEP = 12                  # 나란히 지나가는 선끼리
LINE_ROOM = 9                   # 상자의 한 변에 붙는 선 하나가 차지하는 폭

# 모델 요소 종류 -> 상자 종류
NODE_VIEWS = {
    "UMLClass": "UMLClassView",
    "UMLInterface": "UMLInterfaceView",
    "UMLEnumeration": "UMLEnumerationView",
    "UMLActor": "UMLActorView",
    "UMLPackage": "UMLPackageView",
}
# 컴포넌트, 배치 다이어그램에서 더 그릴 수 있는 것
EXTRA_VIEWS = {
    "UMLComponent": "UMLComponentView",
    "UMLComponentInstance": "UMLComponentInstanceView",
    "UMLNode": "UMLNodeView",
    "UMLNodeInstance": "UMLNodeInstanceView",
}
# 다이어그램 종류 -> (그 다이어그램에 그릴 수 있는 모델 종류, 인터페이스를 동그라미로 그리는가)
DIAGRAM_KINDS = {
    "UMLClassDiagram": (dict(NODE_VIEWS), False),
    "UMLComponentDiagram": ({**NODE_VIEWS, "UMLComponent": "UMLComponentView",
                             "UMLComponentInstance": "UMLComponentInstanceView"}, True),
    "UMLDeploymentDiagram": ({**NODE_VIEWS, **EXTRA_VIEWS}, True),
}
INSTANCE_VIEWS = {"UMLComponentInstanceView", "UMLNodeInstanceView"}
# 상자 모양이 정해진 종류. (이름 칸에 더하는 폭, 이름 칸에 더하는 높이, 처음 크기)
# PUMLCustomComponentView, PUMLCustomNodeView 의 ArrangeObject 와 DEFAULT_..._WIDTH, HEIGHT
SHAPED = {
    "UMLComponentView": (20, 0, (100, 45)),
    "UMLComponentInstanceView": (20, 0, (100, 45)),
    "UMLNodeView": (10, 12, (85, 55)),
    "UMLNodeInstanceView": (10, 12, (85, 55)),
}

# 관계 종류 -> (선 종류, 꼬리 쪽 참조, 머리 쪽 참조). 화살촉은 머리 쪽에 그려진다.
EDGE_VIEWS = {
    "UMLGeneralization": ("UMLGeneralizationView", "Child", "Parent"),
    "UMLRealization": ("UMLRealizationView", "Client", "Supplier"),
    "UMLDependency": ("UMLDependencyView", "Client", "Supplier"),
    "UMLAssociation": ("UMLAssociationView", None, None),
}
# 줄을 정할 때, 이 관계에서 위에 놓을 쪽. 일반화와 실체화는 부모를, 의존은 쓰는 쪽을 위에 둔다.
UPPER_END = {"UMLGeneralization": "head", "UMLRealization": "head", "UMLDependency": "tail", "UMLAssociation": "tail"}
VISIBILITY = {"vkPublic": "+", "vkProtected": "#", "vkPrivate": "-", "vkPackage": "~"}
# 연관의 끝 라벨. (자리 이름, Alpha, Distance, 선의 어느 끝, 끝 번호)
END_LABELS = [
    ("HeadRoleNameLabel", "-0.523598775598299", 30, "epHead", 1),
    ("TailRoleNameLabel", "0.523598775598299", 30, "epTail", 0),
    ("HeadMultiplicityLabel", "0.523598775598299", 25, "epHead", 1),
    ("TailMultiplicityLabel", "-0.523598775598299", 25, "epTail", 0),
    ("HeadPropertyLabel", "-0.785398163397448", 40, "epHead", 1),
    ("TailPropertyLabel", "0.785398163397448", 40, "epTail", 0),
]


# 이 종류의 상자는 스테레오타입 자리에 늘 이 글자를 쓴다(PUMLEnumerationView.Update 등).
FIXED_STEREOTYPE = {"UMLEnumerationView": "<<enumeration>>", "UMLInterfaceView": "<<interface>>"}


def stereotype_text(model, view_type: str) -> str:
    if view_type in FIXED_STEREOTYPE:
        return FIXED_STEREOTYPE[view_type]
    name = model.attrs.get("StereotypeName", "")
    return f"<<{name}>>" if name else ""


def end_property_text(end) -> str:
    """연관 끝의 속성 라벨. {ordered}, {frozen}, {addOnly} (PUMLAssociationView.Update)."""
    words = []
    if end.attrs.get("Ordering") == "okOrdered":
        words.append("ordered")
    changeability = {"ckFrozen": "frozen", "ckAddOnly": "addOnly"}.get(end.attrs.get("Changeability", ""))
    if changeability:
        words.append(changeability)
    return "{" + ", ".join(words) + "}" if words else ""


def end_label_place(text: str, default_alpha: str, vertical: bool, along: int = 12) -> tuple[str, int]:
    """연관 끝 라벨(역할 이름, 다중성)의 (Alpha, Distance).

    StarUML 은 선의 끝점에서 선 방향으로 Alpha 만큼 돌아선 쪽으로 Distance 떨어진 곳에 라벨의
    가운데를 놓는다. 기본값(30도, 25~30)은 라벨의 폭을 보지 않아서, 끝 구간이 세로일 때 선 양쪽의
    역할 이름과 다중성이 서로 겹친다(StarUML 로 그려서 확인). 라벨 폭의 절반만큼 선에서 떼어 놓는다.
    어느 쪽에 놓을지는 기본값의 부호를 그대로 따른다.
    """
    width = label_width(text)
    if vertical:
        across, run = width / 2 + 5, along
    else:
        across, run = LINE_HEIGHT / 2 + 4, width / 2 + 6 + (along - 12)
    sign = -1 if default_alpha.startswith("-") else 1
    return f"{sign * math.atan2(across, run):.13f}", round(math.hypot(across, run))


def _kids(element, type_name: str) -> list:
    return [child for child in element.children() if child.type == type_name]


def _type_text(document, element) -> str:
    """타입 이름. 클래스를 참조(Type_)로 걸어 둔 경우 그 클래스의 이름이다."""
    linked = element.refs.get("Type_")
    if linked is not None:
        target = document.index.get(linked.guid)
        if target is not None:
            return target.name
    return element.attrs.get("TypeExpression", "")


def _member_text(document, member) -> str:
    """속성이나 연산이 칸에 그려질 때의 글자. StarUML 이 그리는 글자와 같게 만든다."""
    text = VISIBILITY.get(member.attrs.get("Visibility", "vkPublic"), "+") + member.name
    if member.type == "UMLOperation":
        inputs, result = [], ""
        for parameter in _kids(member, "UMLParameter"):
            kind = _type_text(document, parameter)
            if parameter.attrs.get("DirectionKind") == "pdkReturn":
                result = kind
            else:
                inputs.append(parameter.name + (": " + kind if kind else ""))
        return text + "(" + ", ".join(inputs) + ")" + (": " + result if result else "")
    kind = _type_text(document, member)
    if kind:
        text += ": " + kind
    if member.attrs.get("InitialValue"):
        text += " = " + member.attrs["InitialValue"]
    return text


def _compartment_items(document, model, slot: str) -> list[str]:
    if slot == "AttributeCompartment":
        return [_member_text(document, m) for m in _kids(model, "UMLAttribute")]
    if slot == "OperationCompartment":
        return [_member_text(document, m) for m in _kids(model, "UMLOperation")]
    if slot == "EnumerationLiteralCompartment":
        return [m.name for m in _kids(model, "UMLEnumerationLiteral")]
    if slot == "TemplateParameterCompartment":
        return [m.name for m in _kids(model, "UMLTemplateParameter")]
    return []


def _compartment_slots(meta, view_type: str) -> list[str]:
    """이 상자 종류가 갖는 칸. 이름 칸은 뺀다. 메타모델에서 읽으므로 종류마다 따로 적지 않는다."""
    found = []
    for class_name in meta.chain(view_type):
        for reference in meta.classes[class_name].get("references", []):
            if reference["name"] != "NameCompartment" and reference["type"].endswith("CompartmentView"):
                found.append((reference["name"], reference["type"]))
    return found


# 이 종류의 상자는 StarUML 이 처음 만들 때 속성 칸과 연산 칸을 숨긴다(UMLFacto 의 Option...Suppress 기본값).
SUPPRESSED_BY_DEFAULT = {"UMLActorView", "UMLInterfaceView"}


def name_text(document, model, view_type: str) -> str:
    """상자의 이름 라벨 글자. 인스턴스는 '이름:분류자' 다(PUMLComponentInstanceView.Update, 띄어 쓰지 않는다)."""
    if view_type in INSTANCE_VIEWS and "Classifier" in model.refs:
        classifier = document.index.get(model.refs["Classifier"].guid)
        if classifier is not None:
            return model.name + ":" + classifier.name
    return model.name


def box_size(document, model, view_type: str, members: bool,
             hide_empty: bool = False, icon: bool = False) -> tuple[int, int, dict[str, bool]]:
    """상자의 최소 크기와 칸마다의 표시 여부. StarUML 의 MeasureObjectMinSize 를 옮긴 것.

    칸을 숨기는 것은 StarUML 에서 그 상자의 Suppress Attributes/Operations 를 켠 것과 같다. 숨긴 칸은
    나중에 속성을 추가해도 그림에 나오지 않는다. 그래서 클래스와 열거형은 StarUML 의 기본값대로
    빈 칸도 그리고, hide_empty 를 준 경우에만 빈 칸을 숨긴다.
    """
    meta = document.meta
    if icon and view_type == "UMLInterfaceView":
        # 동그라미 아이콘 아래에 이름만 쓴다(ArrangeDefaultIconicObject, INTERFACE_ICONMINWIDTH 20).
        width = label_width(model.name, bold=True) + 2 * COMPARTMENT_MARGIN
        height = 20 + LINE_HEIGHT + 2 * COMPARTMENT_TOP_BOTTOM + COMPARTMENT_INTERVAL
        return max(width, 45), max(height, 45), {slot: False for slot, _ in _compartment_slots(meta, view_type)}
    if view_type in SHAPED:
        more_width, more_height, (first_width, first_height) = SHAPED[view_type]
        stereotype = stereotype_text(model, view_type)
        width = label_width(name_text(document, model, view_type), bold=view_type not in INSTANCE_VIEWS)
        lines = 1
        if stereotype:
            width, lines = max(width, label_width(stereotype)), 2
        width += 2 * COMPARTMENT_MARGIN + more_width
        height = lines * LINE_HEIGHT + 2 * COMPARTMENT_TOP_BOTTOM + more_height
        return (max(width, first_width), max(height, first_height),
                {slot: False for slot, _ in _compartment_slots(meta, view_type)})
    stereotype = stereotype_text(model, view_type)
    width = label_width(model.name, bold=True)
    height = LINE_HEIGHT
    if stereotype:
        width = max(width, label_width(stereotype))
        height += LINE_HEIGHT
    width += 2 * COMPARTMENT_MARGIN
    height += 2 * COMPARTMENT_TOP_BOTTOM + COMPARTMENT_INTERVAL
    shown = {}
    for slot, _ in _compartment_slots(meta, view_type):
        items = _compartment_items(document, model, slot)
        if slot == "TemplateParameterCompartment":
            shown[slot] = bool(items)                    # StarUML 이 그릴 때 스스로 다시 정한다
        elif not (members or slot == "EnumerationLiteralCompartment"):
            shown[slot] = False
        else:
            shown[slot] = bool(items) or not (hide_empty or view_type in SUPPRESSED_BY_DEFAULT)
        if shown[slot]:
            width = max(width, max((label_width(item) for item in items), default=0) + 2 * COMPARTMENT_MARGIN)
            height += len(items) * LINE_HEIGHT + 2 * COMPARTMENT_TOP_BOTTOM + COMPARTMENT_INTERVAL
    min_width, min_height = MIN_SIZE.get(view_type, DEFAULT_MIN_SIZE)
    if view_type == "UMLActorView":
        min_width, min_height = max(width, 40), height + 55      # 사람 모양 아이콘(ACTOR_ICONMINHEIGHT)
    return max(width, min_width), max(height, min_height), shown


# --------------------------------------------------------------------------- 관계 찾기

def find_relations(document, models: list, edge_views: dict | None = None) -> list[tuple]:
    """models 사이에 걸린 관계를 모델에서 찾는다. [(관계, 꼬리 모델, 머리 모델)]"""
    edge_views = edge_views or EDGE_VIEWS
    inside = {m.guid: m for m in models}
    found = []
    for el in document.elements():
        if el.type not in edge_views:
            continue
        ends = relation_ends(el, edge_views)
        if ends and ends[0] in inside and ends[1] in inside:
            found.append((el, inside[ends[0]], inside[ends[1]]))
    return found


def relation_ends(relation, edge_views: dict | None = None) -> tuple[str, str] | None:
    """(꼬리 쪽 guid, 머리 쪽 guid). 양 끝이 다 있지 않으면 None."""
    _, tail_ref, head_ref = (edge_views or EDGE_VIEWS)[relation.type]
    if relation.type == "UMLAssociation":
        connections = _kids(relation, "UMLAssociationEnd")
        if len(connections) != 2:
            return None
        parts = [end.refs.get("Participant") for end in connections]
        if None in parts:
            return None
        return parts[0].guid, parts[1].guid          # 꼬리 = 첫째 끝, 머리 = 둘째 끝
    tail, head = relation.refs.get(tail_ref), relation.refs.get(head_ref)
    if tail is None or head is None:
        return None
    return tail.guid, head.guid


# --------------------------------------------------------------------------- 배치

def assign_rows(count: int, edges: list[tuple[int, int, str]], bottoms: set[int] | None = None) -> list[list[int]]:
    """상자를 줄에 나눈다. edges 는 (꼬리, 머리, 관계 종류). 위에 놓을 쪽에서 아래로 내려가며 쌓는다.

    bottoms 의 상자는 실체화에서도 아래에 놓는다. 동그라미로 그린 인터페이스는 이름이 동그라미 밑에 붙어서,
    아래에서 들어오는 선이 이름을 가로지른다(StarUML 로 그려서 확인). 그래서 모든 선이 위에서 들어오게 한다.
    """
    bottoms = bottoms or set()
    below = defaultdict(set)                 # 위 -> 아래

    def reaches(start: int, goal: int) -> bool:
        stack, seen = [start], set()
        while stack:
            node = stack.pop()
            if node == goal:
                return True
            if node not in seen:
                seen.add(node)
                stack.extend(below[node])
        return False

    order = ["UMLGeneralization", "UMLRealization", "UMLDependency", "UMLAssociation"]
    for tail, head, kind in sorted(edges, key=lambda e: order.index(e[2])):
        upper, lower = (head, tail) if UPPER_END[kind] == "head" else (tail, head)
        if upper in bottoms and lower not in bottoms:
            upper, lower = lower, upper
        if upper != lower and not reaches(lower, upper):     # 돌아오는 길이 생기면 그 관계는 줄 정하기에서 뺀다
            below[upper].add(lower)

    level = [0] * count
    changed = True
    while changed:
        changed = False
        for upper in range(count):
            for lower in below[upper]:
                if level[lower] < level[upper] + 1:
                    level[lower] = level[upper] + 1
                    changed = True
    rows = [[] for _ in range(max(level, default=0) + 1)]
    for index in range(count):
        rows[level[index]].append(index)

    # 줄 안의 순서. 이어진 상자들의 평균 자리에 가깝게 놓아 선이 덜 엇갈리게 한다.
    linked = defaultdict(set)
    for tail, head, _ in edges:
        linked[tail].add(head)
        linked[head].add(tail)
    for _ in range(4):
        for sweep in (range(1, len(rows)), range(len(rows) - 2, -1, -1)):
            for r in sweep:
                place = {index: position for row in rows for position, index in enumerate(row)}
                near = r - 1 if sweep.step == 1 else r + 1
                near_row = set(rows[near])

                def weight(index, old=place):
                    spots = [old[n] / max(1, len(rows[near]) - 1) for n in linked[index] if n in near_row]
                    here = old[index] / max(1, len(rows[r]) - 1)
                    return (sum(spots) / len(spots) if spots else here, old[index])
                rows[r].sort(key=weight)
    return [row for row in rows if row]


def place_boxes(rows: list[list[int]], sizes: list[tuple[int, int]],
                gaps: list[int] | None = None, real: int | None = None) -> tuple[list[tuple[int, int]], list[int]]:
    """줄마다 가운데를 맞춰 상자의 왼쪽 위 좌표를 정한다. 각 상자가 놓인 줄 번호도 돌려준다.

    gaps[r] 은 r 번째 줄과 그 아랫줄 사이의 간격이다. 번호가 real 이상인 것은 상자가 아니라
    그 줄을 지나가는 선의 자리(통로)이고, 상자보다 좁은 간격을 준다.
    """
    real = len(sizes) if real is None else real

    def between(a: int, b: int) -> int:
        return H_GAP if a < real and b < real else PASS_GAP if a < real or b < real else PASS_STEP

    row_widths = [sum(sizes[i][0] for i in row) + sum(between(a, b) for a, b in zip(row, row[1:])) for row in rows]
    widest = max(row_widths)
    positions = [(0, 0)] * len(sizes)
    row_of = [0] * len(sizes)
    y = TOP
    for r, row in enumerate(rows):
        x = LEFT + (widest - row_widths[r]) // 2
        row_height = max(sizes[i][1] for i in row)
        for place, index in enumerate(row):
            positions[index] = (x, y + (row_height - sizes[index][1]) // 2)
            row_of[index] = r
            x += sizes[index][0] + (between(index, row[place + 1]) if place + 1 < len(row) else 0)
        y += row_height + (gaps[r] if gaps else V_GAP)
    return positions, row_of


def _straighten(points: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """겹친 점과, 곧은 구간 한가운데의 점을 뺀다."""
    out: list[tuple[int, int]] = []
    for point in points:
        if out and out[-1] == point:
            continue
        if len(out) >= 2 and ((out[-2][0] == out[-1][0] == point[0]) or (out[-2][1] == out[-1][1] == point[1])):
            out[-1] = point
        else:
            out.append(point)
    return out


def lay_out(rows: list[list[int]], sizes: list[tuple[int, int]], edges: list[tuple[int, int, str]],
            rooms: list[tuple[int, int]] | None = None):
    """상자의 자리와 선의 길을 함께 정한다. (상자마다의 왼쪽 위 좌표, 상자마다의 크기, 선마다의 점 목록)

    여러 줄을 건너뛰는 선은 사이 줄마다 상자 옆에 통로를 하나 얻어 그리로 지나간다. 통로 없이
    곧장 내려가면 사이 줄의 상자를 뚫고 지나간다(StarUML 로 그려서 확인).

    rooms 는 선마다 (꼬리 쪽, 머리 쪽)에서 옆 선과 떨어져야 하는 폭이다. 끝 라벨(역할 이름, 다중성)이
    있는 연관이 한 변에 나란히 붙으면 라벨끼리 포개지므로 그만큼 벌린다.
    """
    count = len(sizes)
    sizes = list(sizes)
    row_of = [0] * count
    for r, row in enumerate(rows):
        for index in row:
            row_of[index] = r

    # 한 변에 선이 많이 붙는 상자는 넓힌다. 좁은 상자에 선이 몰리면 한 덩어리로 보인다.
    attached = defaultdict(set)
    needed = defaultdict(int)
    for number, (tail, head, kind) in enumerate(edges):
        if row_of[tail] == row_of[head]:
            continue
        down = row_of[head] > row_of[tail]
        attached[(tail, down)].add(number)
        attached[(head, not down)].add("shared" if kind == "UMLGeneralization" else number)
        if rooms:
            needed[(tail, down)] = max(needed[(tail, down)], rooms[number][0])
            needed[(head, not down)] = max(needed[(head, not down)], rooms[number][1])
    for side, lines in attached.items():
        room = max(LINE_ROOM, needed[side]) if len(lines) > 1 else LINE_ROOM
        sizes[side[0]] = (max(sizes[side[0]][0], (len(lines) + 1) * room), sizes[side[0]][1])

    positions, _ = place_boxes(rows, sizes)
    middle_x = {i: positions[i][0] + sizes[i][0] / 2 for i in range(count)}
    rows = [list(row) for row in rows]
    chains = []                              # 선마다 지나가는 자리: [꼬리, 통로..., 머리]
    for tail, head, _ in edges:
        chain = [tail]
        span = row_of[head] - row_of[tail]
        for r in range(row_of[tail] + (1 if span > 0 else -1), row_of[head], 1 if span > 0 else -1):
            passage = len(sizes)
            sizes.append((0, 0))
            row_of.append(r)
            # 꼬리와 머리를 잇는 곧은 선이 이 줄을 지나는 곳에 가장 가까운 틈으로 보낸다.
            middle_x[passage] = middle_x[tail] + (middle_x[head] - middle_x[tail]) * (r - row_of[tail]) / span
            rows[r].append(passage)
            chain.append(passage)
        chains.append(chain + [head])
    for row in rows:
        row.sort(key=lambda i: (middle_x[i], i))
    pieces = [(a, b, edges[number][2]) for number, chain in enumerate(chains) for a, b in zip(chain, chain[1:])]

    def placed(gaps=None):
        where, _ = place_boxes(rows, sizes, gaps, real=count)
        extent = list(sizes)
        for r, row in enumerate(rows):       # 통로는 그 줄의 높이 전체를 차지한다
            boxes = [i for i in row if i < count]
            top = min(where[i][1] for i in boxes)
            bottom = max(where[i][1] + sizes[i][1] for i in boxes)
            for i in row:
                if i >= count:
                    where[i], extent[i] = (where[i][0], top), (0, bottom - top)
        return where, extent

    where, extent = placed()
    routes, lanes = route_edges(pieces, where, extent, row_of)
    if any(n > 1 for n in lanes.values()):   # 가로 구간이 여러 겹이면 그 줄 사이를 넓힌다
        where, extent = placed([V_GAP + (lanes.get(r, 1) - 1) * TRACK_STEP for r in range(len(rows))])
        routes, lanes = route_edges(pieces, where, extent, row_of)

    paths, used = [], 0
    for chain in chains:
        points = [point for piece in routes[used:used + len(chain) - 1] for point in piece]
        used += len(chain) - 1
        paths.append(_straighten(points))
    return where[:count], sizes[:count], paths


def route_edges(edges: list[tuple[int, int, str]], positions, sizes, row_of):
    """선마다 꺾이는 점을 정한다. 직각으로만 꺾는다. (선마다의 점 목록, 줄 사이마다 쓴 가로 줄 수)

    한 변에 선이 여럿 붙으면 고르게 나눠 붙인다. 같은 줄 사이를 지나는 가로 구간이 서로 겹치면
    높이를 달리해 한 줄로 포개지지 않게 한다.
    """
    def center(i):
        return positions[i][0] + sizes[i][0] // 2, positions[i][1] + sizes[i][1] // 2

    sides = []
    for tail, head, _ in edges:
        if row_of[tail] == row_of[head]:
            sides.append(("right", "left") if center(tail)[0] <= center(head)[0] else ("left", "right"))
        else:
            sides.append(("bottom", "top") if row_of[tail] < row_of[head] else ("top", "bottom"))

    # 변마다 붙는 선을 모아, 반대쪽 끝의 자리 순서로 늘어놓는다.
    attached = defaultdict(list)             # (상자, 변) -> [(정렬 값, 자리 열쇠, 선 번호, 꼬리/머리)]
    for number, (tail, head, kind) in enumerate(edges):
        for box, other, side, end in ((tail, head, sides[number][0], "tail"), (head, tail, sides[number][1], "head")):
            along = center(other)[0] if side in ("top", "bottom") else center(other)[1]
            # 일반화의 머리 쪽은 한 점에 모은다. 부모 하나에 자식이 여럿 붙는 나무 모양이 된다.
            key = "shared" if kind == "UMLGeneralization" and end == "head" else (number, end)
            attached[(box, side)].append((along, key, number, end))
    spot = {}
    for (box, side), items in attached.items():
        items.sort(key=lambda item: (item[0], item[2]))
        keys = list(dict.fromkeys(item[1] for item in items))
        (left, top), (width, height) = positions[box], sizes[box]
        for _, key, number, end in items:
            share = (keys.index(key) + 1) / (len(keys) + 1)
            if side in ("top", "bottom"):
                spot[(number, end)] = (left + round(width * share), top if side == "top" else top + height)
            else:
                spot[(number, end)] = (left if side == "left" else left + width, top + round(height * share))

    row_top, row_bottom = defaultdict(lambda: 10 ** 9), defaultdict(int)
    for index, (x, y) in enumerate(positions):
        row_top[row_of[index]] = min(row_top[row_of[index]], y)
        row_bottom[row_of[index]] = max(row_bottom[row_of[index]], y + sizes[index][1])

    routes: list = [None] * len(edges)
    bent = defaultdict(dict)                 # 줄 사이 번호 -> {묶음 열쇠: [선 번호]}
    for number, (tail, head, kind) in enumerate(edges):
        (x1, y1), (x2, y2) = spot[(number, "tail")], spot[(number, "head")]
        if sides[number][0] in ("left", "right"):
            low = max(positions[tail][1], positions[head][1]) + 4
            high = min(positions[tail][1] + sizes[tail][1], positions[head][1] + sizes[head][1]) - 4
            if low <= high:                  # 두 상자의 높이가 겹치면 곧은 선 하나로 잇는다
                y1 = y2 = min(max((y1 + y2) // 2, low), high)
                routes[number] = [(x1, y1), (x2, y2)]
            else:
                middle = (x1 + x2) // 2
                routes[number] = [(x1, y1), (middle, y1), (middle, y2), (x2, y2)]
            continue
        if abs(x1 - x2) <= 8 and positions[head][0] + 4 <= x1 <= positions[head][0] + sizes[head][0] - 4:
            routes[number] = [(x1, y1), (x1, y2)]        # 거의 같은 세로줄이면 꺾지 않는다
            continue
        gap = row_of[tail] if sides[number][0] == "bottom" else row_of[tail] - 1
        key = ("shared", head) if kind == "UMLGeneralization" else number
        bent[gap].setdefault(key, []).append(number)

    lanes = {}
    for gap, groups in bent.items():
        # 가로 구간이 겹치는 것끼리는 다른 높이를 쓴다. 꼬리에 가까운 높이를 먼저 주는 순서는
        # 세로 구간이 남의 가로 구간을 가로지르지 않게 고른 것이다.
        taken = {"down": [], "up": []}       # 방향 -> 높이마다 이미 놓인 (왼쪽, 오른쪽)
        level = {}
        def priority(item):
            first = item[1][0]
            x1, x2 = spot[(first, "tail")][0], spot[(first, "head")][0]
            return (0, -x1) if x2 > x1 else (1, x1)
        for key, numbers in sorted(groups.items(), key=priority):
            xs = [spot[(n, end)][0] for n in numbers for end in ("tail", "head")]
            left, right = min(xs) - 8, max(xs) + 8
            way = "down" if sides[numbers[0]][0] == "bottom" else "up"
            used = taken[way]
            at = next((i for i, spans in enumerate(used) if all(right < a or b < left for a, b in spans)), len(used))
            if at == len(used):
                used.append([])
            used[at].append((left, right))
            level[key] = (way, at)
        downs, ups = len(taken["down"]), len(taken["up"])
        lanes[gap] = downs + ups
        top, bottom = row_bottom[gap], row_top[gap + 1]
        first_lane = (top + bottom) // 2 - ((downs + ups - 1) * TRACK_STEP) // 2
        for key, numbers in groups.items():
            way, at = level[key]
            lane = at if way == "down" else downs + ups - 1 - at      # 위로 가는 선은 아래쪽 높이부터
            middle = first_lane + lane * TRACK_STEP
            for number in numbers:
                (x1, y1), (x2, y2) = spot[(number, "tail")], spot[(number, "head")]
                routes[number] = [(x1, y1), (x1, middle), (x2, middle), (x2, y2)]
    return routes, lanes


# --------------------------------------------------------------------------- 만들기

def end_label_texts(end) -> dict[str, str]:
    """연관 끝 하나에 붙는 라벨의 글자. 없으면 빈 문자열."""
    role = VISIBILITY.get(end.attrs.get("Visibility", "vkPublic"), "+") + end.name if end.name else ""
    return {"RoleName": role, "Multiplicity": end.attrs.get("Multiplicity", ""), "Property": end_property_text(end)}


def end_room(end) -> int:
    """이 끝의 라벨이 선 양쪽으로 차지하는 폭. 라벨은 선에서 5 떨어져 놓인다(end_label_place)."""
    texts = end_label_texts(end)
    if not any(texts.values()):
        return 0
    one_side = max(label_width(texts["RoleName"]), label_width(texts["Property"]))
    return one_side + label_width(texts["Multiplicity"]) + 2 * 5 + 8


def relation_signature(relation) -> tuple:
    """같은 관계를 두 번 만든 것인지 가릴 때 쓰는 값. 이름, 스테레오타입, 끝의 역할 이름이 같으면 같다."""
    ends = tuple(end.name for end in _kids(relation, "UMLAssociationEnd"))
    return relation.name, relation.attrs.get("StereotypeName", ""), ends


# 이 종류의 선은 스테레오타입 자리에 늘 이 글자를 쓴다(PUMLIncludeView.Update 등).
FIXED_EDGE_STEREOTYPE = {"UMLIncludeView": "<<include>>", "UMLExtendView": "<<extend>>"}


def add_box(document, diagram_view, model, view_type: str, position, size, shown: dict, icon: bool = False):
    """모델 요소 하나를 가리키는 상자를 다이어그램에 놓는다. shown 은 칸마다의 표시 여부(box_size 의 셋째 값).

    icon 이면 인터페이스를 동그라미 아이콘으로 그린다(컴포넌트, 배치 다이어그램에서 StarUML 이 하는 대로).
    """
    create = document.create
    icon = icon and view_type == "UMLInterfaceView"
    box = create(view_type, diagram_view, "OwnedViews", attrs={
        "LineColor": LINE_COLOR, "FillColor": FILL_COLOR,
        "Left": position[0], "Top": position[1], "Width": size[0], "Height": size[1],
        **({"StereotypeDisplay": "sdkIcon"} if icon else {}),
    }, refs={"Model": model})
    compartment = create("UMLNameCompartmentView", box, "NameCompartment")
    # 1 = 굵게, 3 = 굵게 + 기울임, 4 = 밑줄. 추상 클래스의 이름은 기울여 쓰고(PUMLClassifierView.Update),
    # 인스턴스의 이름은 밑줄을 긋는다.
    abstract = str(model.attrs.get("IsAbstract", "")) == "True"
    if view_type == "UMLPackageView":
        name_style = {}
    elif view_type in INSTANCE_VIEWS:
        name_style = {"FontStyle": 4}
    else:
        name_style = {"FontStyle": 3 if abstract else 1}
    create("LabelView", compartment, "NameLabel", {**name_style, "Text": name_text(document, model, view_type)})
    stereotype = "" if icon else stereotype_text(model, view_type)
    if stereotype:
        create("LabelView", compartment, "StereotypeLabel", {"Text": stereotype})
    else:
        create("LabelView", compartment, "StereotypeLabel", {"Visible": False})
    create("LabelView", compartment, "PropertyLabel", {"Visible": False})
    for slot, slot_type in _compartment_slots(document.meta, view_type):
        create(slot_type, box, slot, {} if shown.get(slot) else {"Visible": False}, {"Model": model})
    return box


def _box_of(view) -> tuple[int, int, int, int]:
    l, t = int(view.attrs.get("Left", 0)), int(view.attrs.get("Top", 0))
    return l, t, l + int(view.attrs.get("Width", 0)), t + int(view.attrs.get("Height", 0))


def _clear_spot(points, middle, text, alpha, distance, boxes, taken):
    """가운데 라벨의 (Alpha, Distance). 기본 자리가 제 선, 양 끝 상자, 앞서 놓은 라벨에 닿으면 가까운 빈 자리로 옮긴다.

    라벨은 가운데 구간의 가운데에서 (Alpha, Distance) 만큼 떨어진 곳이 라벨의 가운데다(GetPointAwayLine).
    """
    (x1, y1), (x2, y2) = points[middle], points[middle + 1]
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    theta = math.atan2(-(y2 - y1), x2 - x1)
    width, height = label_width(text), 13
    segments = [(min(ax, bx) - 1, min(ay, by) - 1, max(ax, bx) + 1, max(ay, by) + 1)
                for (ax, ay), (bx, by) in zip(points, points[1:])]

    def rect(cx, cy):
        return cx - width / 2 - 2, cy - height / 2 - 2, cx + width / 2 + 2, cy + height / 2 + 2

    def free(r):
        return not any(r[0] < o[2] and o[0] < r[2] and r[1] < o[3] and o[1] < r[3] for o in segments + boxes + taken)

    cx, cy = mx + distance * math.cos(theta + alpha), my - distance * math.sin(theta + alpha)
    if free(rect(cx, cy)):
        taken.append(rect(cx, cy))
        return (HALF_PI if abs(alpha - math.pi / 2) < 1e-9 else f"{alpha:.13f}"), distance
    spots = sorted(((dx, dy) for dx in range(-120, 121, 5) for dy in range(-60, 61, 5)),
                   key=lambda d: (math.hypot(d[0] + mx - cx, d[1] + my - cy), d))
    for dx, dy in spots:
        if free(rect(mx + dx, my + dy)):
            taken.append(rect(mx + dx, my + dy))
            angle = math.atan2(-dy, dx) - theta
            return f"{math.atan2(math.sin(angle), math.cos(angle)):.13f}", round(math.hypot(dx, dy))
    return (HALF_PI if abs(alpha - math.pi / 2) < 1e-9 else f"{alpha:.13f}"), distance


def add_line(document, diagram_view, relation, view_type: str, tail_box, head_box, points, rectilinear: bool = True,
             stereotype_place: tuple | None = None):
    """관계 하나를 가리키는 선을 다이어그램에 놓는다. 화살촉은 head_box 쪽에 그려진다.

    stereotype_place 는 스테레오타입 라벨의 (Alpha, Distance). 없으면 StarUML 의 기본값이다.
    """
    create = document.create
    style = {"LineStyle": "lsRectilinear"} if rectilinear else {}
    line = create(view_type, diagram_view, "OwnedViews", attrs={
        "LineColor": LINE_COLOR, "FillColor": FILL_COLOR, **style,
        "Points": ";".join(f"{x},{y}" for x, y in points),
    }, refs={"Model": relation, "Head": head_box, "Tail": tail_box})
    stereotype = relation.attrs.get("StereotypeName", "")
    stereotype = f"<<{stereotype}>>" if stereotype else FIXED_EDGE_STEREOTYPE.get(view_type, "")
    name_distance, stereotype_distance = 15, 30
    # 가운데 라벨은 선의 가운데에서 선과 직각으로 Distance 만큼 떨어진다. 그 자리의 선이 세로면 라벨이
    # 옆으로 놓이므로, 기본값(15)으로는 라벨의 폭 절반이 제 선 위에 걸친다(StarUML 로 그려서 확인).
    middle = len(points) // 2 - (1 if len(points) % 2 == 0 else 0)
    if points[middle][0] == points[middle + 1][0]:
        name_width = label_width(relation.name) if relation.name else 0
        name_distance = max(15, name_width // 2 + 6)
        stereotype_distance = (name_width + 12 if name_width else 0) + label_width(stereotype) // 2 + 6
    taken: list = []
    for slot, alpha, distance, text in (
            ("NameLabel", HALF_PI, name_distance, relation.name),
            ("StereotypeLabel", HALF_PI, stereotype_distance if stereotype else 30, stereotype),
            ("PropertyLabel", "-" + HALF_PI, 15, "")):
        shown = {"Text": text} if text else {"Visible": False}
        if slot == "StereotypeLabel" and stereotype_place:
            alpha, distance = stereotype_place
        elif text:
            alpha, distance = _clear_spot(points, middle, text, float(alpha), distance,
                                          [_box_of(tail_box), _box_of(head_box)], taken)
        create("EdgeLabelView", line, slot, {**shown, "Alpha": alpha, "Distance": distance}, {"Model": relation})
    if relation.type == "UMLAssociation":
        ends = _kids(relation, "UMLAssociationEnd")
        for slot, alpha, distance, position, which in END_LABELS:
            end = ends[which]
            text = next(t for key, t in end_label_texts(end).items() if key in slot)
            shown = {"Text": text} if text else {"Visible": False}
            if text:
                near, far = (points[-1], points[-2]) if position == "epHead" else (points[0], points[1])
                alpha, distance = end_label_place(text, alpha, near[0] == far[0],
                                                  along=28 if "Property" in slot else 12)
            create("EdgeLabelView", line, slot,
                   {**shown, "Alpha": alpha, "Distance": distance, "EdgePosition": position}, {"Model": end})
        for slot, which in (("HeadQualifierCompartment", 1), ("TailQualifierCompartment", 0)):
            create("UMLQualifierCompartmentView", line, slot,
                   {"Visible": False, "Left": -1000, "Top": -1000, "Width": 50, "Height": 8},
                   {"Model": ends[which]})
    return line


def build_class_diagram(document, owner, name: str, elements: list | None = None,
                        rows: list[list] | None = None, relations="auto", members: bool = True,
                        resolve=None, hide_empty: bool = False, kind: str = "UMLClassDiagram"):
    """owner(패키지) 아래에 클래스 다이어그램 하나를 만든다. (다이어그램 요소, 알릴 말 목록)을 돌려준다.

    elements:  그릴 모델 요소(클래스, 인터페이스, 열거형, 액터, 패키지)의 목록. 자리는 자동으로 잡는다.
    rows:      자리를 직접 정할 때. 위에서 아래로 줄, 줄 안에서는 왼쪽에서 오른쪽이다.
               [["Pkg::A"], ["Pkg::B", "Pkg::C"]]. elements 대신 쓴다.
    relations: "auto" 면 그린 요소들 사이의 관계(일반화, 실체화, 의존, 연관)를 모델에서 찾아 모두 그린다.
               목록을 주면 그것만 그린다. [] 이면 선을 그리지 않는다.
    members:   False 면 속성 칸과 연산 칸을 숨기고 이름만 그린다.
    hide_empty: True 면 내용이 없는 칸을 숨긴다. 숨긴 칸은 나중에 속성을 추가해도 그림에 나오지 않는다.
    """
    resolve = resolve or document.find
    meta = document.meta
    node_views, icon = DIAGRAM_KINDS[kind]
    if not elements and not rows:
        raise DocError("그릴 요소가 없습니다. elements 나 rows 에 요소를 적습니다.")
    if elements and rows:
        raise DocError("elements 와 rows 는 함께 쓸 수 없습니다. 둘 중 하나만 줍니다.")
    given_rows = [[resolve(spec) for spec in row] for row in rows] if rows else None
    models = [m for row in given_rows for m in row] if given_rows else [resolve(spec) for spec in elements]
    if len({m.guid for m in models}) != len(models):
        raise DocError("같은 요소를 한 다이어그램에 두 번 넣을 수 없습니다.")
    for model in models:
        if model.type not in node_views:
            raise DocError(f"{kind} 에 그릴 수 없는 종류입니다: {model.type} '{model.name}' "
                           f"({', '.join(node_views)} 중 하나여야 합니다)")
    index_of = {m.guid: i for i, m in enumerate(models)}

    if relations == "auto":
        wanted = find_relations(document, models)
    else:
        wanted = []
        for spec in relations or []:
            relation = resolve(spec)
            if relation.type not in EDGE_VIEWS:
                raise DocError(f"그릴 수 없는 관계 종류입니다: {relation.type}")
            ends = relation_ends(relation)
            if not ends or ends[0] not in index_of or ends[1] not in index_of:
                raise DocError(f"관계 {relation.type} '{relation.name}' 의 양 끝이 이 다이어그램에 없습니다.")
            wanted.append((relation, models[index_of[ends[0]]], models[index_of[ends[1]]]))
    skipped = [r for r in wanted if r[1] is r[2]]        # 자기 자신과의 연관은 아직 그리지 않는다
    wanted = [r for r in wanted if r[1] is not r[2]]
    # 같은 두 요소(이름이 아니라 요소 자체) 사이에 이름, 스테레오타입, 역할 이름까지 같은 관계가 여럿이면
    # 같은 관계를 두 번 만든 것일 수 있다. 역할이 다른 연관 둘(출발지, 도착지)은 정상이라 세지 않는다.
    twice = defaultdict(int)
    for relation, tail, head in wanted:
        twice[(relation.type, tail.guid, head.guid, relation_signature(relation))] += 1
    repeated = [f"{document.index[tail].name} → {document.index[head].name} ({kind} {n}개)"
                for (kind, tail, head, _), n in twice.items() if n > 1]
    edges = [(index_of[tail.guid], index_of[head.guid], relation.type) for relation, tail, head in wanted]
    rooms = []
    for relation, _, _ in wanted:
        ends = _kids(relation, "UMLAssociationEnd") if relation.type == "UMLAssociation" else []
        rooms.append((end_room(ends[0]), end_room(ends[1])) if len(ends) == 2 else (0, 0))

    measured = [box_size(document, m, node_views[m.type], members, hide_empty, icon) for m in models]
    sizes = [(w, h) for w, h, _ in measured]
    if given_rows:
        layout = [[index_of[m.guid] for m in row] for row in given_rows if row]
    else:
        layout = assign_rows(len(models), edges, {i for i, m in enumerate(models)
                                                  if icon and node_views[m.type] == "UMLInterfaceView"})
    positions, sizes, routes = lay_out(layout, sizes, edges, rooms)

    create = document.create
    diagram = create(kind, owner, attrs={"Name": name})
    try:
        diagram_view = create(kind + "View", diagram, "DiagramView")
        boxes = [add_box(document, diagram_view, model, node_views[model.type], positions[i], sizes[i],
                         measured[i][2], icon)
                 for i, model in enumerate(models)]
        for (relation, tail, head), points in zip(wanted, routes):
            add_line(document, diagram_view, relation, EDGE_VIEWS[relation.type][0],
                     boxes[index_of[tail.guid]], boxes[index_of[head.guid]], points)
    except Exception:
        document.delete(diagram)             # 반쯤 만든 다이어그램을 남기지 않는다
        raise
    notes = [f"자기 자신과 이어진 {r.type} '{r.name}' 은(는) 그리지 않았습니다." for r, _, _ in skipped]
    if repeated:
        notes.append(f"같은 두 요소 사이에 이름과 역할까지 같은 관계가 여러 개 있습니다. 같은 관계를 두 번 만든 "
                     f"것일 수 있습니다 ({len(repeated)}쌍): "
                     + ", ".join(repeated[:5]) + (" 등" if len(repeated) > 5 else ""))
    return diagram, notes
