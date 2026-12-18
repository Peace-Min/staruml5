#!/usr/bin/env python3
"""StarUML 5.0 상태 다이어그램(statechart)을 통째로 만들고, 있는 것을 되읽는다.

파일에 들어가는 구조 (StarUML 이 COM 자동화로 직접 만들어 저장한 파일에서 확인):

    패키지 (또는 클래스)
      UMLStateMachine (Behaviors, Context -> 패키지)
        UMLCompositeState 'TOP' (Top)
          UMLCompositeState      일반 상태. EntryActions, DoActivities, ExitActions 에 UMLUninterpretedAction
          UMLPseudostate         시작, 선택, 접합, 이력, 갈래와 합류 (PseudostateKind 로 가른다)
          UMLFinalState
        UMLTransition (Transitions; Source, Target, GuardCondition)
          Triggers: UMLSignalEvent, UMLCallEvent, UMLTimeEvent, UMLChangeEvent
          Effects:  UMLUninterpretedAction
        UMLStatechartDiagram > UMLStatechartDiagramView
          UMLStateView (이름 칸 + 내부 동작 칸), UMLPseudostateView, UMLFinalStateView, UMLTransitionView

배치와 선 긋기는 액티비티와 같은 것을 쓴다. 자기 자신으로 가는 전이는 상자 오른쪽에 고리로 그린다.
"""
from __future__ import annotations

import importlib.util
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


act = _load("staruml5_activity")
DocError = _load("staruml5_doc").DocError
label_width, LINE_HEIGHT = act.label_width, act.LINE_HEIGHT
LINE_COLOR, FILL_COLOR, HALF_PI = act.LINE_COLOR, act.FILL_COLOR, act.HALF_PI

# kind -> (모델 종류, 상자 종류, PseudostateKind, 크기). 크기가 None 이면 이름과 동작으로 잰다.
KINDS = {
    "state": ("UMLCompositeState", "UMLStateView", None, None),
    "initial": ("UMLPseudostate", "UMLPseudostateView", "pkInitial", (20, 20)),
    "final": ("UMLFinalState", "UMLFinalStateView", None, (26, 26)),
    "choice": ("UMLPseudostate", "UMLPseudostateView", "pkChoice", (15, 15)),
    "junction": ("UMLPseudostate", "UMLPseudostateView", "pkJunction", (15, 15)),
    "shallow_history": ("UMLPseudostate", "UMLPseudostateView", "pkShallowHistory", (26, 26)),
    "deep_history": ("UMLPseudostate", "UMLPseudostateView", "pkDeepHistory", (26, 26)),
    "fork": ("UMLPseudostate", "UMLPseudostateView", "pkSynchronization", (act.BAR_LENGTH, act.BAR_THICK)),
    "join": ("UMLPseudostate", "UMLPseudostateView", "pkSynchronization", (act.BAR_LENGTH, act.BAR_THICK)),
}
TRIGGERS = {"signal": "UMLSignalEvent", "call": "UMLCallEvent", "time": "UMLTimeEvent", "change": "UMLChangeEvent"}
ACTION_SLOTS = (("entry", "EntryActions", "EntryState"), ("do", "DoActivities", "DoActivityState"),
                ("exit", "ExitActions", "ExitState"))

STATE_MIN = (80, 40)                    # DEFAULT_STATE_WIDTH, HEIGHT. StarUML 이 처음 놓는 크기다.
MARGIN, TOP_BOTTOM, INTERVAL = 5, 4, 2  # COMPARTMENT_*_MARGIN, 칸 사이
LOOP = 30                               # 자기 전이 고리가 상자 오른쪽으로 나가는 거리


def _names(value) -> list[str]:
    if value is None or value == "":
        return []
    return [value] if isinstance(value, str) else [str(v) for v in value]


def transition_text(name: str, triggers: list[str], guard: str, effects: list[str]) -> str:
    """전이 라벨의 글자. PUMLTransitionView.Update 와 같게 만든다(끝의 빈칸까지)."""
    text = ", ".join(triggers) + (" " if triggers else "")
    if guard:
        text += f"[ {guard} ] "
    if effects:
        text += "/ " + ", ".join(effects)
    if not text:
        return name
    return f"{name} : {text}" if name else text


def action_lines(spec: dict) -> list[str]:
    """상태 상자의 내부 동작 칸에 나오는 줄. 순서는 entry, do, exit 이다."""
    return [f"{word}/{n}" for word, _, _ in ACTION_SLOTS for n in _names(spec.get(word))]


