#!/usr/bin/env python3
"""StarUML 5.0 액티비티 다이어그램을 통째로 만들고, 있는 것을 되읽는다.

액티비티의 노드와 화살표(전이)는 다이어그램과 한 몸이다. 그래서 시퀀스처럼 모델과 그림을 함께 만든다.

파일에 들어가는 구조 (StarUML 이 저장한 실제 파일에서 확인):

    패키지
      UMLActivityGraph (Behaviors, Context -> 패키지)
        UMLCompositeState (Top) > UMLPseudostate, UMLActionState, UMLFinalState ... (Subvertices)
        UMLTransition (Transitions; Source, Target, GuardCondition)
        UMLPartition (Partitions)                       구획(스윔레인)
        UMLActivityDiagram > UMLActivityDiagramView
          UMLSwimlaneView, UMLPseudostateView, UMLActionStateView ..., UMLTransitionView

노드가 어느 구획에 속하는지는 StarUML 이 모델에 적지 않는다. 그림의 위치가 전부라서, 되읽을 때도 위치로 정한다.

배치: 흐름을 따라 위에서 아래로 줄을 나누고, 구획 안에서 열을 나눈다. 선은 상자를 피하는 길을 격자에서 찾는다.
"""
from __future__ import annotations

import heapq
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

# kind -> (모델 종류, 상자 종류, PseudostateKind)
KINDS = {
    "action": ("UMLActionState", "UMLActionStateView", None),
    "initial": ("UMLPseudostate", "UMLPseudostateView", "pkInitial"),
    "final": ("UMLFinalState", "UMLFinalStateView", None),
    "flow_final": ("UMLFlowFinalState", "UMLFlowFinalStateView", None),
    "decision": ("UMLPseudostate", "UMLPseudostateView", "pkDecision"),
    "merge": ("UMLPseudostate", "UMLPseudostateView", "pkDecision"),          # 그림이 판단과 같은 마름모다
    "fork": ("UMLPseudostate", "UMLPseudostateView", "pkSynchronization"),
    "join": ("UMLPseudostate", "UMLPseudostateView", "pkSynchronization"),
    "object": ("UMLObjectFlowState", "UMLObjectFlowStateView", None),
    "send": ("UMLSignalSendState", "UMLSignalSendStateView", None),
    "accept": ("UMLSignalAcceptState", "UMLSignalAcceptStateView", None),
}
NAMED = {"action", "object", "send", "accept"}           # 그림에 이름이 나오는 종류
FIXED_SIZE = {"initial": (20, 20), "final": (26, 26), "flow_final": (26, 26),
              "decision": (50, 30), "merge": (50, 30)}   # DEFAULT_..._WIDTH, HEIGHT (UMLViews.pas)
BARS = {"fork", "join"}
BAR_LENGTH, BAR_THICK = 70, 6

STEP = 10                       # 선이 지나는 격자의 간격. 노드의 가운데는 이 격자에 맞춘다.
LEFT, TOP = 40, 40
LANE_HEADER = 40
LANE_PAD = 40                   # 구획 안쪽 여백. 되돌아가는 선이 지나갈 자리다.
COLUMN_GAP, ROW_GAP = 50, 50
LANE_MIN_HEIGHT = 300           # SWIMLANE_VERT_MINHEIGHT


def transition_text(name: str, guard: str) -> str:
    """전이 라벨의 글자. PUMLTransitionView.Update 와 같게 만든다(끝의 빈칸까지)."""
    text = f"[ {guard} ] " if guard else ""
    if not text:
        return name
    return f"{name} : {text}" if name else text


def node_size(kind: str, name: str) -> tuple[int, int]:
    if kind in FIXED_SIZE:
        return FIXED_SIZE[kind]
    if kind in BARS:
        return BAR_LENGTH, BAR_THICK
    width, height = label_width(name) + 10, LINE_HEIGHT + 10
    if kind == "action":                                 # PUMLActionStateView.ArrangeObject
        width += height // 2 if width // 3 > height else width // 6
        return max(width, 90), max(height, 25)
    if kind == "object":
        return max(width, 60), 40
    return max(width + 40, 100), 41                      # 신호: 뾰족한 쪽의 자리까지


# --------------------------------------------------------------------------- 줄과 열

