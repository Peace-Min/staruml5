#!/usr/bin/env python3
"""StarUML 5.0 복합 구조 다이어그램(composite structure)을 만든다.

한 클래스의 안쪽을 그린다. 클래스 상자 안에 부품(part)을, 테두리에 포트(port)를 놓고 연결자(connector)로 잇는다.
모델은 클래스 다이어그램처럼 먼저 만들어 둔다.

    클래스
      UMLAttribute (Attributes)       부품. Type_ 이 부품의 종류다
      UMLPort (OwnedPorts)            포트
      UMLConnector (OwnedConnectors)  연결자. 끝(UMLConnectorEnd) 둘의 Role 이 부품이나 포트다

그림 (StarUML 소스 UMLFacto.pas, UMLViews.pas 에서 확인):

    UMLCompositeStructureDiagram > UMLCompositeStructureDiagramView
      UMLClassView   (속성, 연산 칸은 숨긴다)
      UMLPartView    (이름 칸. 글자는 '이름: 종류[다중성]')
      UMLPortView    (14x14, 라벨 셋은 NodeLabelView)
      UMLConnectorView

StarUML 은 부품과 포트 상자를 다이어그램과 클래스 상자 양쪽(OwnedViews, ContainedViews)에 넣지만, 파일에는
둘 다 객체로 쓰고 읽을 때 같은 guid 로 두 번 만든다(Core.pas 의 Store, ReadObject). 그래서 여기서는
다이어그램 쪽에만 둔다. 그림은 같고, 클래스 상자를 옮길 때 부품이 함께 따라오지 않는 것만 다르다.
StarUML 5 는 이 다이어그램을 자동화(COM)로 다루지 못해서 캡처 스크립트로 그림을 뽑을 수 없다.
"""
from __future__ import annotations

import importlib.util
import math
import sys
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


act = _load("staruml5_activity")
cls = _load("staruml5_class")
DocError = _load("staruml5_doc").DocError
label_width, LINE_HEIGHT = act.label_width, act.LINE_HEIGHT
LINE_COLOR, FILL_COLOR, HALF_PI = act.LINE_COLOR, act.FILL_COLOR, act.HALF_PI

PART_MIN = (70, 40)             # DEFAULT_PART_WIDTH, HEIGHT
PORT = 14                       # PORT_MINWIDTH, HEIGHT
HEADER = 40                     # 클래스 이름 칸과 첫 줄 부품 사이
PER_ROW = 3
GAP_X, GAP_Y = 80, 60
INSET = 60                      # 클래스 테두리와 부품 사이. 포트에서 오는 선이 지나간다.


def part_text(document, attribute) -> str:
    """PUMLPartView.Update 와 같은 글자."""
    text = attribute.name
    if "Type_" in attribute.refs and document.index.get(attribute.refs["Type_"].guid) is not None:
        text += ": " + document.index[attribute.refs["Type_"].guid].name
    elif attribute.attrs.get("TypeExpression"):
        text += ": " + attribute.attrs["TypeExpression"]
    if attribute.attrs.get("Multiplicity"):
        text += "[" + attribute.attrs["Multiplicity"] + "]"
    return text


def _even(value: float) -> int:
    return int(math.ceil(value / 20.0)) * 20