def state_size(name: str, stereotype: str, lines: list[str]) -> tuple[int, int]:
    """일반 상태 상자의 크기. 이름은 굵지 않다. 내부 동작 칸은 비어도 그려진다."""
    width = label_width(name)
    height = LINE_HEIGHT
    if stereotype:
        width = max(width, label_width(f"<<{stereotype}>>"))
        height += LINE_HEIGHT
    width += 2 * MARGIN
    height += 2 * TOP_BOTTOM + INTERVAL
    if lines:
        width = max(width, max(label_width(line) for line in lines) + 2 * MARGIN)
    height += len(lines) * LINE_HEIGHT + 2 * TOP_BOTTOM + INTERVAL
    return max(width, STATE_MIN[0]), max(height, STATE_MIN[1])


def _check(states, transitions):
    if not states:
        raise DocError("states 에 상태를 적어야 합니다.")
    index: dict[str, int] = {}
    for spec in states:
        alias, kind = spec.get("as"), spec.get("kind", "state")
        if not alias or alias in index:
            raise DocError(f"상태마다 서로 다른 \"as\" 가 필요합니다: {spec}")
        if kind not in KINDS:
            raise DocError(f"모르는 상태 종류입니다: {kind!r} ({', '.join(KINDS)} 중 하나)")
        if kind == "state" and not spec.get("name"):
            raise DocError(f"상태 '{alias}' 에는 name 이 있어야 합니다.")
        if kind != "state" and any(spec.get(word) for word, _, _ in ACTION_SLOTS):
            raise DocError(f"'{alias}' 는 {kind} 라서 entry, do, exit 를 가질 수 없습니다.")
        index[alias] = len(index)
    pairs = []
    for spec in transitions:
        for end in ("from", "to"):
            if spec.get(end) not in index:
                raise DocError(f"전이가 없는 상태를 가리킵니다: {spec.get(end)!r}")
        trigger_kind = spec.get("trigger_kind", "signal")
        if trigger_kind not in TRIGGERS:
            raise DocError(f"trigger_kind 는 {', '.join(TRIGGERS)} 중 하나여야 합니다: {trigger_kind!r}")
        pairs.append((index[spec["from"]], index[spec["to"]]))
    return pairs


def _loop_points(box) -> list[tuple[int, int]]:
    """자기 전이의 고리. 상자 오른쪽 변의 위쪽에서 나가 아래쪽으로 들어온다."""
    l, t, r, b = box
    upper, lower = t + (b - t) // 4, b - (b - t) // 4
    return [(r, upper), (r + LOOP, upper), (r + LOOP, lower), (r, lower)]


