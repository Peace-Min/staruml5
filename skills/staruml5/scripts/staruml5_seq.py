#!/usr/bin/env python3
"""StarUML 5.0 시퀀스 다이어그램을 통째로 만들어 넣는다.

시퀀스는 모델 요소만으로는 성립하지 않는다. 메시지는 화면에 끌어다 놓을 수 없고
순서가 화살표의 세로 위치로 정해지므로, 객체 상자와 화살표까지 함께 써야 한다.
이 모듈은 "누가 누구에게 무엇을 보내는가" 목록을 받아 그 전부를 만든다.

만드는 구조는 StarUML 5.0.2.1570 이 저장한 실제 파일과 같다.

  UMLCollaborationInstanceSet            (패키지가 소유)
    UMLInteractionInstanceSet
      UMLSequenceDiagram > UMLSequenceDiagramView
        UMLSeqObjectView    (이름 칸 + 라벨 3개 + 생명선)
        UMLSeqStimulusView  (라벨 3개 + 활성 막대)
        UMLCombinedFragmentView > UMLInteractionOperandView   (alt, opt, loop 같은 묶음 상자)
      UMLStimulus > 동작(UMLCallAction 등)
      UMLCombinedFragment > UMLInteractionOperand
    UMLObject

역할 기반 시퀀스(roles=True)는 같은 모양에 종류만 바뀐다(StarUML 이 직접 만들어 저장한 파일에서 확인).

  UMLCollaboration > UMLInteraction > UMLSequenceRoleDiagram
    UMLSeqClassifierRoleView, UMLSeqMessageView, UMLMessage, UMLClassifierRole (Base -> 클래스)
  역할의 이름표는 굵은 '/이름 : 클래스' 다.

좌표는 대략만 맞추면 된다. StarUML 은 그릴 때 화살표 끝점, 라벨 문구, 활성 막대,
생명선 길이를 다시 계산한다 (UMLViews.pas 의 ArrangeObject, Update).
"""
from __future__ import annotations

import importlib.util
import re
import sys
import math
import unicodedata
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


doc_mod = _load("staruml5_doc")
DocError = doc_mod.DocError

# 메시지 종류 → 동작 요소. StarUML 은 동작의 종류로 화살표 모양을 정한다.
ACTIONS = {
    "call": "UMLCallAction",        # 실선, 채운 화살촉, 활성 막대 표시
    "send": "UMLSendAction",        # 실선, 열린 화살촉
    "return": "UMLReturnAction",    # 점선, 열린 화살촉
    "create": "UMLCreateAction",    # <<create>>
    "destroy": "UMLDestroyAction",  # <<destroy>>
}
SHOWS_ACTIVATION = {"call", "create", "destroy"}
# 묶음 상자 종류. 상자 머리에 이 글자가 그대로 찍힌다.
OPERATORS = ("seq", "alt", "opt", "break", "par", "strict", "loop", "region", "neg", "assert", "ignore", "consider")

# StarUML 이 새 화면 요소에 주는 색. 실제 파일의 모든 시퀀스 요소가 이 값이다.
LINE_COLOR = "clMaroon"
FILL_COLOR = "$00B9FFFF"
HALF_PI = "1.5707963267949"

# 배치. 소스의 상수와 실제 파일의 값을 따른다.
LEFT_MARGIN = 80
TOP = 60
NAME_BOX_HEIGHT = 40        # SEQ_OBJECT_MINHEIGHT
FIRST_MESSAGE_GAP = 60      # 이름 칸 아래에서 첫 메시지까지
MESSAGE_STEP = 40
SELF_WIDTH = 30             # SELF_MESSAGE_WIDTH
SELF_HEIGHT = 20            # SELF_MESSAGE_HEIGHT
ACTIVATION_WIDTH = 14       # ACTIVATION_MINWIDTH
ACTIVATION_HEIGHT = 29
ACTIVATION_NEST = ACTIVATION_WIDTH // 2      # 겹친 막대는 바깥 막대보다 이만큼 오른쪽 (PUMLActivationView.ArrangeObject)
ACTIVATION_WRAP = 3         # 바깥 막대는 안쪽 막대의 끝보다 이만큼 더 내려온다 (같은 곳)
ACTIVATION_TAIL = 10        # until 로 늘린 막대가 그 메시지 아래로 더 내려오는 길이
BOTTOM_MARGIN = 60
MIN_OBJECT_WIDTH = 80
FRAGMENT_HEADER = 20        # 묶음 상자 위쪽에서 첫 칸까지
OPERAND_ROOM = 60           # 칸 위쪽에서 그 칸의 첫 메시지까지. 조건 라벨이 들어갈 자리다.
FRAGMENT_LEVEL = FRAGMENT_HEADER + OPERAND_ROOM
MIN_LIFELINE_GAP = 150
FRAGMENT_CLEARANCE = ACTIVATION_HEIGHT + 6   # 메시지에서 묶음 상자의 변까지. 활성 막대가 변에 걸리지 않게 한다.
SELF_LABEL_GAP = 10         # 자기 호출 고리의 오른쪽 변에서 라벨까지
LABEL_LINE_STEP = 15        # 이름 라벨과 스테레오타입 라벨 사이의 세로 간격