def rank_nodes(count: int, flows: list[tuple[int, int]], starts: list[int]) -> tuple[list[int], set[int]]:
    """노드마다의 줄과, 거꾸로 올라가는 화살표의 번호. 줄은 가장 긴 앞길의 길이다."""
    out = defaultdict(list)
    for number, (a, b) in enumerate(flows):
        out[a].append((number, b))
    back, state, order = set(), [0] * count, []
    for root in starts + list(range(count)):
        if state[root]:
            continue
        stack = [(root, iter(out[root]))]
        state[root] = 1
        while stack:
            node, targets = stack[-1]
            for number, nxt in targets:
                if state[nxt] == 1:
                    back.add(number)
                elif state[nxt] == 0:
                    state[nxt] = 1
                    stack.append((nxt, iter(out[nxt])))
                    break
            else:
                state[node] = 2
                order.append(node)
                stack.pop()
    rank = [0] * count
    for node in reversed(order):
        for number, nxt in out[node]:
            if number not in back:
                rank[nxt] = max(rank[nxt], rank[node] + 1)
    # 들어오는 화살표가 없는 노드(시작점이 아닌 것)는 맨 위가 아니라 처음 가는 노드의 바로 윗줄에 둔다.
    # 그래야 그 화살표가 그림을 가로지르지 않는다.
    incoming = {b for number, (a, b) in enumerate(flows) if number not in back and a != b}
    for node in range(count):
        if node in starts or node in incoming:
            continue
        targets = [rank[nxt] for number, nxt in out[node] if number not in back and nxt != node]
        if targets:
            rank[node] = max(rank[node], min(targets) - 1)
    return rank, back


def split_rows(kinds: list[str], rank: list[int]) -> list[int]:
    """막대(fork, join)는 옆으로 길게 늘어나므로 한 줄을 혼자 쓰게 한다."""
    keys = []
    for i, kind in enumerate(kinds):
        keys.append((rank[i], 1 + i if kind in BARS else 0))
    rows = {key: n for n, key in enumerate(sorted(set(keys)))}
    return [rows[key] for key in keys]