def build_statechart(document, owner, name: str, states: list[dict], transitions: list[dict]):
    """owner 아래에 상태 다이어그램 하나를 만든다. (다이어그램 요소, 알릴 말 목록)을 돌려준다.

    owner 가 패키지나 클래스면 UMLStateMachine 을 새로 만들고(Context 는 owner), UMLStateMachine 이면
    그 안에 다이어그램만 더한다.
    """
    pairs = _check(states, transitions)
    kinds = [spec.get("kind", "state") for spec in states]
    names = [spec.get("name", "") for spec in states]
    lines = [action_lines(spec) for spec in states]
    sizes = [KINDS[k][3] or state_size(n, spec.get("stereotype", ""), ls)
             for k, n, spec, ls in zip(kinds, names, states, lines)]
    texts = [transition_text(spec.get("name", ""), _names(spec.get("trigger")), spec.get("guard", ""),
                             _names(spec.get("effect"))) for spec in transitions]

    # 자기 전이는 배치에서 빼고, 고리와 라벨이 들어갈 자리를 오른쪽에 비워 둔다.
    room: dict[int, int] = {}
    for (a, b), text in zip(pairs, texts):
        if a == b:
            room[a] = max(room.get(a, 0), LOOP + 6 + (label_width(text) if text else 0) + 10)
    others = [n for n, (a, b) in enumerate(pairs) if a != b]
    below: dict[int, int] = {}
    for n in others:
        if texts[n]:
            a = pairs[n][0]
            below[a] = max(below.get(a, 0), label_width(texts[n]))
    layout_kinds = ["initial" if k == "initial" else k if k in act.BARS else "state" for k in kinds]
    boxes, routes, _, _ = act.lay_out(layout_kinds, names, [pairs[n] for n in others], [0] * len(states), [],
                                      sizes=sizes, room=room, below=below)
    points_of = {}
    for n, route in zip(others, routes):
        points_of[n] = route
    for n, (a, b) in enumerate(pairs):
        if a == b:
            points_of[n] = _loop_points(boxes[a])

    create = document.create
    made_before = set(document.index)
    reuse = owner.type == "UMLStateMachine"
    try:
        machine = owner if reuse else create("UMLStateMachine", owner, attrs={"Name": name}, force=True)
        top = machine.owned.get("Top") or create("UMLCompositeState", machine, "Top", attrs={"Name": "TOP"})
        models = []
        for spec, kind in zip(states, kinds):
            type_name, _, pseudo, _ = KINDS[kind]
            attrs = {"Name": spec["name"]} if spec.get("name") else {}
            if pseudo:
                attrs["PseudostateKind"] = pseudo
            if spec.get("stereotype"):
                attrs["StereotypeName"] = spec["stereotype"]
            if spec.get("doc"):
                attrs["Documentation"] = spec["doc"]
            model = create(type_name, top, "Subvertices", attrs=attrs, force=True)
            for word, slot, _ in ACTION_SLOTS:
                for action in _names(spec.get(word)):
                    create("UMLUninterpretedAction", model, slot, attrs={"Name": action}, force=True)
            models.append(model)
        made = []
        for spec, (a, b) in zip(transitions, pairs):
            attrs = {}
            if spec.get("name"):
                attrs["Name"] = spec["name"]
            if spec.get("guard"):
                attrs["GuardCondition"] = spec["guard"]
            if spec.get("stereotype"):
                attrs["StereotypeName"] = spec["stereotype"]
            if spec.get("doc"):
                attrs["Documentation"] = spec["doc"]
            transition = create("UMLTransition", machine, "Transitions", attrs=attrs,
                                refs={"Source": models[a], "Target": models[b]}, force=True)
            for effect in _names(spec.get("effect")):
                create("UMLUninterpretedAction", transition, "Effects", attrs={"Name": effect}, force=True)
            for trigger in _names(spec.get("trigger")):
                create(TRIGGERS[spec.get("trigger_kind", "signal")], transition, "Triggers",
                       attrs={"Name": trigger}, force=True)
            made.append(transition)

        diagram = create("UMLStatechartDiagram", machine, attrs={"Name": name})
        view = create("UMLStatechartDiagramView", diagram, "DiagramView")
        colors = {"LineColor": LINE_COLOR, "FillColor": FILL_COLOR}
        shapes = []
        for model, kind, (l, t, r, b) in zip(models, kinds, boxes):
            shape = create(KINDS[kind][1], view, "OwnedViews",
                           attrs={**colors, "Left": l, "Top": t, "Width": r - l, "Height": b - t},
                           refs={"Model": model})
            if kind == "state":
                compartment = create("UMLNameCompartmentView", shape, "NameCompartment")
                create("LabelView", compartment, "NameLabel", {"Text": model.name})
                stereotype = model.attrs.get("StereotypeName", "")
                create("LabelView", compartment, "StereotypeLabel",
                       {"Text": f"<<{stereotype}>>"} if stereotype else {"Visible": False})
                create("LabelView", compartment, "PropertyLabel", {"Visible": False})
                create("UMLInternalTransitionCompartmentView", shape, "InternalTransitionCompartment",
                       refs={"Model": model})
            shapes.append(shape)

        labels: list = []
        all_routes = [points_of[n] for n in range(len(pairs))]
        for n, (spec, transition, (a, b), text) in enumerate(zip(transitions, made, pairs, texts)):
            points = points_of[n]
            line = create("UMLTransitionView", view, "OwnedViews",
                          attrs={**colors, "LineStyle": "lsRectilinear",
                                 "Points": ";".join(f"{x},{y}" for x, y in points)},
                          refs={"Model": transition, "Head": shapes[b], "Tail": shapes[a]})
            alpha, distance = HALF_PI, 15
            if text:
                if a == b:
                    x = points[1][0] + 6 + label_width(text) / 2
                    centre = (x, (points[1][1] + points[2][1]) / 2)
                    labels.append((x - label_width(text) / 2, centre[1] - LINE_HEIGHT / 2,
                                   x + label_width(text) / 2, centre[1] + LINE_HEIGHT / 2))
                else:
                    centre = act.place_label(text, points, boxes, labels, all_routes, [])
                alpha, distance = act.polar(points, centre)
            create("EdgeLabelView", line, "NameLabel",
                   {**({"Text": text} if text else {"Visible": False}), "Alpha": alpha, "Distance": distance},
                   {"Model": transition})
            stereotype = transition.attrs.get("StereotypeName", "")
            create("EdgeLabelView", line, "StereotypeLabel",
                   {**({"Text": f"<<{stereotype}>>"} if stereotype else {"Visible": False}),
                    "Alpha": HALF_PI, "Distance": 30}, {"Model": transition})
            create("EdgeLabelView", line, "PropertyLabel", {"Visible": False, "Alpha": "-" + HALF_PI, "Distance": 15},
                   {"Model": transition})
    except Exception:
        for el in [e for e in list(document.elements()) if e.guid not in made_before]:
            if el.guid in document.index:
                document.delete(el)
        raise

    notes = []
    for spec, kind in zip(states, kinds):
        if kind != "state" and spec.get("name"):
            notes.append(f"'{spec['name']}' 은(는) 모델에만 이름이 남고 그림에는 나오지 않습니다"
                         f"(StarUML 은 {kind} 의 이름을 그리지 않습니다).")
    for i, spec in enumerate(states):
        outs = [t for t, (a, _) in zip(transitions, pairs) if a == i]
        if kinds[i] == "choice" and len(outs) > 1 and any(not t.get("guard") for t in outs):
            notes.append(f"선택 '{spec['as']}' 에서 나가는 전이 중 조건(guard)이 없는 것이 있습니다.")
    if not any(k == "initial" for k in kinds):
        notes.append("시작(initial) 상태가 없습니다.")
    touched = {i for pair in pairs for i in pair}
    loose = [spec["as"] for i, spec in enumerate(states) if i not in touched and len(states) > 1]
    if loose:
        notes.append("어떤 전이와도 이어지지 않은 상태가 있습니다: " + ", ".join(loose))
    return diagram, notes