# Tahoma 8pt(높이 -11) 에서 잰 ASCII 32..126 의 글자 폭. StarUML 5.0.2.1570 이 알려 준 라벨 폭과
# 세 문자열에서 1픽셀도 다르지 않았다. StarUML 이 라벨을 놓을 때 쓰는 폭이 이것이다.
_ASCII_WIDTHS = (
    3, 4, 4, 8, 6, 11, 7, 2, 4, 4, 6, 8, 4, 4, 4, 4, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 4, 4, 8, 8, 8, 5,
    10, 7, 6, 7, 7, 6, 6, 7, 7, 4, 5, 6, 5, 8, 7, 8, 6, 8, 7, 6, 6, 7, 6, 10, 6, 6, 6, 4, 11, 4, 8, 6,
    6, 6, 6, 5, 6, 6, 4, 6, 6, 2, 3, 5, 2, 8, 6, 6, 6, 6, 4, 5, 4, 6, 6, 8, 6, 6, 5, 5, 4, 5, 8)


def text_width(text: str) -> int:
    """Tahoma 8pt 기준의 넉넉한 어림값. 한글 같은 넓은 글자는 12, 나머지는 7."""
    return sum(12 if unicodedata.east_asian_width(ch) in "WF" else 7 for ch in text)


# 같은 글꼴의 굵은 글씨. 클래스 이름에 쓰인다. StarUML 이 잰 상자의 폭과 일치했다(tests 의 실측값).
_ASCII_WIDTHS_BOLD = (
    3, 3, 6, 9, 7, 13, 9, 3, 5, 5, 7, 9, 3, 5, 3, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 3, 3, 9, 9, 9, 6,
    10, 8, 7, 7, 8, 6, 6, 8, 8, 5, 6, 7, 6, 10, 7, 8, 7, 8, 8, 7, 7, 8, 7, 11, 7, 7, 7, 5, 12, 5, 9, 7,
    6, 7, 7, 6, 7, 7, 4, 7, 7, 3, 4, 7, 3, 11, 7, 7, 7, 7, 5, 6, 5, 7, 7, 9, 7, 7, 6, 7, 7, 7, 9)
LINE_HEIGHT = 13            # 이 글꼴의 한 줄 높이


def label_width(text: str, bold: bool = False) -> int:
    """StarUML 이 그릴 때 재는 라벨 폭(Tahoma 8pt). 한글은 11, 그 밖의 넓은 글자는 12 다.

    text_width 는 간격을 넉넉히 잡으려는 어림값이고, 이것은 라벨을 정확히 놓으려는 값이다.
    """
    table = _ASCII_WIDTHS_BOLD if bold else _ASCII_WIDTHS
    total = 0
    for ch in text:
        code = ord(ch)
        if 32 <= code <= 126:
            total += table[code - 32]
        elif 0xAC00 <= code <= 0xD7A3 or 0x3131 <= code <= 0x318E:
            total += 11
        elif unicodedata.east_asian_width(ch) in "WF":
            total += 13 if bold else 12
        else:
            total += 7 if bold else 6
    return total


def self_label_reach(label: str, depth: int = 0) -> int:
    """자기 호출에서 생명선 가운데부터 라벨 오른쪽 끝까지의 거리.

    depth 는 그 메시지가 나갈 때 열려 있는 막대의 수다. 막대가 겹칠수록 고리가 오른쪽에서 나간다."""
    return ACTIVATION_WIDTH // 2 + ACTIVATION_NEST * max(0, depth - 1) + SELF_WIDTH + SELF_LABEL_GAP + label_width(label)


def self_label_place(text: str, lift: int = 0) -> tuple[str, int]:
    """자기 호출 라벨의 (Alpha, Distance). 라벨 왼쪽 끝이 고리에서 SELF_LABEL_GAP 만큼 떨어진다.

    StarUML 은 고리의 오른쪽 변 가운데에서 Distance 만큼 떨어진 점에 라벨의 가운데를 놓는다
    (PEdgeParasiticView.ArrangeObject, GetPointAwayLine). 기본값 10 을 그대로 쓰면 라벨이 고리
    위에 겹친다. lift 는 라벨을 그만큼 위로 올린다.
    """
    across = label_width(text) // 2 + SELF_LABEL_GAP
    if not lift:
        return HALF_PI, across
    return f"{math.pi / 2 + math.atan2(lift, across):.13f}", round(math.hypot(across, lift))


def message_label(number: int, kind: str, name: str, operation_name: str | None,
                  returns: str, iteration: str, branch: str) -> str:
    """메시지 라벨. 소스의 GetMessageString 을 다이어그램 기본 설정(mskNone)으로 옮긴 것."""
    head = str(number)
    if iteration:
        head += f" *[{iteration}]"
    if branch:
        head += f" [{branch}]"
    shown = operation_name if (kind == "call" and operation_name) else name
    body = ""
    if shown:
        body = (f"{returns} := " if returns else "") + shown
        if kind in SHOWS_ACTIVATION:
            body += "()"
    return f"{head} : {body}" if body else head


# 객체 기반과 역할 기반에서 달라지는 종류. 나머지는 같다.
FLAVORS = {
    False: {"set": "UMLCollaborationInstanceSet", "set_name": "CollaborationInstanceSet",
            "interaction": "UMLInteractionInstanceSet", "interaction_name": "InteractionInstanceSet1",
            "interactions": "InteractionInstanceSets", "diagram": "UMLSequenceDiagram",
            "participant": "UMLObject", "classifier": "Classifier", "box": "UMLSeqObjectView",
            "message": "UMLStimulus", "messages": "ParticipatingStimuli", "arrow": "UMLSeqStimulusView",
            "font": 4},                                  # 4 = 밑줄
    True: {"set": "UMLCollaboration", "set_name": "Collaboration",
           "interaction": "UMLInteraction", "interaction_name": "Interaction1",
           "interactions": "Interactions", "diagram": "UMLSequenceRoleDiagram",
           "participant": "UMLClassifierRole", "classifier": "Base", "box": "UMLSeqClassifierRoleView",
           "message": "UMLMessage", "messages": "Messages", "arrow": "UMLSeqMessageView",
           "font": 1},                                   # 1 = 굵게
}