def assign_columns(count: int, flows, back, row, lane, kinds) -> list[int]:
    """구획 안에서의 열. 첫째 갈래는 곧게 내려가고, 나머지 갈래는 옆 열로 간다."""
    before, after = defaultdict(list), defaultdict(list)
    for number, (a, b) in enumerate(flows):
        if number not in back:
            before[b].append(a)
            after[a].append(b)
    column: dict[int, int] = {}
    taken = set()                                        # (구획, 줄, 열)
    for node in sorted(range(count), key=lambda n: (row[n], n)):
        same = [p for p in before[node] if lane[p] == lane[node]]
        if len(same) == 1:
            parent = same[0]
            mates = [m for m in dict.fromkeys(after[parent]) if lane[m] == lane[node] and before[m] == [parent]]
            turn = mates.index(node) if node in mates else 0
            if kinds[parent] == "fork" and len(mates) > 1:
                wish = column[parent] + turn - (len(mates) - 1) // 2
            else:
                wish = column[parent] + ((turn + 1) // 2) * (1 if turn % 2 else -1)
        elif same:
            # 여러 갈래가 모이는 곳은 갈래가 갈라진 자리의 열로 돌아온다.
            cols = sorted(column[p] for p in same)
            wish = min(cols, key=lambda c: (abs(c), c)) if min(cols) <= 0 <= max(cols) else cols[(len(cols) - 1) // 2]
        else:
            wish = 0
        for shift in (n for k in range(count + 1) for n in ((k, -k) if k else (0,))):
            if (lane[node], row[node], wish + shift) not in taken:
                column[node] = wish + shift
                break
        taken.add((lane[node], row[node], column[node]))
    return [column[n] for n in range(count)]


# --------------------------------------------------------------------------- 선 긋기

DOWN, UP, RIGHT, LEFTWARD = (0, 1), (0, -1), (1, 0), (-1, 0)


def _up_to(value: float) -> int:
    return math.ceil(value / STEP) * STEP


def _down_to(value: float) -> int:
    return math.floor(value / STEP) * STEP


class Router:
    """상자를 피해 직각으로 꺾이는 길을 찾는다. 이미 그은 선과 포개지거나 엇갈리는 길은 비싸게 친다."""

    BEND, CROSS, OVERLAP, SHARED_PORT = 4, 6, 12, 40

    def __init__(self, boxes: list[tuple[int, int, int, int]], area: tuple[int, int, int, int], borders: list[int]):
        self.boxes, self.area, self.borders = boxes, area, set(borders)
        self.blocked = set()
        for l, t, r, b in boxes:
            for x in range(_up_to(l - STEP + 1), _down_to(r + STEP - 1) + 1, STEP):
                for y in range(_up_to(t - STEP + 1), _down_to(b + STEP - 1) + 1, STEP):
                    self.blocked.add((x, y))
        self.used = defaultdict(set)                     # 격자 변 -> 지나간 선
        self.visited = defaultdict(set)                  # 격자 점 -> 지나간 방향(가로 0, 세로 1)
        self.ports = defaultdict(int)

    def block(self, rect: tuple[int, int, int, int]):
        """선이 지나가면 안 되는 자리(자기 전이의 고리 같은 것)를 더한다."""
        l, t, r, b = rect
        for x in range(_up_to(l - STEP + 1), _down_to(r + STEP - 1) + 1, STEP):
            for y in range(_up_to(t - STEP + 1), _down_to(b + STEP - 1) + 1, STEP):
                self.blocked.add((x, y))

    def stubs(self, index: int, bar: bool, leaving: bool):
        """상자에서 나가는(들어오는) 자리. (변의 점, 첫 격자 점, 방향, 비용)"""
        l, t, r, b = self.boxes[index]
        cx, cy = (l + r) // 2, (t + b) // 2
        cx, cy = round(cx / STEP) * STEP, round(cy / STEP) * STEP
        found = []
        xs = range(_up_to(l + STEP), _down_to(r - STEP) + 1, STEP) if bar else [cx]
        for x in xs:
            found.append(((x, b), (x, _up_to(b + STEP)), DOWN, 0 if leaving else 14))
            found.append(((x, t), (x, _down_to(t - STEP)), UP, 14 if leaving else 0))
        if not bar:
            found.append(((r, cy), (_up_to(r + STEP), cy), RIGHT, 5))
            found.append(((l, cy), (_down_to(l - STEP), cy), LEFTWARD, 5))
        return [(edge, point, way, cost + self.SHARED_PORT * self.ports[(index, edge)])
                for edge, point, way, cost in found if point not in self.blocked]

    def route(self, tail: int, head: int, tail_bar: bool, head_bar: bool) -> list[tuple[int, int]]:
        goals = defaultdict(list)
        for edge, point, way, cost in self.stubs(head, head_bar, False):
            goals[point].append(((-way[0], -way[1]), edge, cost))
        heap, best, came, count = [], {}, {}, 0
        for edge, point, way, cost in self.stubs(tail, tail_bar, True):
            state = (point, way)
            if cost < best.get(state, 1e9):
                best[state] = cost
                came[state] = (None, edge)
                heapq.heappush(heap, (cost, count, state)); count += 1
        finish = None
        while heap:
            cost, _, state = heapq.heappop(heap)
            if finish is not None and cost >= finish[0]:
                break
            if cost > best[state]:
                continue
            point, way = state
            for into, edge, extra in goals.get(point, ()):
                total = cost + extra + (0 if into == way else self.BEND)
                if into != (-way[0], -way[1]) and (finish is None or total < finish[0]):
                    finish = (total, state, edge)
            for nxt in (DOWN, RIGHT, LEFTWARD, UP):
                if nxt == (-way[0], -way[1]):
                    continue
                x, y = point[0] + nxt[0] * STEP, point[1] + nxt[1] * STEP
                if (x, y) in self.blocked or not (self.area[0] <= x <= self.area[2] and self.area[1] <= y <= self.area[3]):
                    continue
                price = cost + 1 + (self.BEND if nxt != way else 0)
                if self.used.get(frozenset((point, (x, y)))):
                    price += self.OVERLAP
                if (1 - (nxt[1] != 0)) in self.visited.get((x, y), ()):
                    price += self.CROSS
                if nxt[1] and any(abs(x - border) < STEP for border in self.borders):
                    price += 3                           # 구획의 경계선 위를 따라가지 않는다
                new = ((x, y), nxt)
                if price < best.get(new, 1e9):
                    best[new] = price
                    came[new] = (state, None)
                    heapq.heappush(heap, (price, count, new)); count += 1
        if finish is None:
            raise DocError("화살표가 지나갈 길을 찾지 못했습니다. 노드를 다른 구획에 두거나 다이어그램을 나누세요.")
        path, state = [finish[2]], finish[1]
        while state is not None:
            path.append(state[0])
            previous, start = came[state]
            if previous is None:
                path.append(start)
            state = previous
        path.reverse()
        self._remember(tail, head, path)
        return simplify(path)

    def _remember(self, tail: int, head: int, path: list[tuple[int, int]]):
        self.ports[(tail, path[0])] += 1
        self.ports[(head, path[-1])] += 1
        for a, b in zip(path[1:-1], path[2:-1]):
            self.used[frozenset((a, b))].add((tail, head))
            for point in (a, b):
                self.visited[point].add(int(a[0] == b[0]))


def simplify(path: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """같은 줄 위의 가운데 점을 뺀다."""
    points = []
    for point in path:
        if points and point == points[-1]:
            continue
        while len(points) >= 2 and (points[-2][0] == points[-1][0] == point[0] or points[-2][1] == points[-1][1] == point[1]):
            points.pop()
        points.append(point)
    return points


# --------------------------------------------------------------------------- 라벨

def label_anchor(points) -> tuple[tuple[int, int], tuple[int, int]]:
    """StarUML 이 가운데 라벨의 기준으로 삼는 점과 방향 점(PEdgeParasiticView.ArrangeObject 의 epMiddle)."""
    middle = len(points) // 2 - (1 if len(points) % 2 == 0 else 0)
    p1, p2 = points[middle], points[middle + 1]
    if len(points) % 2 == 0:
        p1 = (int((p1[0] + p2[0]) / 2), int((p1[1] + p2[1]) / 2))
    return p1, p2


def polar(points, centre: tuple[float, float]) -> tuple[str, int]:
    """라벨의 가운데를 centre 에 놓는 (Alpha, Distance)."""
    p1, p2 = label_anchor(points)
    dx, dy = centre[0] - p1[0], centre[1] - p1[1]
    alpha = math.atan2(p2[1] - p1[1], p2[0] - p1[0]) - math.atan2(dy, dx)
    alpha = math.atan2(math.sin(alpha), math.cos(alpha))
    return f"{alpha:.13f}", round(math.hypot(dx, dy))


def _hits(a, b, gap: int = 0) -> bool:
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def place_label(text: str, points, boxes, labels, routes, borders) -> tuple[float, float]:
    """라벨의 가운데 자리. 화살표가 나오는 쪽에 가깝고, 상자와 다른 라벨과 선에 걸치지 않는 곳을 고른다."""
    width, height = label_width(text), LINE_HEIGHT
    best = None
    walked = 0
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        length = abs(x2 - x1) + abs(y2 - y1)
        for along in range(10, max(length, 11), 5):
            share = min(along / length, 1) if length else 0
            x, y = x1 + (x2 - x1) * share, y1 + (y2 - y1) * share
            # 선 바로 옆이 먼저고, 옆에 다른 선이 나란히 지나가면 한두 칸 더 바깥도 본다.
            spots = []
            for extra in (0, 14, 28):
                if x1 == x2:
                    spots += [(x + width / 2 + 5 + extra, y, extra), (x - width / 2 - 5 - extra, y, extra)]
                else:
                    spots += [(x, y - height / 2 - 3 - extra, extra), (x, y + height / 2 + 3 + extra, extra)]
            for side, (cx, cy, extra) in enumerate(spots):
                rect = (cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2)
                cost = walked + along + (side % 2) * 8 + extra * 4
                cost += 1000 * sum(_hits(rect, box, 2) for box in boxes) + 1000 * sum(_hits(rect, l, 2) for l in labels)
                for route in routes:
                    for (ax, ay), (bx, by) in zip(route, route[1:]):
                        if _hits(rect, (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)), 1):
                            cost += 200
                cost += 200 * sum(rect[0] < border < rect[2] for border in borders)
                if best is None or cost < best[0]:
                    best = (cost, (cx, cy), rect)
        walked += length
    labels.append(best[2])
    return best[1]


# --------------------------------------------------------------------------- 만들기

def _check(nodes, flows, lanes):
    """입력을 확인하고 번호로 바꾼다."""
    if not nodes:
        raise DocError("nodes 에 노드를 적어야 합니다.")
    lane_index: dict[str, int] = {}
    for spec in lanes:
        alias = spec.get("as") or spec.get("name")
        if not spec.get("name"):
            raise DocError(f"구획(lanes)에는 name 이 있어야 합니다: {spec}")
        if alias in lane_index:
            raise DocError(f"구획의 \"as\" 가 겹칩니다: {alias!r}")
        lane_index[alias] = len(lane_index)
    index: dict[str, int] = {}
    lane_of = []
    for spec in nodes:
        alias, kind = spec.get("as"), spec.get("kind", "action")
        if not alias or alias in index:
            raise DocError(f"노드마다 서로 다른 \"as\" 가 필요합니다: {spec}")
        if kind not in KINDS:
            raise DocError(f"모르는 노드 종류입니다: {kind!r} ({', '.join(KINDS)} 중 하나)")
        if kind in NAMED and not spec.get("name"):
            raise DocError(f"노드 '{alias}' 에는 name 이 있어야 합니다.")
        if spec.get("lane") is not None and spec["lane"] not in lane_index:
            raise DocError(f"노드 '{alias}' 의 구획을 찾을 수 없습니다: {spec['lane']!r}")
        index[alias] = len(index)
        lane_of.append(lane_index.get(spec.get("lane")))
    pairs = []
    for spec in flows:
        for end in ("from", "to"):
            if spec[end] not in index:
                raise DocError(f"화살표가 없는 노드를 가리킵니다: {spec[end]!r}")
        if spec["from"] == spec["to"]:
            raise DocError(f"자기 자신으로 가는 화살표는 그릴 수 없습니다: {spec['from']!r}")
        pairs.append((index[spec["from"]], index[spec["to"]]))
    if lanes:
        # 구획을 적지 않은 노드는 이어진 노드의 구획을 따른다(시작점, 판단, 막대에서 흔하다).
        for _ in range(len(nodes)):
            for a, b in pairs:
                if lane_of[b] is None and lane_of[a] is not None:
                    lane_of[b] = lane_of[a]
            for a, b in pairs:
                if lane_of[a] is None and lane_of[b] is not None:
                    lane_of[a] = lane_of[b]
    return pairs, [0 if lane is None else lane for lane in lane_of]


def lay_out(kinds, names, pairs, lane_of, lane_names, sizes=None, room=None, below=None):
    """(노드마다의 상자, 화살표마다의 점 목록, 구획마다의 상자)

    sizes 는 노드마다의 크기(없으면 node_size). room 은 {노드: 오른쪽에 비워 둘 폭}으로, 자기 전이의 고리와
    라벨이 들어갈 자리다. 그 자리로는 다른 선이 지나가지 않는다. below 는 {노드: 폭}으로, 노드 아래에서
    나가는 선의 오른쪽에 라벨 자리를 비워 둔다. 돌아가는 선이 그 라벨을 가로지르지 않게 한다.
    """
    room = room or {}
    below = below or {}
    count = len(kinds)
    starts = [i for i, kind in enumerate(kinds) if kind == "initial"]
    rank, back = rank_nodes(count, pairs, starts)
    row = split_rows(kinds, rank)
    column = assign_columns(count, pairs, back, row, lane_of, kinds)
    sizes = sizes or [node_size(kind, name) for kind, name in zip(kinds, names)]

    lane_boxes, centre_x, x = [], {}, LEFT
    for lane in range(max(len(lane_names), 1)):
        members = [i for i in range(count) if lane_of[i] == lane]
        left = x
        x += LANE_PAD
        for col in sorted({column[i] for i in members}):
            width = max(sizes[i][0] for i in members if column[i] == col)
            width = _up_to(width / 2) * 2
            for i in members:
                if column[i] == col:
                    centre_x[i] = _up_to(x) + width // 2
            extra = max([max(room.get(i, 0), below.get(i, 0) + 12 - width // 2) for i in members if column[i] == col])
            x = _up_to(x) + width + extra + COLUMN_GAP
        x += (LANE_PAD - COLUMN_GAP) if members else LANE_PAD
        if lane_names:
            x = max(x, left + label_width(lane_names[lane]) + 20)
        x = _up_to(x)
        lane_boxes.append([left, TOP, x - left, 0])

    centre_y, y = {}, TOP + (LANE_HEADER if lane_names else 0)
    for r in sorted(set(row)):
        height = max(sizes[i][1] for i in range(count) if row[i] == r)
        height = _up_to(height / 2) * 2
        for i in range(count):
            if row[i] == r:
                centre_y[i] = _up_to(y) + height // 2
        y = _up_to(y) + height + ROW_GAP
    bottom = max(y - ROW_GAP + LANE_PAD, TOP + (LANE_MIN_HEIGHT if lane_names else 0))
    for box in lane_boxes:
        box[3] = bottom - TOP

    boxes = []
    for i in range(count):
        width, height = sizes[i]
        cx = centre_x[i]
        if kinds[i] in BARS:
            # 막대는 이어진 노드들을 덮을 만큼 늘인다. 선이 꺾이지 않고 내려온다.
            around = [centre_x[b if a == i else a] for n, (a, b) in enumerate(pairs) if i in (a, b) and n not in back]
            low, high = min(around + [cx]) - 30, max(around + [cx]) + 30
            width = max(high - low, BAR_LENGTH)
            cx = (low + high) // 2
        left = cx - width // 2
        top = centre_y[i] - height // 2
        boxes.append((left, top, left + width, top + height))

    borders = [box[0] for box in lane_boxes] + [lane_boxes[-1][0] + lane_boxes[-1][2]] if lane_names else []
    right = lane_boxes[-1][0] + lane_boxes[-1][2]
    router = Router(boxes, (LEFT, TOP + (LANE_HEADER - 10 if lane_names else 0), right, _up_to(bottom + 20)), borders)
    for i, extra in room.items():
        l, t, r, b = boxes[i]
        router.block((r + 1, t - 30, r + extra, b))
    for i, extra in below.items():
        l, t, r, b = boxes[i]
        cx = (l + r) // 2
        router.block((cx + STEP + 1, b + STEP, cx + extra + 10, b + ROW_GAP - STEP))
    routes: list = [None] * len(pairs)

    def order(n):
        a, b = pairs[n]
        return n in back, abs(row[b] - row[a]), abs(centre_x[a] - centre_x[b]), n
    for n in sorted(range(len(pairs)), key=order):
        a, b = pairs[n]
        routes[n] = router.route(a, b, kinds[a] in BARS, kinds[b] in BARS)
    return boxes, routes, lane_boxes, borders


def build_activity(document, owner, name: str, nodes: list[dict], flows: list[dict], lanes: list[dict] | None = None):
    """owner 아래에 액티비티 다이어그램 하나를 만든다. (다이어그램 요소, 알릴 말 목록)을 돌려준다.

    owner 가 패키지면 UMLActivityGraph 를 새로 만들고, UMLActivityGraph 면 그 안에 다이어그램을 더한다.
    한 그래프 안에 같은 이름의 구획이 있으면 새로 만들지 않고 그것을 쓴다.
    """
    lanes = lanes or []
    pairs, lane_of = _check(nodes, flows, lanes)
    kinds = [spec.get("kind", "action") for spec in nodes]
    names = [spec.get("name", "") for spec in nodes]
    boxes, routes, lane_boxes, borders = lay_out(kinds, names, pairs, lane_of, [l["name"] for l in lanes])

    create = document.create
    made_before = set(document.index)
    reuse = owner.type == "UMLActivityGraph"
    try:
        graph = owner if reuse else create("UMLActivityGraph", owner, attrs={"Name": name})
        top = graph.owned.get("Top") or create("UMLCompositeState", graph, "Top", attrs={"Name": "TOP"})
        known = {p.name: p for p in graph.cols.get("Partitions", [])}
        partitions = [known.get(l["name"]) or create("UMLPartition", graph, "Partitions", attrs={
                          "Name": l["name"], **({"Documentation": l["doc"]} if l.get("doc") else {}),
                          **({"StereotypeName": l["stereotype"]} if l.get("stereotype") else {})}) for l in lanes]
        models = []
        for spec, kind in zip(nodes, kinds):
            type_name, _, pseudo = KINDS[kind]
            attrs = {"Name": spec.get("name", "")} if spec.get("name") else {}
            if pseudo:
                attrs["PseudostateKind"] = pseudo
            if spec.get("stereotype"):
                attrs["StereotypeName"] = spec["stereotype"]
            if spec.get("doc"):
                attrs["Documentation"] = spec["doc"]
            models.append(create(type_name, top, "Subvertices", attrs=attrs, force=True))
        transitions = []
        for spec, (a, b) in zip(flows, pairs):
            attrs = {}
            if spec.get("name"):
                attrs["Name"] = spec["name"]
            if spec.get("guard"):
                attrs["GuardCondition"] = spec["guard"]
            if spec.get("stereotype"):
                attrs["StereotypeName"] = spec["stereotype"]
            if spec.get("doc"):
                attrs["Documentation"] = spec["doc"]
            transitions.append(create("UMLTransition", graph, "Transitions", attrs=attrs,
                                      refs={"Source": models[a], "Target": models[b]}, force=True))

        diagram = create("UMLActivityDiagram", graph, attrs={"Name": name})
        view = create("UMLActivityDiagramView", diagram, "DiagramView")
        colors = {"LineColor": LINE_COLOR, "FillColor": FILL_COLOR}
        for partition, (left, top_, width, height) in zip(partitions, lane_boxes):
            lane = create("UMLSwimlaneView", view, "OwnedViews",
                          attrs={**colors, "Left": left, "Top": top_, "Width": width, "Height": height},
                          refs={"Model": partition})
            create("LabelView", lane, "NameLabel", {"Text": partition.name})
        shapes = []
        for model, kind, (l, t, r, b) in zip(models, kinds, boxes):
            shape = create(KINDS[kind][1], view, "OwnedViews",
                           attrs={**colors, "Left": l, "Top": t, "Width": r - l, "Height": b - t}, refs={"Model": model})
            if kind in NAMED:
                compartment = create("UMLNameCompartmentView", shape, "NameCompartment")
                create("LabelView", compartment, "NameLabel", {"Text": model.name})
                stereotype = model.attrs.get("StereotypeName", "")
                create("LabelView", compartment, "StereotypeLabel",
                       {"Text": f"<<{stereotype}>>"} if stereotype else {"Visible": False})
                create("LabelView", compartment, "PropertyLabel", {"Visible": False})
            shapes.append(shape)
        labels: list = []
        for spec, transition, (a, b), points in zip(flows, transitions, pairs, routes):
            line = create("UMLTransitionView", view, "OwnedViews",
                          attrs={**colors, "LineStyle": "lsRectilinear",
                                 "Points": ";".join(f"{x},{y}" for x, y in points)},
                          refs={"Model": transition, "Head": shapes[b], "Tail": shapes[a]})
            text = transition_text(spec.get("name", ""), spec.get("guard", ""))
            alpha, distance = HALF_PI, 15
            if text:
                alpha, distance = polar(points, place_label(text, points, boxes, labels, routes, borders))
            create("EdgeLabelView", line, "NameLabel",
                   {**({"Text": text} if text else {"Visible": False}), "Alpha": alpha, "Distance": distance},
                   {"Model": transition})
            create("EdgeLabelView", line, "StereotypeLabel", {"Visible": False, "Alpha": HALF_PI, "Distance": 30},
                   {"Model": transition})
            create("EdgeLabelView", line, "PropertyLabel", {"Visible": False, "Alpha": "-" + HALF_PI, "Distance": 15},
                   {"Model": transition})
    except Exception:
        # 반쯤 만든 것을 남기지 않는다.
        for el in [e for e in list(document.elements()) if e.guid not in made_before]:
            if el.guid in document.index:
                document.delete(el)
        raise

    notes = []
    for spec, kind in zip(nodes, kinds):
        if kind not in NAMED and spec.get("name"):
            notes.append(f"'{spec['name']}' 은(는) 모델에만 이름이 남고 그림에는 나오지 않습니다"
                         f"(StarUML 은 {kind} 의 이름을 그리지 않습니다). 조건은 화살표의 guard 로 적습니다.")
    for i, spec in enumerate(nodes):
        outs = [f for f, (a, _) in zip(flows, pairs) if a == i]
        if kinds[i] == "decision" and len(outs) > 1 and any(not f.get("guard") and not f.get("name") for f in outs):
            notes.append(f"판단 '{spec['as']}' 에서 나가는 화살표 중 조건(guard)이 없는 것이 있습니다.")
    touched = {i for pair in pairs for i in pair}
    loose = [spec["as"] for i, spec in enumerate(nodes) if i not in touched and len(nodes) > 1]
    if loose:
        notes.append("어떤 화살표와도 이어지지 않은 노드가 있습니다: " + ", ".join(loose))
    return diagram, notes


# --------------------------------------------------------------------------- 되읽기와 지우기

def _rect(view) -> tuple[int, int, int, int]:
    left, top = int(view.attrs.get("Left", 0)), int(view.attrs.get("Top", 0))
    return left, top, left + int(view.attrs.get("Width", 0)), top + int(view.attrs.get("Height", 0))


def describe_activities(document) -> list[dict]:
    """파일에 있는 액티비티 다이어그램을 activity 편집과 같은 형식으로 되읽는다."""
    kind_of = {}
    for kind, (type_name, _, pseudo) in KINDS.items():
        kind_of.setdefault((type_name, pseudo), kind)
    result = []
    for diagram in [e for e in document.elements() if e.type == "UMLActivityDiagram"]:
        view = diagram.owned.get("DiagramView")
        views = list(view.cols.get("OwnedViews", [])) if view is not None else []
        model = lambda v: document.index.get(v.refs["Model"].guid) if "Model" in v.refs else None
        lanes, nodes, flows, unread, lost = [], [], [], defaultdict(int), []
        carry = sys.modules["staruml5_doc"].carry
        lane_views = sorted((v for v in views if v.type == "UMLSwimlaneView" and model(v) is not None), key=_rect)
        lane_rects = [(_rect(v), model(v).name) for v in lane_views]
        for number, v in enumerate(lane_views, 1):
            lanes.append({"as": f"lane{number}", "name": model(v).name})
            lost += carry(lanes[-1], model(v), model(v).name, slots=("Views",))
        alias = {}
        for v in sorted((v for v in views if "Head" not in v.refs), key=lambda v: (_rect(v)[1], _rect(v)[0])):
            if v.type == "UMLSwimlaneView":
                continue
            m = model(v)
            kind = kind_of.get((m.type, m.attrs.get("PseudostateKind"))) if m is not None else None
            if kind is None:
                unread[m.type if m is not None else v.type] += 1
                continue
            alias[v.guid] = f"n{len(alias) + 1}"
            one = {"as": alias[v.guid], "kind": kind}
            if m.name and kind in NAMED:
                one["name"] = m.name
            lost += carry(one, m, m.name or kind, attrs=("PseudostateKind",),
                          slots=("Incomings", "Outgoings", "Views"))
            l, t, r, b = _rect(v)
            for number, (box, _) in enumerate(lane_rects, 1):
                if box[0] <= (l + r) / 2 < box[2]:
                    one["lane"] = f"lane{number}"
                    break
            nodes.append(one)
        for v in (v for v in views if "Head" in v.refs):
            m = model(v)
            tail, head = alias.get(v.refs["Tail"].guid), alias.get(v.refs["Head"].guid)
            if m is None or m.type != "UMLTransition" or tail is None or head is None:
                unread[m.type if m is not None else v.type] += 1
                continue
            one = {"from": tail, "to": head}
            if m.attrs.get("GuardCondition"):
                one["guard"] = m.attrs["GuardCondition"]
            if m.name:
                one["name"] = m.name
            lost += carry(one, m, f"{tail} -> {head}", attrs=("GuardCondition",),
                          slots=("Views",), refs=("Source", "Target"))
            flows.append(one)
        top = {"delete": {"op": "delete", "target": f"guid:{diagram.guid}", "with_contents": True},
               "in": f"guid:{diagram.parent.guid}", "name": diagram.name}
        lost += carry(top, diagram, diagram.name, slots=("DiagramView",))
        if lost:
            unread["attributes"] = lost
        unread.update(rebuild_losses(document, diagram))
        result.append({**top, "lanes": lanes, "nodes": nodes, "flows": flows, "not_read": dict(unread)})
    return result


# 모델과 그림이 한 몸이라 그림과 함께 모델을 지워도 되는 다이어그램
WITH_CONTENTS = {"UMLActivityDiagram", "UMLStatechartDiagram"}


def _drawn(document, diagram) -> tuple[set, set]:
    """(이 그림에 그려진 모델 guid, 다른 그림에 그려진 모델 guid)."""
    inside = {e.guid for e in diagram.walk()}
    drawn_here, drawn_elsewhere = set(), set()
    for el in document.elements():
        if "Model" in el.refs and el.parent is not None and el.slot == "OwnedViews":
            (drawn_here if el.guid in inside else drawn_elsewhere).add(el.refs["Model"].guid)
    return drawn_here, drawn_elsewhere


def rebuild_losses(document, diagram) -> dict:
    """이 그림을 with_contents 로 지우고 다시 만들 때 되돌릴 수 없는 것. describe_* 의 not_read 에 붙인다.

    StarUML 에서 그림의 Delete 는 상자만 지우고 모델 요소는 남긴다. 그래서 실무 파일에는 그림에 없는 노드와
    전이가 흔하다. 지울 노드에 걸린 그런 전이는 함께 지워지고, 다른 그림에도 그려진 요소는 지우지 않아서
    다시 만들면 같은 이름이 하나 더 생긴다.
    """
    here, elsewhere = _drawn(document, diagram)
    doomed = here - elsewhere
    graph = diagram.parent
    lost = sum(1 for t in graph.cols.get("Transitions", []) if isinstance(t, type(diagram)) and t.guid not in here
               and any(r in t.refs and t.refs[r].guid in doomed for r in ("Source", "Target")))
    shared = sum(1 for guid in here & elsewhere if guid in document.index
                 and document.index[guid].type not in ("UMLPartition",))
    view = diagram.owned.get("DiagramView")
    seen: dict = {}
    for v in (view.cols.get("OwnedViews", []) if view is not None else []):
        if "Model" in v.refs and "Head" not in v.refs and v.type != "UMLSwimlaneView":
            seen[v.refs["Model"].guid] = seen.get(v.refs["Model"].guid, 0) + 1
    twice = sum(n - 1 for n in seen.values() if n > 1)
    found = {}
    if lost:
        found["그림에 없는 전이(함께 지워짐)"] = lost
    if twice:
        found["한 그림에 두 번 그려진 요소(다시 만들면 둘로 나뉨)"] = twice
    if shared:
        found["다른 그림에도 그려진 요소(다시 만들면 하나 더 생김)"] = shared
    return found


def delete_with_contents(document, diagram) -> int:
    """다이어그램과, 그 그림에만 그려진 모델 요소(노드, 전이, 구획, 상태 ...)를 지운다. 비게 된 그래프는 남긴다."""
    if diagram.type not in WITH_CONTENTS:
        raise DocError("with_contents 는 " + ", ".join(sorted(WITH_CONTENTS)) + " 를 지울 때만 쓸 수 있습니다.")
    drawn_here, drawn_elsewhere = _drawn(document, diagram)
    count = document.delete(diagram)
    for guid in sorted(drawn_here - drawn_elsewhere):
        if guid in document.index:
            count += document.delete(document.index[guid])
    return count