# --------------------------------------------------------------------------- 되읽기

def describe_statecharts(document) -> list[dict]:
    """파일에 있는 상태 다이어그램을 statechart 편집과 같은 형식으로 되읽는다."""
    kind_of = {}
    for kind, (type_name, _, pseudo, _) in KINDS.items():
        kind_of.setdefault((type_name, pseudo), kind)
    result = []
    for diagram in [e for e in document.elements() if e.type == "UMLStatechartDiagram"]:
        view = diagram.owned.get("DiagramView")
        views = list(view.cols.get("OwnedViews", [])) if view is not None else []
        model = lambda v: document.index.get(v.refs["Model"].guid) if "Model" in v.refs else None
        states, transitions, unread, alias, lost = [], [], defaultdict(int), {}, []
        carry = sys.modules["staruml5_doc"].carry
        for v in sorted((v for v in views if "Head" not in v.refs), key=lambda v: (act._rect(v)[1], act._rect(v)[0])):
            m = model(v)
            kind = kind_of.get((m.type, m.attrs.get("PseudostateKind"))) if m is not None else None
            if kind is None:
                unread[m.type if m is not None else v.type] += 1
                continue
            alias[v.guid] = f"s{len(alias) + 1}"
            one = {"as": alias[v.guid], "kind": kind}
            if m.name and kind == "state":
                one["name"] = m.name
                for word, slot, _ in ACTION_SLOTS:
                    found = [a.name for a in m.cols.get(slot, [])]
                    if found:
                        one[word] = found if len(found) > 1 else found[0]
            if kind == "state" and m.cols.get("Subvertices"):
                unread["상태 안의 하위 상태"] += len(m.cols["Subvertices"])
            lost += carry(one, m, m.name or kind, attrs=("PseudostateKind",),
                          slots=("Incomings", "Outgoings", "Views", "Subvertices", "EntryActions", "DoActivities",
                                 "ExitActions"))
            for word, slot, _ in ACTION_SLOTS:
                for action in m.cols.get(slot, []):
                    lost += carry({}, action, f"{m.name} {word}/{action.name}")
            states.append(one)
        for v in (v for v in views if "Head" in v.refs):
            m = model(v)
            tail, head = alias.get(v.refs["Tail"].guid), alias.get(v.refs["Head"].guid)
            if m is None or m.type != "UMLTransition" or tail is None or head is None:
                unread[m.type if m is not None else v.type] += 1
                continue
            one = {"from": tail, "to": head}
            triggers = m.cols.get("Triggers", [])
            if triggers:
                names = [t.name for t in triggers]
                one["trigger"] = names if len(names) > 1 else names[0]
                kind = next((k for k, t in TRIGGERS.items() if t == triggers[0].type), None)
                if kind and kind != "signal":
                    one["trigger_kind"] = kind
            if m.attrs.get("GuardCondition"):
                one["guard"] = m.attrs["GuardCondition"]
            effects = [e.name for e in m.cols.get("Effects", [])]
            if effects:
                one["effect"] = effects if len(effects) > 1 else effects[0]
            if m.name:
                one["name"] = m.name
            label = f"{tail} -> {head}"
            lost += carry(one, m, label, attrs=("GuardCondition",), slots=("Views", "Triggers", "Effects"),
                          refs=("Source", "Target"))
            for part in triggers + m.cols.get("Effects", []):
                lost += carry({}, part, f"{label} {part.name}")
            if len({t.type for t in triggers}) > 1:
                unread["사건 종류가 섞인 전이"] += 1
            transitions.append(one)
        top = {"delete": {"op": "delete", "target": f"guid:{diagram.guid}", "with_contents": True},
               "in": f"guid:{diagram.parent.guid}", "name": diagram.name}
        lost += carry(top, diagram, diagram.name, slots=("DiagramView",))
        if lost:
            unread["attributes"] = lost
        unread.update(act.rebuild_losses(document, diagram))
        result.append({**top, "states": states, "transitions": transitions, "not_read": dict(unread)})
    return result