def participant_label(name: str, classifier_name: str | None, roles: bool) -> str:
    """객체는 '이름 : 클래스', 역할은 '/이름 : 클래스' (PUMLSeqClassifierRoleView.Update)."""
    head = "/" + name if roles else name
    return head + (f" : {classifier_name}" if classifier_name else "")


def _unique_name(owner, base: str) -> str:
    used = {child.name for child in owner.children()}
    number = 1
    for name in used:
        match = re.fullmatch(re.escape(base) + r"(\d+)", name)
        if match:
            number = max(number, int(match.group(1)) + 1)
    return f"{base}{number}"


def _plan_fragments(fragments: list[dict], message_count: int) -> list[dict]:
    plans = []
    for number, spec in enumerate(fragments, 1):
        where = f"{number}번째 묶음"
        kind = spec.get("kind", "alt")
        if kind not in OPERATORS:
            raise DocError(f"{where}의 kind 는 {', '.join(OPERATORS)} 중 하나여야 합니다.")
        try:
            first, last = int(spec["from"]), int(spec["to"])
        except (KeyError, TypeError, ValueError):
            raise DocError(f"{where}에는 메시지 번호 from, to 가 필요합니다.") from None
        if not 1 <= first <= last <= message_count:
            raise DocError(f"{where}의 from, to 는 1 과 {message_count} 사이여야 하고 from 이 to 보다 클 수 없습니다.")
        operands = spec.get("operands") or [{"guard": spec.get("guard", "")}]
        parts, start = [], first
        for k, operand in enumerate(operands):
            if k == len(operands) - 1:
                end = last
            else:
                try:
                    end = int(operand["to"])
                except (KeyError, TypeError, ValueError):
                    raise DocError(f"{where}: 마지막 칸을 뺀 모든 칸에 끝 메시지 번호 to 가 필요합니다.") from None
                if not start <= end < last:
                    raise DocError(f"{where}의 {k + 1}번째 칸 to 는 {start} 이상 {last - 1} 이하여야 합니다.")
            parts.append({"first": start, "last": end, "guard": operand.get("guard", "")})
            start = end + 1
        plans.append({"kind": kind, "name": spec.get("name", ""), "first": first, "last": last, "parts": parts,
                      "doc": spec.get("doc", "")})
    for i, f in enumerate(plans):
        f["depth"] = 0
        for j, g in enumerate(plans):
            if i == j:
                continue
            inside = g["first"] <= f["first"] and f["last"] <= g["last"]
            same = (g["first"], g["last"]) == (f["first"], f["last"])
            if inside and (not same or j < i):
                f["depth"] += 1
            elif not inside and not (f["first"] <= g["first"] and g["last"] <= f["last"]) \
                    and not (f["last"] < g["first"] or g["last"] < f["first"]):
                raise DocError(f"{i + 1}번째와 {j + 1}번째 묶음이 엇갈립니다. 한쪽이 다른 쪽 안에 완전히 들어가야 합니다.")
    return plans


def _place_activations(plan_messages: list[dict], centers: list[int]) -> None:
    """막대(m["bar"])와 화살표의 꺾은 점(m["points"])을 정한다. StarUML 이 그릴 때 하는 계산을 옮겼다.

    - 막대는 받는 쪽 생명선에 놓이고, 메시지 끝(자기 호출이면 고리 아래쪽)에서 시작한다.
    - 길이는 until 메시지까지 늘어나고, 같은 생명선에서 그 안으로 들어오는 막대를 다 덮는다
      (PUMLActivationView.ArrangeObject: 안쪽 막대의 끝보다 3 더 내려온다).
    - 다른 막대 안에서 시작하는 막대는 그 막대보다 7 오른쪽에 놓인다(같은 곳).
    - 화살표는 보내는 쪽에 열린 막대가 있으면 그 변에서 나가고, 받는 쪽 막대의 변에 닿는다.
      오른쪽으로 가면 오른쪽 변에서 나가 왼쪽 변에 닿고, 왼쪽으로 가면 반대다
      (PUMLCustomSeqMessageView.ArrangeObject).
    """
    def end_y(m):
        return m["y"] + (SELF_HEIGHT if m["from"] == m["to"] else 0)

    bars = []
    for number, m in enumerate(plan_messages, 1):
        top = end_y(m)
        visible = m["kind"] in SHOWS_ACTIVATION
        bottom = top + ACTIVATION_HEIGHT
        if visible and m["until"] > number:
            bottom = max(bottom, end_y(plan_messages[m["until"] - 1]) + ACTIVATION_TAIL)
        m["bar"] = {"lane": m["to"], "top": top, "bottom": bottom, "visible": visible, "order": number}
        bars.append(m["bar"])
    shown = [b for b in bars if b["visible"]]

    # 바깥 막대가 안쪽 막대를 덮게 늘린다. 안쪽(아래에서 시작하는 것)부터 정한다.
    for bar in sorted(shown, key=lambda b: -b["top"]):
        grown = True
        while grown:
            grown = False
            for other in shown:
                if other is not bar and other["lane"] == bar["lane"] and bar["top"] <= other["top"] < bar["bottom"] \
                        and other["bottom"] + ACTIVATION_WRAP > bar["bottom"]:
                    bar["bottom"] = other["bottom"] + ACTIVATION_WRAP
                    grown = True

    def open_bar(lane, y, skip=None):
        """그 높이에서 열려 있는 막대 중 가장 안쪽(시작이 가장 늦은 것). PUMLLifeLineView.GetActivationAt."""
        found = None
        for b in shown:
            if b is not skip and b["lane"] == lane and b["top"] <= y < b["bottom"]:
                if found is None or b["top"] > found["top"]:
                    found = b
        return found

    for bar in sorted(bars, key=lambda b: (b["top"], b["order"])):
        center = centers[bar["lane"]]
        parent = open_bar(bar["lane"], bar["top"] - 1, skip=bar)
        if bar["visible"]:
            bar["left"] = parent["left"] + ACTIVATION_NEST if parent else center - ACTIVATION_WIDTH // 2
        else:
            bar["left"] = parent["left"] if parent else center
        bar["right"] = bar["left"] + ACTIVATION_WIDTH - 1

    for m in plan_messages:
        y, bar = m["y"], m["bar"]
        tail, head = centers[m["from"]], centers[m["to"]]
        source = open_bar(m["from"], y)
        if m["from"] == m["to"]:
            start = source["right"] if source else tail
            end = bar["right"] if open_bar(m["to"], y + SELF_HEIGHT) else tail
            m["points"] = [(start, y), (start + SELF_WIDTH, y), (start + SELF_WIDTH, y + SELF_HEIGHT),
                           (end, y + SELF_HEIGHT)]
        elif head > tail:
            start = source["right"] if source else tail
            m["points"] = [(start, y), (bar["left"] if open_bar(m["to"], y) else head, y)]
        else:
            start = source["left"] if source else tail
            m["points"] = [(start, y), (bar["right"] if open_bar(m["to"], y) else head, y)]


