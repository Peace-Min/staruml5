#!/usr/bin/env python3
"""StarUML 5.0 협력 다이어그램(collaboration)을 통째로 만들고, 있는 것을 되읽는다.

시퀀스와 같은 "누가 누구에게 무엇을 보내는가" 목록을 받는다. 시퀀스는 순서를 세로 위치로 보이지만,
협력은 객체 사이의 연결선 위에 번호 붙은 메시지를 얹는다.

객체 기반 (StarUML 이 COM 자동화로 직접 만들어 저장한 파일에서 확인):

    패키지 > UMLCollaborationInstanceSet
      UMLObject (ParticipatingInstances), UMLLink > UMLLinkEnd x2 (ParticipatingLinks)
      UMLInteractionInstanceSet > UMLStimulus (Sender, Receiver, CommunicationLink) > 동작
        UMLCollaborationDiagram > UMLColObjectView, UMLLinkView, UMLColStimulusView (HostEdge -> 연결선)

역할 기반:

    패키지 > UMLCollaboration
      UMLClassifierRole (Base -> 클래스), UMLAssociationRole > UMLAssociationEndRole x2
      UMLInteraction > UMLMessage (Sender, Receiver, CommunicationConnection) > 동작
        UMLCollaborationRoleDiagram > UMLColClassifierRoleView, UMLAssociationRoleView, UMLColMessageView

메시지 화살은 연결선 가운데에서 (Alpha, Distance) 만큼 떨어진 곳에 길이 40 으로 그려진다. 화살의 방향은
보내는 쪽이 연결선의 첫째 끝이면 연결선 방향, 아니면 반대다(PUMLCustomColMessageView.CalcPosition).
메시지에 연결선을 걸지 않으면 StarUML 이 다이어그램을 열다 멈춘다(StarUML 로 확인). 그래서 늘 건다.

배치: 객체를 타원 위에 고르게 놓는다. 볼록한 자리에 놓인 상자 사이의 곧은 선은 다른 상자를 지나지 않는다.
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
ACTIONS = seq.ACTIONS

FLAVORS = {
    False: {"set": "UMLCollaborationInstanceSet", "set_name": "CollaborationInstanceSet",
            "interaction": "UMLInteractionInstanceSet", "interaction_name": "InteractionInstanceSet1",
            "interactions": "InteractionInstanceSets", "diagram": "UMLCollaborationDiagram",
            "participant": "UMLObject", "classifier": "Classifier", "box": "UMLColObjectView", "font": 4,
            "link": "UMLLink", "link_end": "UMLLinkEnd", "end_ref": "Instance", "link_view": "UMLLinkView",
            "message": "UMLStimulus", "messages": "ParticipatingStimuli", "via": "CommunicationLink",
            "arrow": "UMLColStimulusView"},
    True: {"set": "UMLCollaboration", "set_name": "Collaboration",
           "interaction": "UMLInteraction", "interaction_name": "Interaction1",
           "interactions": "Interactions", "diagram": "UMLCollaborationRoleDiagram",
           "participant": "UMLClassifierRole", "classifier": "Base", "box": "UMLColClassifierRoleView", "font": 1,
           "link": "UMLAssociationRole", "link_end": "UMLAssociationEndRole", "end_ref": "Participant",
           "link_view": "UMLAssociationRoleView",
           "message": "UMLMessage", "messages": "Messages", "via": "CommunicationConnection",
           "arrow": "UMLColMessageView"},
}

BOX_MIN = (70, 40)               # DEFAULT_COLOBJECT_WIDTH, HEIGHT
ARROW_HALF = 20                  # 화살 길이의 절반(CalcPosition 의 20)
LOOP = 40                        # 자기 연결선의 고리가 오른쪽으로 나가는 거리
GAP = 10                         # 연결선에서 메시지 화살까지
LEFT, TOP = 60, 60


def participant_label(name: str, classifier_name: str | None, roles: bool) -> str:
    """객체는 '이름 : 클래스'(PUMLColObjectView), 역할은 '/이름 : 클래스'(PUMLColClassifierRoleView, 이름이
    없으면 '/' 도 없다)."""
    head = ("/" + name if name else "") if roles else name
    return head + (" : " + classifier_name if classifier_name else "")


def _theta(p1, p2) -> float:
    """StarUML 의 GetTheta. 위쪽이 + 인 각도."""
    return math.atan2(-(p2[1] - p1[1]), p2[0] - p1[0])


def _away(p1, p2, centre) -> tuple[str, int]:
    """p1 에서 centre 까지를 p1 -> p2 기준의 (Alpha, Distance) 로 (GetPointAwayLine 의 역)."""
    dx, dy = centre[0] - p1[0], centre[1] - p1[1]
    alpha = math.atan2(-dy, dx) - _theta(p1, p2)
    alpha = math.atan2(math.sin(alpha), math.cos(alpha))
    return f"{alpha:.13f}", round(math.hypot(dx, dy))


def _border(box, toward) -> tuple[int, int]:
    """상자 가운데에서 toward 쪽으로 그은 선이 상자 테두리와 만나는 점."""
    l, t, r, b = box
    cx, cy = (l + r) / 2, (t + b) / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return round(cx), round(cy)
    scale = min((r - l) / 2 / abs(dx) if dx else math.inf, (b - t) / 2 / abs(dy) if dy else math.inf)
    return round(cx + dx * scale), round(cy + dy * scale)


def _middle(points):
    """연결선에서 메시지가 기대는 구간(CalcPosition 의 MidPointIndex)."""
    index = len(points) // 2 - (1 if len(points) % 2 == 0 else 0)
    return points[index], points[index + 1]


def _extent(width: float, height: float, nx: float, ny: float) -> float:
    """가운데에서 (nx, ny) 쪽으로 잰 직사각형의 반 두께."""
    return abs(nx) * width / 2 + abs(ny) * height / 2


def build_collaboration(document, owner, name: str, objects: list[dict], messages: list[dict],
                        links: list[dict] | None = None, resolve=None, roles: bool = False):
    """owner(패키지) 아래에 협력 다이어그램 하나를 만든다. (집합 요소, 알릴 말)을 돌려준다.

    objects:  [{"as": "a", "class": 요소 또는 경로, "name": "", "stereotype": ""}]
    messages: [{"from": "a", "to": "b", "name": "...", "kind": "call", "arguments": "", "return": "",
                "iteration": "", "branch": "", "operation": 연산}]  번호는 적은 순서다.
    links:    메시지가 없어도 그을 연결선 [{"from": "a", "to": "b"}]. 메시지가 오가는 쌍은 저절로 이어진다.
    roles:    True 면 역할 기반(UMLCollaboration, 분류자 역할)으로 만든다.
    """
    resolve = resolve or document.find
    kinds_ = FLAVORS[roles]
    if not objects:
        raise DocError("협력에는 객체가 하나 이상 있어야 합니다.")
    plan, order = [], {}
    for spec in objects:
        alias = spec.get("as")
        if not alias or alias in order:
            raise DocError(f"객체마다 서로 다른 \"as\" 가 필요합니다: {spec}")
        classifier = resolve(spec["class"]) if spec.get("class") else None
        if classifier is not None and not document.meta.is_a(classifier.type, "UMLClassifier"):
            raise DocError(f"객체 '{alias}' 의 class 는 클래스나 액터여야 합니다 (받은 것: {classifier.type}).")
        if classifier is None and not spec.get("name"):
            raise DocError(f"객체 '{alias}' 에는 class 나 name 중 하나가 있어야 합니다.")
        stereotype = spec.get("stereotype")
        if stereotype is None:
            stereotype = classifier.attrs.get("StereotypeName", "") if classifier is not None else ""
        label = participant_label(spec.get("name", ""), classifier.name if classifier is not None else None, roles)
        order[alias] = len(plan)
        plan.append({"name": spec.get("name", ""), "classifier": classifier, "stereotype": stereotype, "label": label,
                     "doc": spec.get("doc", "")})

    pairs: dict[tuple[int, int], int] = {}             # 정렬한 (작은 번호, 큰 번호) -> 연결선 번호
    link_list: list[tuple[int, int]] = []

    def link_of(a: int, b: int) -> int:
        key = (min(a, b), max(a, b))
        if key not in pairs:
            pairs[key] = len(link_list)
            link_list.append(key)
        return pairs[key]

    plan_messages = []
    for number, spec in enumerate(messages, 1):
        kind = spec.get("kind", "call")
        if kind not in ACTIONS:
            raise DocError(f"{number}번째 메시지의 kind 는 {', '.join(ACTIONS)} 중 하나여야 합니다.")
        for end in ("from", "to"):
            if spec.get(end) not in order:
                raise DocError(f"{number}번째 메시지의 {end} 가 objects 의 as 에 없습니다: {spec.get(end)!r}")
        operation = resolve(spec["operation"]) if spec.get("operation") else None
        if operation is not None and (kind != "call" or operation.type != "UMLOperation"):
            raise DocError(f"{number}번째 메시지: operation 은 kind 가 call 이고 연산일 때만 연결됩니다.")
        a, b = order[spec["from"]], order[spec["to"]]
        name_ = spec.get("name") or (operation.name if operation is not None else "")
        label = seq.message_label(number, kind, name_, operation.name if operation is not None else None,
                                  spec.get("return", ""), spec.get("iteration", ""), spec.get("branch", ""))
        plan_messages.append({"kind": kind, "from": a, "to": b, "name": name_, "operation": operation,
                              "label": label, "spec": spec, "link": link_of(a, b)})
    for spec in links or []:
        for end in ("from", "to"):
            if spec.get(end) not in order:
                raise DocError(f"links 의 {end} 가 objects 의 as 에 없습니다: {spec.get(end)!r}")
        link_of(order[spec["from"]], order[spec["to"]])

    # ---- 자리. 타원 위에 고르게. 상자가 크거나 많을수록 타원을 키운다.
    sizes = []
    for p in plan:
        width = label_width(p["label"], bold=roles) + 10
        if p["stereotype"]:
            width = max(width, label_width(f"<<{p['stereotype']}>>") + 10)
        sizes.append((max(BOX_MIN[0], int(math.ceil(width / 2)) * 2), BOX_MIN[1]))
    count = len(plan)
    widest = max(w for w, _ in sizes)
    longest = max([label_width(m["label"]) for m in plan_messages] or [0])
    per_link = defaultdict(int)
    for m in plan_messages:
        per_link[m["link"]] += 1
    stack = max(per_link.values() or [0])
    gap = widest + (longest + 60) * max(stack, 1) // 2 + 50    # 이웃한 두 상자 사이에 둘 거리
    if count == 1:
        centres = [(LEFT + widest / 2, TOP + 60)]
    elif count == 2:
        centres = [(0, 0), (gap + widest, 0)]
    else:
        radius = (gap + widest) / (2 * math.sin(math.pi / count))
        centres = [(radius * math.cos(math.pi + 2 * math.pi * k / count),
                    0.75 * radius * math.sin(math.pi + 2 * math.pi * k / count)) for k in range(count)]
    min_x = min(cx - w / 2 for (cx, _), (w, _) in zip(centres, sizes))
    min_y = min(cy - h / 2 for (_, cy), (_, h) in zip(centres, sizes))
    room_top = 40                                      # 위쪽 연결선의 메시지가 들어갈 자리
    boxes = []
    for (cx, cy), (w, h) in zip(centres, sizes):
        left = round(cx - w / 2 - min_x + LEFT)
        top = round(cy - h / 2 - min_y + TOP + room_top)
        boxes.append((left, top, left + w, top + h))

    # ---- 연결선의 점. 첫째 끝(작은 번호)에서 둘째 끝으로 긋는다.
    link_points = []
    for a, b in link_list:
        if a == b:
            l, t, r, bottom = boxes[a]
            upper, lower = t + (bottom - t) // 4, bottom - (bottom - t) // 4
            link_points.append([(r, upper), (r + LOOP, upper), (r + LOOP, lower), (r, lower)])
        else:
            ca = ((boxes[a][0] + boxes[a][2]) / 2, (boxes[a][1] + boxes[a][3]) / 2)
            cb = ((boxes[b][0] + boxes[b][2]) / 2, (boxes[b][1] + boxes[b][3]) / 2)
            link_points.append([_border(boxes[a], cb), _border(boxes[b], ca)])

    # ---- 메시지 화살과 라벨. 연결선 방향으로 가는 메시지는 진행 방향의 왼쪽(가로선이면 위)에, 거꾸로 가는
    # 메시지는 오른쪽에 둔다. 같은 쪽에 여럿이면 연결선을 따라 나란히 놓는다. 라벨은 화살 바깥에 둔다.
    placed: list = [None] * len(plan_messages)
    groups = defaultdict(list)                         # (연결선, 쪽) -> 메시지 번호
    for k, m in enumerate(plan_messages):
        groups[(m["link"], 0 if m["from"] == link_list[m["link"]][0] else 1)].append(k)
    for (n, side), members in groups.items():
        p1, p2 = _middle(link_points[n])
        mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        length = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) or 1
        ux, uy = (p2[0] - p1[0]) / length, (p2[1] - p1[1]) / length
        nx, ny = (uy, -ux) if side == 0 else (-uy, ux)
        def _widest(k):
            m, spec = plan_messages[k], plan_messages[k]["spec"]
            st = f"<<{m['kind']}>>" if m["kind"] in ("create", "destroy") else \
                f"<<{spec['stereotype']}>>" if spec.get("stereotype") else ""
            return max(label_width(m["label"]), label_width(st) if st else 0)
        widths = [label_width(plan_messages[k]["label"]) for k in members]
        spans_w = [_widest(k) for k in members]
        # 연결선 방향으로 잰 한 메시지의 몫. 화살(40)과 라벨 중 긴 쪽에 틈을 더한다.
        spans = [max(2 * ARROW_HALF, w * abs(ux) + 2 * LINE_HEIGHT * abs(uy)) + 12 for w in spans_w]
        total = sum(spans)
        along = -total / 2
        for k, width, span in zip(members, widths, spans):
            m = plan_messages[k]
            shift = along + span / 2
            along += span
            # 화살 상자(기울어진 선이면 40 x 40 안쪽의 사각형)가 연결선에 닿지 않을 만큼 띄운다.
            away = max(GAP, _extent(2 * ARROW_HALF * abs(ux), 2 * ARROW_HALF * abs(uy), nx, ny) + 4)
            centre = (mid[0] + ux * shift + nx * away, mid[1] + uy * shift + ny * away)
            reach = _extent(width, LINE_HEIGHT, nx, ny) + _extent(2 * ARROW_HALF * abs(ux), 2 * ARROW_HALF * abs(uy),
                                                                  nx, ny) + 4
            dx, dy = centre[0] - mid[0], centre[1] - mid[1]
            arrow_alpha = math.atan2(-dy, dx) - _theta(p1, p2)
            arrow_alpha = f"{math.atan2(math.sin(arrow_alpha), math.cos(arrow_alpha)):.13f}"
            # 라벨은 화살 상자의 가운데에서 (Distance, Alpha) 떨어진 곳에 놓인다. 이때 Alpha 는 화살 방향과
            # 상관없는 절대 각도(위쪽이 +)다. CalcPosition 의 계산은 라벨 자신의 배치가 덮어쓴다(StarUML 로 잼).
            label_alpha = f"{math.atan2(-ny, nx):.13f}"
            spec = m["spec"]
            stereotype = (f"<<{m['kind']}>>" if m["kind"] in ("create", "destroy")
                          else f"<<{spec['stereotype']}>>" if spec.get("stereotype") else "")
            # 스테레오타입 라벨은 이름 라벨보다 한 칸 더 바깥에 둔다.
            outer = reach + _extent(width, LINE_HEIGHT, nx, ny) + _extent(label_width(stereotype), LINE_HEIGHT, nx, ny) + 2 \
                if stereotype else reach + LINE_HEIGHT + 2
            placed[k] = (arrow_alpha, round(math.hypot(dx, dy)), label_alpha, round(reach), width,
                         stereotype, round(outer))

    # ---- 만들기
    create = document.create
    instance_set = create(kinds_["set"], owner, attrs={"Name": seq._unique_name(owner, kinds_["set_name"])})
    try:
        interaction = create(kinds_["interaction"], instance_set, attrs={"Name": kinds_["interaction_name"]})
        diagram = create(kinds_["diagram"], interaction, attrs={"Name": name})
        view = create(kinds_["diagram"] + "View", diagram, "DiagramView")
        colors = {"LineColor": LINE_COLOR, "FillColor": FILL_COLOR}
        participants, shapes = [], []
        for p, (l, t, r, b) in zip(plan, boxes):
            attrs = {"Name": p["name"], "StereotypeName": p["stereotype"]}
            if p.get("doc"):
                attrs["Documentation"] = p["doc"]
            refs = {kinds_["classifier"]: p["classifier"]} if p["classifier"] is not None else {}
            model = create(kinds_["participant"], instance_set, attrs=attrs, refs=refs)
            shape = create(kinds_["box"], view, "OwnedViews",
                           attrs={**colors, "Left": l, "Top": t, "Width": r - l, "Height": b - t}, refs={"Model": model})
            compartment = create("UMLNameCompartmentView", shape, "NameCompartment")
            create("LabelView", compartment, "NameLabel", {"FontStyle": kinds_["font"], "Text": p["label"]})
            create("LabelView", compartment, "StereotypeLabel",
                   {"Text": f"<<{p['stereotype']}>>"} if p["stereotype"] else {"Visible": False})
            create("LabelView", compartment, "PropertyLabel", {"Visible": False})
            if not roles:
                create("UMLSlotCompartmentView", shape, "SlotCompartment", {"Visible": False}, {"Model": model})
            participants.append(model)
            shapes.append(shape)

        link_models, link_views = [], []
        for (a, b), points in zip(link_list, link_points):
            link = create(kinds_["link"], instance_set)
            ends = [create(kinds_["link_end"], link, attrs={}, refs={kinds_["end_ref"]: participants[x]}) for x in (a, b)]
            style = {"LineStyle": "lsRectilinear"} if a == b else {}
            line = create(kinds_["link_view"], view, "OwnedViews",
                          attrs={**colors, **style, "Points": ";".join(f"{x},{y}" for x, y in points)},
                          refs={"Model": link, "Head": shapes[b], "Tail": shapes[a]})
            for slot, alpha, distance in (("NameLabel", HALF_PI, 15), ("StereotypeLabel", HALF_PI, 30),
                                          ("PropertyLabel", "-" + HALF_PI, 15)):
                create("EdgeLabelView", line, slot, {"Visible": False, "Alpha": alpha, "Distance": distance},
                       {"Model": link})
            if roles:
                for slot, alpha, distance, position, end in (
                        ("HeadRoleNameLabel", "-0.523598775598299", 30, "epHead", ends[1]),
                        ("TailRoleNameLabel", "0.523598775598299", 30, "epTail", ends[0]),
                        ("HeadMultiplicityLabel", "0.523598775598299", 25, "epHead", ends[1]),
                        ("TailMultiplicityLabel", "-0.523598775598299", 25, "epTail", ends[0]),
                        ("HeadPropertyLabel", "-0.785398163397448", 40, "epHead", ends[1]),
                        ("TailPropertyLabel", "0.785398163397448", 40, "epTail", ends[0])):
                    create("EdgeLabelView", line, slot, {"Visible": False, "Alpha": alpha, "Distance": distance,
                                                         "EdgePosition": position}, {"Model": end})
                for slot, end in (("HeadQualifierCompartment", ends[1]), ("TailQualifierCompartment", ends[0])):
                    create("UMLQualifierCompartmentView", line, slot,
                           {"Visible": False, "Left": -1000, "Top": -1000, "Width": 50, "Height": 8}, {"Model": end})
            else:
                for slot, alpha, position, end in (("HeadEndLabel", "-0.523598775598299", "epHead", ends[1]),
                                                   ("TailEndLabel", "0.523598775598299", "epTail", ends[0])):
                    create("EdgeLabelView", line, slot, {"Visible": False, "Alpha": alpha, "Distance": 30,
                                                         "EdgePosition": position, "Text": "+"}, {"Model": end})
            link_models.append(link)
            link_views.append(line)

        for m, (arrow_alpha, arrow_distance, label_alpha, label_distance, width, stereotype, outer) in zip(
                plan_messages, placed):
            spec, kind = m["spec"], m["kind"]
            message = create(kinds_["message"], interaction, attrs={
                "Name": m["name"], "Arguments": spec.get("arguments", ""), "Return": spec.get("return", ""),
                "Iteration": spec.get("iteration", ""), "Branch": spec.get("branch", ""),
                "StereotypeName": spec.get("stereotype", ""),
                **({"Documentation": spec["doc"]} if spec.get("doc") else {}),
            }, refs={"Sender": participants[m["from"]], "Receiver": participants[m["to"]],
                     kinds_["via"]: link_models[m["link"]]})
            create(ACTIONS[kind], message, "Action",
                   refs={"Operation": m["operation"]} if m["operation"] is not None else None)
            arrow = create(kinds_["arrow"], view, "OwnedViews", attrs={
                **colors, "Width": 40, "Height": 5, "Alpha": arrow_alpha, "Distance": arrow_distance,
            }, refs={"Model": message, "HostEdge": link_views[m["link"]]})
            create("NodeLabelView", arrow, "NameLabel", {"Width": width, "Height": LINE_HEIGHT,
                                                         "Alpha": label_alpha, "Distance": label_distance,
                                                         "Text": m["label"]}, {"Model": message})
            create("NodeLabelView", arrow, "StereotypeLabel",
                   {**({"Text": stereotype} if stereotype else {"Visible": False}), "Height": LINE_HEIGHT,
                    "Alpha": label_alpha, "Distance": outer}, {"Model": message})
            create("NodeLabelView", arrow, "PropertyLabel",
                   {"Visible": False, "Height": LINE_HEIGHT, "Alpha": HALF_PI, "Distance": 10}, {"Model": message})
    except Exception:
        document.delete(instance_set)
        raise
    return instance_set, []


# --------------------------------------------------------------------------- 되읽기

PARTICIPANT_SLOTS = ('Views', 'SendingStimuli', 'ReceivingStimuli', 'LinkEnds', 'Associations', 'SenderClientMessages', 'ReceiverClientMessages', 'AssociationEndRoles', 'Slots', 'AvailableContents', 'AvailableFeatures', 'Messages1', 'Messages2', 'Activators', 'Predecessors', 'Successors')
MESSAGE_ATTRS = ("Arguments", "Return", "Iteration", "Branch")


def _keep_doc(entry: dict, element, label: str, refs=(), slots=()) -> list[str]:
    """설명은 entry 에 담고(스테레오타입은 호출한 쪽이 따로 정한다), 다시 만들면 잃을 값의 이름을 돌려준다."""
    found: dict = {}
    lost = sys.modules["staruml5_doc"].carry(found, element, label, attrs=MESSAGE_ATTRS, slots=slots, refs=refs)
    if found.get("doc"):
        entry["doc"] = found["doc"]
    return lost


def describe_collaborations(document) -> list[dict]:
    """파일에 있는 협력 다이어그램을 collaboration 편집과 같은 형식으로 되읽는다."""
    kinds_of = {v: k for k, v in ACTIONS.items()}
    result = []
    by_set = {f["set"]: (roles, f) for roles, f in FLAVORS.items()}
    for owner_set in document.elements():
        if owner_set.type not in by_set:
            continue
        roles, kinds_ = by_set[owner_set.type]
        for interaction in owner_set.cols.get(kinds_["interactions"], []):
            for diagram in interaction.cols.get("OwnedDiagrams", []):
                view = diagram.owned.get("DiagramView")
                if diagram.type != kinds_["diagram"] or view is None:
                    continue
                aliases, objects, unread, lost = {}, [], defaultdict(int), []
                shown = set()
                for box in view.cols.get("OwnedViews", []):
                    if box.type != kinds_["box"] or "Model" not in box.refs:
                        continue
                    model = document.index[box.refs["Model"].guid]
                    aliases[model.guid] = f"o{len(objects) + 1}"
                    one = {"as": aliases[model.guid]}
                    link = model.refs.get(kinds_["classifier"])
                    classifier = document.index.get(link.guid) if link is not None else None
                    if classifier is not None:
                        one["class"] = f"guid:{classifier.guid}"
                        one["class_name"] = document.qualified_name(classifier)
                    if model.name or classifier is None:
                        one["name"] = model.name
                    if model.attrs.get("StereotypeName", "") != (classifier.attrs.get("StereotypeName", "")
                                                                 if classifier is not None else ""):
                        one["stereotype"] = model.attrs.get("StereotypeName", "")
                    lost += _keep_doc(one, model, model.name or one.get("class_name", one["as"]),
                                      refs=("Classifier", "Base"), slots=PARTICIPANT_SLOTS)
                    objects.append(one)
                for v in view.cols.get("OwnedViews", []):
                    if v.type == kinds_["arrow"] and "Model" in v.refs:
                        shown.add(v.refs["Model"].guid)
                msgs = []
                for message in interaction.cols.get(kinds_["messages"], []):
                    if message.guid not in shown:
                        continue
                    ends = [message.refs.get("Sender"), message.refs.get("Receiver")]
                    action = message.owned.get("Action")
                    if None in ends or any(e.guid not in aliases for e in ends) or action is None \
                            or action.type not in kinds_of:
                        unread["messages"] += 1
                        continue
                    one = {"from": aliases[ends[0].guid], "to": aliases[ends[1].guid], "name": message.name,
                           "kind": kinds_of[action.type]}
                    for key, attr in (("arguments", "Arguments"), ("return", "Return"), ("iteration", "Iteration"),
                                      ("branch", "Branch"), ("stereotype", "StereotypeName")):
                        if message.attrs.get(attr):
                            one[key] = message.attrs[attr]
                    if "Operation" in action.refs:
                        one["operation"] = f"guid:{action.refs['Operation'].guid}"
                    lost += _keep_doc(one, message, message.name, slots=("Views", "Action"),
                                      refs=("Sender", "Receiver", "Activator", "CommunicationLink",
                                            "CommunicationConnection"))
                    lost += _keep_doc({}, action, f"{message.name} 동작", refs=("Operation", "Signal"))
                    msgs.append(one)
                talk = {tuple(sorted((m["from"], m["to"]))) for m in msgs}
                links = []
                for v in view.cols.get("OwnedViews", []):
                    if v.type == kinds_["link_view"] and "Head" in v.refs and "Tail" in v.refs:
                        boxes = {b.guid: b for b in view.cols.get("OwnedViews", [])}
                        ends = []
                        for side in ("Tail", "Head"):
                            box = boxes.get(v.refs[side].guid)
                            model = box.refs.get("Model") if box is not None else None
                            ends.append(aliases.get(model.guid) if model is not None else None)
                        if None not in ends and tuple(sorted(ends)) not in talk:
                            links.append({"from": ends[0], "to": ends[1]})
                other = [v for v in view.cols.get("OwnedViews", [])
                         if v.type not in (kinds_["box"], kinds_["arrow"], kinds_["link_view"])]
                if other:
                    unread["other_views"] += len(other)
                if lost:
                    unread["attributes"] = lost
                unread.update(sys.modules["staruml5_seq"].set_losses(document, owner_set, diagram))
                result.append({
                    "op": "collaboration_role" if roles else "collaboration",
                    "set": f"guid:{owner_set.guid}", "in": document.qualified_name(owner_set.parent),
                    "name": diagram.name, "objects": objects, "messages": msgs, "links": links,
                    "not_read": dict(unread),
                })
    return result