def build_composite_structure(document, owner, name: str, classifier, parts=None, ports=None,
                              connectors="auto", resolve=None):
    """owner(패키지) 아래에 classifier 의 복합 구조 다이어그램을 만든다. (다이어그램, 알릴 말)을 돌려준다.

    parts: 부품으로 그릴 속성. 없으면 종류(Type_)가 걸린 속성을 모두 그린다.
    ports: 그릴 포트. 없으면 클래스의 포트를 모두 그린다.
    connectors: "auto" 면 양 끝이 그려진 연결자를 모두 그린다.
    """
    resolve = resolve or document.find
    if classifier.type != "UMLClass":
        raise DocError(f"복합 구조는 클래스의 안쪽을 그립니다. 받은 것: {classifier.type} '{classifier.name}'")
    attributes = [c for c in classifier.children() if c.type == "UMLAttribute"]
    if parts is None:
        part_models = [a for a in attributes if "Type_" in a.refs]
    else:
        part_models = [resolve(p) for p in parts]
    if ports is None:
        port_models = [c for c in classifier.children() if c.type == "UMLPort"]
    else:
        port_models = [resolve(p) for p in ports]
    for m in part_models:
        if m.type != "UMLAttribute" or m.parent is not classifier:
            raise DocError(f"부품은 '{classifier.name}' 의 속성이어야 합니다: {m.type} '{m.name}'")
    for m in port_models:
        if m.type != "UMLPort" or m.parent is not classifier:
            raise DocError(f"포트는 '{classifier.name}' 의 포트여야 합니다: {m.type} '{m.name}'")
    if not part_models and not port_models:
        raise DocError(f"'{classifier.name}' 에 그릴 부품(종류가 걸린 속성)이나 포트가 없습니다.")
    drawn = {m.guid: n for n, m in enumerate(part_models + port_models)}
    all_connectors = [c for c in classifier.children() if c.type == "UMLConnector"]
    wanted, skipped = [], []
    chosen = all_connectors if connectors == "auto" else [resolve(c) for c in connectors or []]
    for connector in chosen:
        if connector.type != "UMLConnector":
            raise DocError(f"연결자가 아닙니다: {connector.type} '{connector.name}'")
        ends = [e for e in connector.children() if e.type == "UMLConnectorEnd"]
        roles = [e.refs.get("Role") for e in ends]
        if len(ends) != 2 or any(r is None or r.guid not in drawn for r in roles):
            skipped.append(connector)
            continue
        wanted.append((connector, ends, drawn[roles[0].guid], drawn[roles[1].guid]))

    # ---- 자리. 부품은 줄마다 PER_ROW 개씩, 포트는 왼쪽과 오른쪽 테두리에 번갈아 놓는다.
    texts = [part_text(document, m) for m in part_models]
    sizes = [(max(PART_MIN[0], _even(label_width(t) + 10)), PART_MIN[1]) for t in texts]
    rows = [list(range(i, min(i + PER_ROW, len(part_models)))) for i in range(0, len(part_models), PER_ROW)] or [[]]
    column_width = max([w for w, _ in sizes] or [PART_MIN[0]])
    class_left, class_top = 40, 40
    inner_left = class_left + INSET
    boxes = []
    for r, row in enumerate(rows):
        for c, i in enumerate(row):
            x = inner_left + c * (column_width + GAP_X) + (column_width - sizes[i][0]) // 2
            y = class_top + HEADER + INSET // 2 + r * (PART_MIN[1] + GAP_Y)
            boxes.append((x, y, x + sizes[i][0], y + sizes[i][1]))
    columns = max(len(row) for row in rows)
    class_right = inner_left + max(columns, 1) * column_width + max(columns - 1, 0) * GAP_X + INSET
    left_ports = port_models[0::2]
    right_ports = port_models[1::2]
    port_rows = max(len(left_ports), len(right_ports))
    class_bottom = max(class_top + HEADER + INSET // 2 + len(rows) * (PART_MIN[1] + GAP_Y) - GAP_Y + INSET // 2 + 20,
                       class_top + HEADER + 20 + port_rows * 60)
    port_place = {}
    for side, group, x in (("left", left_ports, class_left), ("right", right_ports, class_right)):
        for k, m in enumerate(group):
            y = class_top + HEADER + INSET // 2 + 20 + k * 60
            port_place[m.guid] = (side, x, y)
    for m in port_models:
        _, x, y = port_place[m.guid]
        boxes.append((x - PORT // 2, y - PORT // 2, x + PORT // 2, y + PORT // 2))

    router = act.Router(boxes, (class_left + 10, class_top + HEADER - 10, class_right - 10, class_bottom - 10), [])
    routes = []
    for connector, ends, a, b in sorted(wanted, key=lambda w: (w[2] >= len(part_models)) + (w[3] >= len(part_models))):
        routes.append((connector, ends, a, b, router.route(a, b, False, False)))

    create = document.create
    diagram = create("UMLCompositeStructureDiagram", owner, attrs={"Name": name})
    try:
        view = create("UMLCompositeStructureDiagramView", diagram, "DiagramView")
        width, height = class_right - class_left, class_bottom - class_top
        shown = {slot: False for slot, _ in cls._compartment_slots(document.meta, "UMLClassView")}
        cls.add_box(document, view, classifier, "UMLClassView", (class_left, class_top), (width, height), shown)
        colors = {"LineColor": LINE_COLOR, "FillColor": FILL_COLOR}
        shapes = []
        for m, text, (l, t, r, b) in zip(part_models, texts, boxes):
            shape = create("UMLPartView", view, "OwnedViews",
                           attrs={**colors, "Left": l, "Top": t, "Width": r - l, "Height": b - t}, refs={"Model": m})
            compartment = create("UMLNameCompartmentView", shape, "NameCompartment")
            create("LabelView", compartment, "NameLabel", {"Text": text})
            create("LabelView", compartment, "StereotypeLabel", {"Visible": False})
            create("LabelView", compartment, "PropertyLabel", {"Visible": False})
            shapes.append(shape)
        for m, (l, t, r, b) in zip(port_models, boxes[len(part_models):]):
            side = port_place[m.guid][0]
            shape = create("UMLPortView", view, "OwnedViews",
                           attrs={**colors, "Left": l, "Top": t, "Width": r - l, "Height": b - t}, refs={"Model": m})
            # 이름은 테두리 바깥쪽 위에 둔다. 왼쪽 포트는 왼쪽 위(3/4 파이, 소스의 기본값), 오른쪽은 오른쪽 위.
            # Alpha 는 위쪽이 + 인 각도다(소스의 기본값 3/4 파이가 왼쪽 위). 라벨 전체가 테두리 밖에 오도록 잰다.
            text = m.name
            across, up = (label_width(text) / 2 + PORT // 2 + 4, LINE_HEIGHT / 2 + PORT // 2) if text else (14, 14)
            reach = round(math.hypot(across, up))
            angle = math.atan2(up, across)
            alpha = f"{math.pi - angle if side == 'left' else angle:.13f}"
            create("NodeLabelView", shape, "NameLabel",
                   {**({"Text": text} if text else {"Visible": False}), "Height": LINE_HEIGHT,
                    "Alpha": alpha, "Distance": reach}, {"Model": m})
            create("NodeLabelView", shape, "StereotypeLabel",
                   {"Visible": False, "Height": LINE_HEIGHT, "Alpha": alpha, "Distance": 35}, {"Model": m})
            create("NodeLabelView", shape, "PropertyLabel",
                   {"Visible": False, "Height": LINE_HEIGHT, "Alpha": "-2.35619449019234", "Distance": 20},
                   {"Model": m})
            shapes.append(shape)
        labels: list = []
        all_points = [r[4] for r in routes]
        for connector, ends, a, b, points in routes:
            line = create("UMLConnectorView", view, "OwnedViews",
                          attrs={**colors, "LineStyle": "lsRectilinear",
                                 "Points": ";".join(f"{x},{y}" for x, y in points)},
                          refs={"Model": connector, "Head": shapes[b], "Tail": shapes[a]})
            alpha, distance = HALF_PI, 15
            if connector.name:
                alpha, distance = act.polar(points, act.place_label(connector.name, points, boxes, labels,
                                                                    all_points, []))
            create("EdgeLabelView", line, "NameLabel",
                   {**({"Text": connector.name} if connector.name else {"Visible": False}),
                    "Alpha": alpha, "Distance": distance}, {"Model": connector})
            create("EdgeLabelView", line, "StereotypeLabel", {"Visible": False, "Alpha": HALF_PI, "Distance": 30},
                   {"Model": connector})
            create("EdgeLabelView", line, "PropertyLabel", {"Visible": False, "Alpha": "-" + HALF_PI, "Distance": 15},
                   {"Model": connector})
            for slot, alpha, distance, position, end in (
                    ("HeadRoleNameLabel", "-0.523598775598299", 30, "epHead", ends[1]),
                    ("TailRoleNameLabel", "0.523598775598299", 30, "epTail", ends[0]),
                    ("HeadMultiplicityLabel", "0.523598775598299", 25, "epHead", ends[1]),
                    ("TailMultiplicityLabel", "-0.523598775598299", 25, "epTail", ends[0])):
                text = end.name if "RoleName" in slot else end.attrs.get("Multiplicity", "")
                create("EdgeLabelView", line, slot,
                       {**({"Text": text} if text else {"Visible": False}), "Alpha": alpha, "Distance": distance,
                        "EdgePosition": position}, {"Model": end})
    except Exception:
        document.delete(diagram)
        raise
    notes = [f"연결자 '{c.name}' 은(는) 양 끝 중 그리지 않은 것이 있어 빠졌습니다." for c in skipped]
    untyped = [a.name for a in attributes if "Type_" not in a.refs and parts is None]
    if untyped:
        notes.append("종류(Type_)가 걸리지 않은 속성은 부품으로 그리지 않았습니다: " + ", ".join(untyped))
    return diagram, notes