def build_sequence(document, owner, name: str, objects: list[dict], messages: list[dict],
                   fragments: list[dict] | None = None, resolve=None, roles: bool = False):
    """owner(패키지) 아래에 시퀀스 다이어그램 하나를 만든다. 만든 집합 요소를 돌려준다.

    objects:  [{"as": "a", "class": 요소 또는 경로, "name": "", "stereotype": ""}]
    messages: [{"from": "a", "to": "b", "name": "...", "kind": "call",
                "arguments": "", "return": "", "iteration": "", "branch": "",
                "operation": 요소 또는 경로, "stereotype": "", "until": 5}]
              until 은 받는 쪽 활성 막대를 그 번호의 메시지까지 늘린다(1부터 센다). 없으면 짧은 막대다.
    fragments: [{"kind": "alt", "from": 2, "to": 5, "name": "",
                 "operands": [{"guard": "조건", "to": 3}, {"guard": "그 밖"}]}]
               from, to 는 1부터 세는 메시지 번호다. 칸이 하나면 operands 대신 "guard" 만 써도 된다.
    """
    resolve = resolve or document.find
    kinds_ = FLAVORS[roles]
    if not objects:
        raise DocError("시퀀스에는 객체가 하나 이상 있어야 합니다.")

    # ---- 입력 확인. 아무것도 만들기 전에 끝낸다.
    plan_objects = []
    seen = set()
    for spec in objects:
        alias = spec.get("as")
        if not alias or alias in seen:
            raise DocError(f"객체마다 서로 다른 \"as\" 가 필요합니다: {spec}")
        seen.add(alias)
        classifier = resolve(spec["class"]) if spec.get("class") else None
        if classifier is not None and not document.meta.is_a(classifier.type, "UMLClassifier"):
            raise DocError(f"객체 '{alias}' 의 class 는 클래스나 액터여야 합니다 (받은 것: {classifier.type}).")
        if classifier is None and not spec.get("name"):
            raise DocError(f"객체 '{alias}' 에는 class 나 name 중 하나가 있어야 합니다.")
        stereotype = spec.get("stereotype")
        if stereotype is None:
            stereotype = classifier.attrs.get("StereotypeName", "") if classifier is not None else ""
        label = participant_label(spec.get("name", ""), classifier.name if classifier is not None else None, roles)
        plan_objects.append({"alias": alias, "name": spec.get("name", ""), "classifier": classifier,
                             "stereotype": stereotype, "label": label, "doc": spec.get("doc", "")})
    order = {p["alias"]: i for i, p in enumerate(plan_objects)}

    plan_messages = []
    for number, spec in enumerate(messages, 1):
        kind = spec.get("kind", "call")
        if kind not in ACTIONS:
            raise DocError(f"{number}번째 메시지의 kind 는 {', '.join(ACTIONS)} 중 하나여야 합니다.")
        for end in ("from", "to"):
            if spec.get(end) not in order:
                raise DocError(f"{number}번째 메시지의 {end} 가 objects 의 as 에 없습니다: {spec.get(end)!r}")
        operation = resolve(spec["operation"]) if spec.get("operation") else None
        if operation is not None:
            if kind != "call":
                raise DocError(f"{number}번째 메시지: operation 은 kind 가 call 일 때만 연결됩니다.")
            if operation.type != "UMLOperation":
                raise DocError(f"{number}번째 메시지: operation 이 연산이 아닙니다 ({operation.type}).")
        name_ = spec.get("name") or (operation.name if operation is not None else "")
        label = message_label(number, kind, name_, operation.name if operation is not None else None,
                              spec.get("return", ""), spec.get("iteration", ""), spec.get("branch", ""))
        until = spec.get("until")
        if until is None:
            until = number
        else:
            if kind not in SHOWS_ACTIVATION:
                raise DocError(f"{number}번째 메시지: until 은 활성 막대가 있는 메시지(kind 가 call, create, "
                               f"destroy)에만 씁니다 (받은 kind: {kind}).")
            if isinstance(until, bool) or not isinstance(until, int):
                raise DocError(f"{number}번째 메시지의 until 은 메시지 번호(정수)여야 합니다: {until!r}")
            if not number <= until <= len(messages):
                raise DocError(f"{number}번째 메시지의 until 은 {number} 이상 {len(messages)} 이하여야 합니다 "
                               f"(받은 값: {until}). 막대는 자기 메시지에서 시작해 아래로만 늘어납니다.")
        plan_messages.append({"kind": kind, "from": order[spec["from"]], "to": order[spec["to"]],
                              "name": name_, "operation": operation, "label": label, "spec": spec,
                              "until": until})

    # 같은 객체의 막대는 서로 엇갈릴 수 없다. 안쪽 막대는 바깥 막대 안에서 끝나야 한다.
    for i, m in enumerate(plan_messages, 1):
        if m["kind"] not in SHOWS_ACTIVATION:
            continue
        for j in range(i + 1, m["until"] + 1):
            n = plan_messages[j - 1]
            if n["kind"] in SHOWS_ACTIVATION and n["to"] == m["to"] and n["until"] > m["until"]:
                raise DocError(f"{i}번째 메시지의 막대(until {m['until']})와 {j}번째 메시지의 막대(until {n['until']})가 "
                               "같은 객체에서 엇갈립니다. 안쪽 막대는 바깥 막대 안에서 끝나야 합니다.")
    for i, m in enumerate(plan_messages, 1):
        # 이 메시지가 나갈 때 보낸 쪽에 열려 있는 막대 수. 자기 호출 고리의 자리를 잡을 때 쓴다.
        m["depth"] = sum(1 for k, n in enumerate(plan_messages, 1)
                         if n["kind"] in SHOWS_ACTIVATION and n["to"] == m["from"] and k < i <= n["until"])

    # ---- 가로 배치. 이웃한 생명선 사이에 그 구간의 가장 긴 라벨이 들어가게 벌린다.
    widths = [max(MIN_OBJECT_WIDTH, text_width(p["label"]) + 24, text_width(f"<<{p['stereotype']}>>") + 24)
              for p in plan_objects]
    gaps = [MIN_LIFELINE_GAP] * max(0, len(plan_objects) - 1)
    for m in plan_messages:
        low, high = sorted((m["from"], m["to"]))
        need = text_width(m["label"]) + 40
        if low == high:
            if low < len(gaps):
                gaps[low] = max(gaps[low], self_label_reach(m["label"], m["depth"]) + 20)
        elif high - low == 1:
            gaps[low] = max(gaps[low], need)
    for i in range(len(gaps)):
        gaps[i] = max(gaps[i], (widths[i] + widths[i + 1]) // 2 + 30)
    centers = [LEFT_MARGIN + widths[0] // 2]
    for gap in gaps:
        centers.append(centers[-1] + gap)

    plan_fragments = _plan_fragments(fragments or [], len(plan_messages))

    # ---- 세로 배치. 순서는 이 y 값으로 정해진다.
    # 묶음이나 칸이 시작하는 메시지 앞에는 머리와 조건 라벨이 들어갈 자리를 더 둔다.
    y = TOP + NAME_BOX_HEIGHT + FIRST_MESSAGE_GAP - MESSAGE_STEP
    carried = 0
    for number, m in enumerate(plan_messages, 1):
        starting = sorted((f for f in plan_fragments if f["first"] == number), key=lambda f: f["depth"])
        boundary_parts = [part for f in plan_fragments for part in f["parts"][1:] if part["first"] == number]
        if starting or boundary_parts:
            y += carried + FRAGMENT_CLEARANCE + FRAGMENT_LEVEL * len(starting) + (OPERAND_ROOM if boundary_parts else 0)
        else:
            y += carried + MESSAGE_STEP
        m["y"] = y
        for rank, f in enumerate(starting):
            f["top"] = y - FRAGMENT_LEVEL * (len(starting) - rank)
        for part in boundary_parts:
            part["top"] = y - FRAGMENT_LEVEL * len(starting) - OPERAND_ROOM
        self_extra = SELF_HEIGHT if m["from"] == m["to"] else 0
        ending = sorted((f for f in plan_fragments if f["last"] == number), key=lambda f: -f["depth"])
        for rank, f in enumerate(ending):
            f["bottom"] = y + self_extra + FRAGMENT_CLEARANCE + 12 * rank
        carried = self_extra + (12 * len(ending) + FRAGMENT_CLEARANCE - 15 if ending else 0)
    height = (y + carried + BOTTOM_MARGIN) - TOP if plan_messages else NAME_BOX_HEIGHT + 110

    # 묶음 상자의 가로 범위. 모든 객체와 자기 호출 고리를 덮는다.
    box_left = centers[0] - widths[0] // 2 - 20
    box_right = centers[-1] + widths[-1] // 2
    for m in plan_messages:
        if m["from"] == m["to"]:
            box_right = max(box_right, centers[m["from"]] + self_label_reach(m["label"], m["depth"]) - 20)
    box_right += 30

    _place_activations(plan_messages, centers)

    # ---- 만들기
    create = document.create
    instance_set = create(kinds_["set"], owner, attrs={"Name": _unique_name(owner, kinds_["set_name"])})
    try:
        interaction = create(kinds_["interaction"], instance_set, attrs={"Name": kinds_["interaction_name"]})
        diagram = create(kinds_["diagram"], interaction, attrs={"Name": name})
        diagram_view = create(kinds_["diagram"] + "View", diagram, "DiagramView")

        # 묶음 상자는 객체와 화살표보다 먼저 둔다. StarUML 도 이 순서로 저장하고, 그래야 뒤에 그려진다.
        for number, f in enumerate(sorted(plan_fragments, key=lambda f: f["depth"]), 1):
            fragment = create("UMLCombinedFragment", interaction,
                              attrs={"Name": f["name"], "InteractionOperator": "iok" + f["kind"].capitalize(),
                                     **({"Documentation": f["doc"]} if f.get("doc") else {})})
            left, right = box_left + 10 * f["depth"], box_right - 10 * f["depth"]
            box_attrs = {"LineColor": LINE_COLOR, "FillColor": FILL_COLOR, "Left": left, "Width": right - left}
            frame = create("UMLCombinedFragmentView", diagram_view, "OwnedViews", attrs={
                **box_attrs, "Top": f["top"], "Height": f["bottom"] - f["top"],
            }, refs={"Model": fragment})
            if f["name"]:
                create("LabelView", frame, "NameLabel", {"Text": f["name"]})
            else:
                create("LabelView", frame, "NameLabel", {"Visible": False})
            create("LabelView", frame, "FrameTypeLabel", {"FontStyle": 1, "Text": f["kind"]})      # 1 = 굵게
            f["parts"][0]["top"] = f["top"] + FRAGMENT_HEADER
            for k, part in enumerate(f["parts"]):
                bottom = f["parts"][k + 1]["top"] if k + 1 < len(f["parts"]) else f["bottom"]
                operand = create("UMLInteractionOperand", fragment,
                                 attrs={"Name": f"InteractionOperand{k + 1}", "Guard": part["guard"]})
                pane = create("UMLInteractionOperandView", frame, "ContainedViews", attrs={
                    **box_attrs, "Top": part["top"], "Height": bottom - part["top"],
                }, refs={"Model": operand})
                if part["guard"]:
                    create("LabelView", pane, "GuardLabel", {"Text": f"[{part['guard']}]"})
                else:
                    create("LabelView", pane, "GuardLabel", {"Visible": False})

        lifelines, instances = [], []
        for p, width, center in zip(plan_objects, widths, centers):
            attrs = {"Name": p["name"], "StereotypeName": p["stereotype"]}
            if p.get("doc"):
                attrs["Documentation"] = p["doc"]
            refs = {kinds_["classifier"]: p["classifier"]} if p["classifier"] is not None else {}
            instance = create(kinds_["participant"], instance_set, attrs=attrs, refs=refs)
            box = create(kinds_["box"], diagram_view, "OwnedViews", attrs={
                "LineColor": LINE_COLOR, "FillColor": FILL_COLOR,
                "Left": center - width // 2, "Top": TOP, "Width": width, "Height": height,
            }, refs={"Model": instance})
            compartment = create("UMLNameCompartmentView", box, "NameCompartment")
            create("LabelView", compartment, "NameLabel", {"FontStyle": kinds_["font"], "Text": p["label"]})
            if p["stereotype"]:
                create("LabelView", compartment, "StereotypeLabel", {"Text": f"<<{p['stereotype']}>>"})
            else:
                create("LabelView", compartment, "StereotypeLabel", {"Visible": False})
            create("LabelView", compartment, "PropertyLabel", {"Visible": False})
            lifelines.append(create("UMLLifeLineView", box, "LifeLine", refs={"Model": instance}))
            instances.append(instance)

        for m in plan_messages:
            spec, kind = m["spec"], m["kind"]
            stimulus = create(kinds_["message"], interaction, attrs={
                "Name": m["name"], "Arguments": spec.get("arguments", ""), "Return": spec.get("return", ""),
                "Iteration": spec.get("iteration", ""), "Branch": spec.get("branch", ""),
                "StereotypeName": spec.get("stereotype", ""),
                **({"Documentation": spec["doc"]} if spec.get("doc") else {}),
            }, refs={"Sender": instances[m["from"]], "Receiver": instances[m["to"]]})
            create(ACTIONS[kind], stimulus, "Action",
                   refs={"Operation": m["operation"]} if m["operation"] is not None else None)

            points, bar = m["points"], m["bar"]

            arrow = create(kinds_["arrow"], diagram_view, "OwnedViews", attrs={
                "LineColor": LINE_COLOR, "FillColor": FILL_COLOR, "LineStyle": "lsRectilinear",
                "Points": ";".join(f"{px},{py}" for px, py in points),
            }, refs={"Model": stimulus, "Head": lifelines[m["to"]], "Tail": lifelines[m["from"]]})

            if kind in ("create", "destroy"):
                stereotype_text = f"<<{kind}>>"
            elif spec.get("stereotype"):
                stereotype_text = f"<<{spec['stereotype']}>>"
            else:
                stereotype_text = ""
            label_refs = {"Model": stimulus, "HostEdge": arrow}
            name_alpha, name_distance = HALF_PI, 10
            stereotype_alpha, stereotype_distance = HALF_PI, 25
            if m["from"] == m["to"]:
                name_alpha, name_distance = self_label_place(m["label"])
                if stereotype_text:
                    stereotype_alpha, stereotype_distance = self_label_place(stereotype_text, LABEL_LINE_STEP)
            create("EdgeLabelView", arrow, "NameLabel",
                   {"Alpha": name_alpha, "Distance": name_distance, "Text": m["label"]}, label_refs)
            create("EdgeLabelView", arrow, "StereotypeLabel",
                   {"Visible": bool(stereotype_text), "Alpha": stereotype_alpha,
                    "Distance": stereotype_distance, "Text": stereotype_text}, label_refs)
            create("EdgeLabelView", arrow, "PropertyLabel",
                   {"Visible": False, "Alpha": "-" + HALF_PI, "Distance": 10}, label_refs)
            create("UMLActivationView", arrow, "Activation", {
                "Visible": bar["visible"], "Left": bar["left"],
                "Top": bar["top"], "Width": ACTIVATION_WIDTH, "Height": bar["bottom"] - bar["top"],
            })
    except DocError:
        document.delete(instance_set)       # 반쯤 만든 다이어그램을 남기지 않는다.
        raise
    return instance_set


PARTICIPANT_SLOTS = ('Views', 'SendingStimuli', 'ReceivingStimuli', 'LinkEnds', 'Associations', 'SenderClientMessages', 'ReceiverClientMessages', 'AssociationEndRoles', 'Slots', 'AvailableContents', 'AvailableFeatures', 'Messages1', 'Messages2', 'Activators', 'Predecessors', 'Successors')
MESSAGE_ATTRS = ("Arguments", "Return", "Iteration", "Branch", "InteractionOperator")


# 묶음을 지우면 함께 사라지는 모델 요소 중 사람이 알아볼 것(동작, 링크 끝 같은 부속은 세지 않는다)
SET_PARTS = {"UMLObject": "객체", "UMLClassifierRole": "역할", "UMLStimulus": "메시지", "UMLMessage": "메시지",
             "UMLLink": "링크", "UMLAssociationRole": "링크", "UMLCombinedFragment": "묶음"}


def set_losses(document, holder, diagram) -> dict:
    """묶음(holder)을 지우고 이 그림만 다시 만들 때 되돌릴 수 없는 것. not_read 에 붙인다.

    StarUML 에서 그림의 Delete 는 상자만 지우므로, 그림에 없는 객체와 메시지가 묶음에 남아 있는 일이 흔하다.
    묶음을 지우면 그것들과, 같은 묶음에 든 다른 다이어그램도 함께 지워진다.
    """
    inside = {e.guid for e in diagram.walk()}
    here = {e.refs["Model"].guid for e in document.elements() if e.guid in inside and "Model" in e.refs}
    counts: dict = {}
    for element in holder.walk():
        word = SET_PARTS.get(element.type)
        if word and element.guid not in here:
            counts[word] = counts.get(word, 0) + 1
    found = {f"그림에 없는 {word}(함께 지워짐)": n for word, n in counts.items()}
    others = [e.name for e in holder.walk() if e.type.endswith("Diagram") and e is not diagram]
    if others:
        found["같은 묶음의 다른 다이어그램(함께 지워짐)"] = others
    return found


def _keep_doc(entry: dict, element, label: str, refs=(), slots=()) -> list[str]:
    """설명은 entry 에 담고(스테레오타입은 호출한 쪽이 따로 정한다), 다시 만들면 잃을 값의 이름을 돌려준다."""
    found: dict = {}
    lost = sys.modules["staruml5_doc"].carry(found, element, label, attrs=MESSAGE_ATTRS, slots=slots, refs=refs)
    if found.get("doc"):
        entry["doc"] = found["doc"]
    return lost


def _read_until(msgs: list[dict]) -> None:
    """그려진 막대 길이를 until 로 되읽는다. StarUML 에는 픽셀 높이만 있으므로, 막대 끝보다 위에서
    시작하는 마지막 메시지의 번호를 고른다. 짧은 막대(그 안에 다른 메시지가 없는 것)에는 쓰지 않는다."""
    for number, entry in enumerate(msgs, 1):
        if entry["_bar"] is None:
            continue
        bottom = entry["_bar"][1]
        inside = [k for k, other in enumerate(msgs, 1)
                  if k > number and other["_y"] is not None and other["_y"] < bottom]
        if inside:
            entry["until"] = inside[-1]
    # 손으로 그린 그림에서 안쪽 막대가 바깥 막대보다 길게 읽히면 바깥 막대에 맞춘다. 다시 만들 때 거부되지 않게.
    for number, entry in enumerate(msgs, 1):
        outer = entry.get("until", number)
        for k in range(number + 1, outer + 1):
            inner = msgs[k - 1]
            if inner["to"] == entry["to"] and inner.get("until", k) > outer:
                if outer > k:
                    inner["until"] = outer
                else:
                    inner.pop("until")


def describe_sequences(document) -> list[dict]:
    """파일에 있는 시퀀스 다이어그램을 build_sequence 가 받는 형태로 되읽는다.

    고칠 때 쓴다. 되읽은 목록을 손봐서 다시 만들면 된다. 그림에 올라와 있는 객체, 메시지,
    묶음 상자를 읽는다. 글상자와 메모 같은 그 밖의 화면 요소는 개수만 센다(other_views).
    """
    result = []
    by_set = {f["set"]: (roles, f) for roles, f in FLAVORS.items()}
    for instance_set in document.elements():
        if instance_set.type not in by_set:
            continue
        roles, kinds_ = by_set[instance_set.type]
        for interaction in instance_set.cols.get(kinds_["interactions"], []):
            for diagram in interaction.cols.get("OwnedDiagrams", []):
                view = diagram.owned.get("DiagramView")
                if diagram.type != kinds_["diagram"] or view is None:
                    continue
                aliases, objects, lost = {}, [], []
                for box in view.cols.get("OwnedViews", []):
                    if box.type != kinds_["box"] or "Model" not in box.refs:
                        continue
                    instance = document.index[box.refs["Model"].guid]
                    aliases[instance.guid] = f"o{len(objects) + 1}"
                    entry = {"as": aliases[instance.guid]}
                    link = instance.refs.get(kinds_["classifier"])
                    classifier = document.index.get(link.guid) if link is not None else None
                    if classifier is not None:
                        entry["class"] = f"guid:{classifier.guid}"
                        entry["class_name"] = document.qualified_name(classifier)
                    if instance.name or classifier is None:
                        entry["name"] = instance.name
                    stereotype = instance.attrs.get("StereotypeName", "")
                    if classifier is None or stereotype != classifier.attrs.get("StereotypeName", ""):
                        entry["stereotype"] = stereotype
                    lost += _keep_doc(entry, instance, instance.name or entry.get("class_name", entry["as"]),
                                      refs=("Classifier", "Base"), slots=PARTICIPANT_SLOTS)
                    objects.append(entry)
                kinds = {v: k for k, v in ACTIONS.items()}
                msgs, skipped = [], 0
                for stimulus in interaction.cols.get(kinds_["messages"], []):
                    ends = [stimulus.refs.get("Sender"), stimulus.refs.get("Receiver")]
                    action = stimulus.owned.get("Action")
                    if (None in ends or any(e.guid not in aliases for e in ends)
                            or action is None or action.type not in kinds):
                        skipped += 1
                        continue
                    entry = {"from": aliases[ends[0].guid], "to": aliases[ends[1].guid],
                             "name": stimulus.name, "kind": kinds[action.type]}
                    for key, attr in (("arguments", "Arguments"), ("return", "Return"), ("iteration", "Iteration"),
                                      ("branch", "Branch"), ("stereotype", "StereotypeName")):
                        if stimulus.attrs.get(attr):
                            entry[key] = stimulus.attrs[attr]
                    if "Operation" in action.refs:
                        entry["operation"] = f"guid:{action.refs['Operation'].guid}"
                    lost += _keep_doc(entry, stimulus, stimulus.name, slots=("Views", "Action"),
                                      refs=("Sender", "Receiver", "Activator"))
                    lost += _keep_doc({}, action, f"{stimulus.name} 동작", refs=("Operation", "Signal"))
                    arrow = next((a for a in view.cols.get("OwnedViews", [])
                                  if a.type == kinds_["arrow"] and a.refs.get("Model")
                                  and a.refs["Model"].guid == stimulus.guid), None)
                    entry["_y"] = int(arrow.attrs["Points"].split(";")[0].split(",")[1]) if arrow is not None else None
                    bar = arrow.owned.get("Activation") if arrow is not None else None
                    entry["_bar"] = None
                    if bar is not None and bar.attrs.get("Visible", "True") != "False" \
                            and entry["kind"] in SHOWS_ACTIVATION:
                        top = int(bar.attrs.get("Top", 0))
                        entry["_bar"] = (top, top + int(bar.attrs.get("Height", ACTIVATION_HEIGHT)))
                    msgs.append(entry)
                _read_until(msgs)
                operators = {"iok" + k.capitalize(): k for k in OPERATORS}
                frags, unread_frags = [], 0
                for frame in view.cols.get("OwnedViews", []):
                    if frame.type != "UMLCombinedFragmentView" or "Model" not in frame.refs:
                        continue
                    fragment = document.index[frame.refs["Model"].guid]
                    top = int(frame.attrs.get("Top", 0))
                    bottom = top + int(frame.attrs.get("Height", 0))
                    inside = [i for i, e in enumerate(msgs, 1) if e["_y"] is not None and top < e["_y"] < bottom]
                    panes = sorted((p for p in frame.cols.get("ContainedViews", []) if p.type == "UMLInteractionOperandView"),
                                   key=lambda p: int(p.attrs.get("Top", 0)))
                    if not inside or skipped:
                        unread_frags += 1
                        continue
                    entry = {"kind": operators.get(fragment.attrs.get("InteractionOperator", "iokSeq"), "seq"),
                             "from": inside[0], "to": inside[-1]}
                    if fragment.name:
                        entry["name"] = fragment.name
                    lost += _keep_doc(entry, fragment, fragment.name or entry["kind"],
                                      slots=("Views", "Operands"))
                    operands = []
                    for k, pane in enumerate(panes):
                        operand = document.index.get(pane.refs["Model"].guid) if "Model" in pane.refs else None
                        one = {"guard": operand.attrs.get("Guard", "") if operand is not None else ""}
                        if k + 1 < len(panes):
                            limit = int(panes[k + 1].attrs.get("Top", 0))
                            before = [i for i in inside if msgs[i - 1]["_y"] < limit]
                            one["to"] = before[-1] if before else inside[0]
                        operands.append(one)
                    if len(operands) > 1:
                        entry["operands"] = operands
                    elif operands and operands[0]["guard"]:
                        entry["guard"] = operands[0]["guard"]
                    frags.append(entry)
                for entry in msgs:
                    del entry["_y"], entry["_bar"]
                result.append({
                    **({"roles": True} if roles else {}),
                    "set": f"guid:{instance_set.guid}", "in": document.qualified_name(instance_set.parent),
                    "name": diagram.name, "objects": objects, "messages": msgs, "fragments": frags,
                    "not_read": {"messages": skipped, "fragments": unread_frags,
                                 "other_views": sum(1 for v in view.cols.get("OwnedViews", []) if v.type not in (
                                     kinds_["box"], kinds_["arrow"], "UMLCombinedFragmentView")),
                                 **({"attributes": lost} if lost else {}),
                                 **set_losses(document, instance_set, diagram)},
                })
    return result
