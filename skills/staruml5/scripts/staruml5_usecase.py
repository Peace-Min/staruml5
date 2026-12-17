#!/usr/bin/env python3
"""StarUML 5.0 유스케이스 다이어그램을 통째로 만든다.

클래스 다이어그램과 같은 방식이다. 액터, 유스케이스, 관계는 먼저 모델에 만들어 두고,
여기서는 그것을 가리키는 상자와 선을 다이어그램에 놓는다.

파일에 들어가는 구조 (StarUML 이 저장한 실제 파일에서 확인):

    패키지
      UMLUseCaseDiagram > UMLUseCaseDiagramView
        UMLSystemBoundaryView (모델 없음, Caption)
        UMLActorView, UMLUseCaseView (Model -> 액터, 유스케이스)
        UMLAssociationView / UMLIncludeView / UMLExtendView / UMLGeneralizationView / UMLDependencyView

선은 꺾지 않고 곧게 긋는다(StarUML 의 기본인 lsOblique). 양 끝은 StarUML 이 그릴 때 상자의 경계에
다시 붙인다.

자리: 액터는 왼쪽(지정하면 오른쪽), 유스케이스는 시스템 경계 안에 세로 줄로 놓는다. 액터와 직접 이어진
유스케이스가 첫째 줄이고, 포함되거나 확장하는 유스케이스가 그 오른쪽 줄이다.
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


cls = _load("staruml5_class")
act = _load("staruml5_activity")
DocError = _load("staruml5_doc").DocError
label_width, LINE_HEIGHT = cls.label_width, cls.LINE_HEIGHT

NODE_VIEWS = {"UMLActor": "UMLActorView", "UMLUseCase": "UMLUseCaseView"}
# 관계 종류 -> (선 종류, 꼬리 쪽 참조, 머리 쪽 참조). 화살촉은 머리 쪽에 그려진다.
EDGE_VIEWS = {
    "UMLAssociation": ("UMLAssociationView", None, None),
    "UMLInclude": ("UMLIncludeView", "Base", "Addition"),          # 포함하는 쪽 -> 포함되는 쪽
    "UMLExtend": ("UMLExtendView", "Extension", "Base"),           # 확장하는 쪽 -> 확장되는 쪽
    "UMLGeneralization": ("UMLGeneralizationView", "Child", "Parent"),
    "UMLDependency": ("UMLDependencyView", "Client", "Supplier"),
}
# 유스케이스끼리의 관계에서 왼쪽 줄에 놓을 끝. 포함하는 쪽, 확장되는 쪽, 부모, 쓰는 쪽이 왼쪽이다.
LEFT_END = {"UMLInclude": "tail", "UMLExtend": "head", "UMLGeneralization": "head", "UMLDependency": "tail",
            "UMLAssociation": "tail"}

USECASE_WIDTH, USECASE_HEIGHT = 95, 45      # DEFAULT_USECASE_WIDTH, HEIGHT (UMLViews.pas)
LEFT, TOP = 40, 40
ACTOR_GAP = 90                  # 액터와 시스템 경계 사이
COLUMN_GAP = 100                # 유스케이스 줄 사이. <<include>> 라벨이 들어갈 자리다.
ROW_GAP = 25                    # 같은 줄의 유스케이스 사이
ACTOR_ROW_GAP = 30
PAD_X, PAD_TOP, PAD_BOTTOM = 40, 50, 40     # 시스템 경계 안쪽 여백. 위는 제목 자리다.


def usecase_size(model) -> tuple[int, int]:
    """유스케이스 타원의 크기. 이름 칸에 외접하는 타원이다(PUMLUseCaseView.ArrangeObject)."""
    stereotype = cls.stereotype_text(model, "UMLUseCaseView")
    width = label_width(model.name, bold=True)
    height = LINE_HEIGHT
    if stereotype:
        width = max(width, label_width(stereotype))
        height += LINE_HEIGHT
    width += 2 * cls.COMPARTMENT_MARGIN
    height += 2 * cls.COMPARTMENT_TOP_BOTTOM + cls.COMPARTMENT_INTERVAL
    return max(int(1.41421356 * width), USECASE_WIDTH), max(int(1.41421356 * height + 2), USECASE_HEIGHT)


def _clip(box, toward) -> tuple[int, int]:
    """box 의 가운데에서 toward 로 가는 선이 box 의 테두리와 만나는 점."""
    (left, top), (width, height) = box
    cx, cy = left + width / 2, top + height / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return round(cx), round(cy)
    scale = min(width / 2 / abs(dx) if dx else 10 ** 9, height / 2 / abs(dy) if dy else 10 ** 9)
    return round(cx + dx * scale), round(cy + dy * scale)


def _crosses(p, q, rect, gap: int = 2) -> bool:
    """선분 p-q 가 rect 를 지나는지(Liang-Barsky)."""
    low, high = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for step, room in ((-dx, p[0] - rect[0] + gap), (dx, rect[2] + gap - p[0]),
                       (-dy, p[1] - rect[1] + gap), (dy, rect[3] + gap - p[1])):
        if step == 0:
            if room < 0:
                return False
        elif step < 0:
            low = max(low, room / step)
        else:
            high = min(high, room / step)
    return low <= high


def place_stereotype(text: str, line, lines, boxes, labels) -> tuple[str, int]:
    """<<include>>, <<extend>> 라벨의 (Alpha, Distance). 제 선에 붙고 다른 선과는 떨어진 곳을 고른다.

    StarUML 의 기본값(선의 진행 방향 왼쪽으로 30)을 쓰면 두 선이 가까울 때 라벨이 옆 선에 붙어
    include 와 extend 가 바뀐 것처럼 보인다.
    """
    (x1, y1), (x2, y2) = line
    length = math.hypot(x2 - x1, y2 - y1) or 1
    nx, ny = (y2 - y1) / length, (x1 - x2) / length
    width, height = label_width(text), LINE_HEIGHT
    away = width / 2 * abs(nx) + height / 2 * abs(ny) + 4
    best = None
    for share in (0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72, 0.2, 0.8):
        for side in (1, -1):
            cx, cy = x1 + (x2 - x1) * share + nx * away * side, y1 + (y2 - y1) * share + ny * away * side
            rect = (cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2)
            cost = abs(share - 0.5) * 20 + (1 if side * ny > 0 else 0)       # 되도록 가운데, 되도록 선의 위
            cost += 1000 * sum(act._hits(rect, box, 2) for box in boxes)
            cost += 1000 * sum(act._hits(rect, label, 2) for label in labels)
            for other in lines:
                if other is not line:
                    cost += 300 if _crosses(*other, rect) else 40 if _crosses(*other, rect, 10) else 0
            if best is None or cost < best[0]:
                best = (cost, (cx, cy), rect)
    labels.append(best[2])
    return act.polar(line, best[1])


def assign_columns(usecases: list[int], edges: list[tuple[int, int, str]], linked_left: set[int],
                   linked_right: set[int] = frozenset()) -> list[list[int]]:
    """유스케이스를 세로 줄에 나눈다. 왼쪽 액터와 이어진 것이 첫째 줄, 거기서 포함, 확장으로 이어진 것이 다음 줄.

    오른쪽 액터하고만 이어진 유스케이스는 다른 유스케이스에 딸려 있으면 그 오른쪽 줄에, 아니면 마지막 줄에 놓는다.
    """
    right_of = defaultdict(set)
    has_left = set()
    for tail, head, kind in edges:
        left, right = (tail, head) if LEFT_END[kind] == "tail" else (head, tail)
        if left != right:
            right_of[left].add(right)
            has_left.add(right)
    roots = ([u for u in usecases if u in linked_left]
             or [u for u in usecases if u not in has_left and u not in linked_right]
             or [u for u in usecases if u not in has_left] or usecases[:1])
    depth = {u: 0 for u in roots}
    queue = list(roots)
    while queue:
        node = queue.pop(0)
        for nxt in sorted(right_of[node]):
            if nxt not in depth:
                depth[nxt] = depth[node] + 1
                queue.append(nxt)
    last = max(depth.values(), default=0)
    columns: list[list[int]] = []
    for u in usecases:
        d = depth.get(u, last if u in linked_right else 0)
        while len(columns) <= d:
            columns.append([])
        columns[d].append(u)
    return [c for c in columns if c]


def build_usecase_diagram(document, owner, name: str, elements: list, columns: list[list] | None = None,
                          right: list | None = None, boundary: str | None = None, relations="auto",
                          resolve=None):
    """owner(패키지) 아래에 유스케이스 다이어그램 하나를 만든다. (다이어그램 요소, 알릴 말 목록)을 돌려준다.

    elements:  그릴 액터와 유스케이스. 액터는 적은 순서대로 위에서 아래로 놓는다.
    columns:   유스케이스의 자리를 직접 정할 때. 왼쪽 줄부터, 줄 안에서는 위에서 아래다.
               elements 의 유스케이스를 빠짐없이 한 번씩 적는다.
    right:     오른쪽에 놓을 액터. 나머지 액터는 왼쪽이다.
    boundary:  시스템 경계의 제목. 주면 유스케이스를 둘러싸는 경계 상자를 그린다.
    relations: "auto" 면 그린 요소들 사이의 연관, 포함, 확장, 일반화, 의존을 모델에서 찾아 모두 그린다.
    """
    resolve = resolve or document.find
    models = [resolve(spec) for spec in elements or []]
    if not models:
        raise DocError("elements 에 그릴 액터와 유스케이스를 적어야 합니다.")
    if len({m.guid for m in models}) != len(models):
        raise DocError("같은 요소를 한 다이어그램에 두 번 넣을 수 없습니다.")
    for model in models:
        if model.type not in NODE_VIEWS:
            raise DocError(f"유스케이스 다이어그램에 그릴 수 없는 종류입니다: {model.type} '{model.name}' "
                           f"(UMLActor, UMLUseCase 중 하나여야 합니다)")
    index_of = {m.guid: i for i, m in enumerate(models)}
    on_right = {resolve(spec).guid for spec in right or []}
    for guid in on_right:
        if guid not in index_of or models[index_of[guid]].type != "UMLActor":
            raise DocError("right 에는 elements 에 있는 액터만 적을 수 있습니다.")

    if relations == "auto":
        wanted = cls.find_relations(document, models, EDGE_VIEWS)
    else:
        wanted = []
        for spec in relations or []:
            relation = resolve(spec)
            ends = cls.relation_ends(relation, EDGE_VIEWS) if relation.type in EDGE_VIEWS else None
            if ends is None or ends[0] not in index_of or ends[1] not in index_of:
                raise DocError(f"그릴 수 없는 관계입니다: {relation.type} '{relation.name}' "
                               f"(양 끝이 모두 이 다이어그램의 요소여야 합니다)")
            wanted.append((relation, models[index_of[ends[0]]], models[index_of[ends[1]]]))
    skipped = [w for w in wanted if w[1] is w[2]]
    wanted = [w for w in wanted if w[1] is not w[2]]
    edges = [(index_of[t.guid], index_of[h.guid], r.type) for r, t, h in wanted]

    actors = [i for i, m in enumerate(models) if m.type == "UMLActor"]
    usecases = [i for i, m in enumerate(models) if m.type == "UMLUseCase"]
    neighbours = defaultdict(set)
    for tail, head, _ in edges:
        neighbours[tail].add(head)
        neighbours[head].add(tail)

    sizes: dict[int, tuple[int, int]] = {}
    shown: dict[int, dict] = {}
    for i, model in enumerate(models):
        if model.type == "UMLActor":
            width, height, shown[i] = cls.box_size(document, model, "UMLActorView", True)
            sizes[i] = (width, height)
        else:
            sizes[i], shown[i] = usecase_size(model), {}     # 유스케이스의 칸은 StarUML 의 기본값대로 숨긴다

    # 유스케이스의 줄
    if columns:
        layout = [[index_of.get(resolve(spec).guid, -1) for spec in column] for column in columns if column]
        if sorted(i for column in layout for i in column) != sorted(usecases):
            raise DocError("columns 에는 elements 의 유스케이스를 빠짐없이 한 번씩 적어야 합니다(액터는 적지 않습니다).")
    else:
        uc_edges = [e for e in edges if e[0] in usecases and e[1] in usecases]
        left_side = {i for i in actors if models[i].guid not in on_right}
        layout = assign_columns(usecases, uc_edges,
                                {u for u in usecases if neighbours[u] & left_side},
                                {u for u in usecases if neighbours[u] & (set(actors) - left_side)})
        # 줄 안의 순서: 이미 놓인 이웃(액터, 왼쪽 줄)의 순서를 따라 선이 덜 엇갈리게 한다.
        rank = {a: n for n, a in enumerate(actors)}
        for column in layout:
            given = {u: n for n, u in enumerate(column)}

            def key(u):
                placed = [rank[n] for n in neighbours[u] if n in rank]
                return (sum(placed) / len(placed) if placed else len(rank), given[u])
            column.sort(key=key)
            # 같은 줄에서 서로 이어진 둘은 붙여 놓는다. 떨어져 있으면 선이 사이의 유스케이스를 지나간다.
            for tail, head, _ in uc_edges:
                if tail in column and head in column and abs(column.index(tail) - column.index(head)) > 1:
                    first, second = sorted((tail, head), key=column.index)
                    column.remove(second)
                    column.insert(column.index(first) + 1, second)
            for n, u in enumerate(column):
                rank[u] = n

    left_actors = [a for a in actors if models[a].guid not in on_right]
    right_actors = [a for a in actors if models[a].guid in on_right]
    positions: dict[int, tuple[int, int]] = {}

    inner_height = max([sum(sizes[u][1] for u in column) + ROW_GAP * (len(column) - 1) for column in layout] or [0])
    for group in (left_actors, right_actors):
        inner_height = max(inner_height, sum(sizes[a][1] for a in group) + ACTOR_ROW_GAP * (len(group) - 1))
    inner_top = TOP + (PAD_TOP if boundary else 0)
    x = LEFT
    if left_actors:
        x += max(sizes[a][0] for a in left_actors) + ACTOR_GAP
    boundary_left = x
    x += PAD_X if boundary else 0
    for column in layout:
        width = max(sizes[u][0] for u in column)
        height = sum(sizes[u][1] for u in column) + ROW_GAP * (len(column) - 1)
        y = inner_top + (inner_height - height) // 2
        for u in column:
            positions[u] = (x + (width - sizes[u][0]) // 2, y)
            y += sizes[u][1] + ROW_GAP
        x += width + COLUMN_GAP
    x -= COLUMN_GAP if layout else 0
    boundary_right = x + (PAD_X if boundary else 0)
    boundary_box = (boundary_left, TOP, boundary_right - boundary_left, PAD_TOP + inner_height + PAD_BOTTOM)

    def place_actors(group: list[int], left: int, width: int):
        """액터를 이어진 유스케이스들의 높이에 맞춰 놓되, 서로 겹치지 않게 한다."""
        def wish(a):
            linked_boxes = [positions[n][1] + sizes[n][1] / 2 for n in neighbours[a] if n in positions]
            return sum(linked_boxes) / len(linked_boxes) if linked_boxes else inner_top + inner_height / 2
        order = sorted(group, key=lambda a: (wish(a), group.index(a)))
        y = None
        for a in order:
            top = round(wish(a) - sizes[a][1] / 2)
            top = max(top, TOP if y is None else y + ACTOR_ROW_GAP)
            positions[a] = (left + (width - sizes[a][0]) // 2, top)
            y = top + sizes[a][1]

    if left_actors:
        place_actors(left_actors, LEFT, max(sizes[a][0] for a in left_actors))
    if right_actors:
        place_actors(right_actors, boundary_right + ACTOR_GAP, max(sizes[a][0] for a in right_actors))

    create = document.create
    diagram = create("UMLUseCaseDiagram", owner, attrs={"Name": name})
    try:
        diagram_view = create("UMLUseCaseDiagramView", diagram, "DiagramView")
        if boundary:
            bottom = max([boundary_box[1] + boundary_box[3]] + [positions[i][1] + sizes[i][1] + PAD_BOTTOM for i in usecases])
            create("UMLSystemBoundaryView", diagram_view, "OwnedViews", attrs={
                "LineColor": cls.LINE_COLOR, "FillColor": cls.FILL_COLOR,
                "Left": boundary_box[0], "Top": boundary_box[1], "Width": boundary_box[2],
                "Height": bottom - boundary_box[1], "Caption": boundary})
        boxes = [cls.add_box(document, diagram_view, model, NODE_VIEWS[model.type], positions[i], sizes[i], shown[i])
                 for i, model in enumerate(models)]
        centre = lambda i: (positions[i][0] + sizes[i][0] / 2, positions[i][1] + sizes[i][1] / 2)
        lines = [[_clip((positions[t], sizes[t]), centre(h)), _clip((positions[h], sizes[h]), centre(t))]
                 for t, h, _ in edges]
        rects = [(*positions[i], positions[i][0] + sizes[i][0], positions[i][1] + sizes[i][1]) for i in range(len(models))]
        labels: list = []
        for (relation, _, _), (t, h, _), points in zip(wanted, edges, lines):
            view_type = EDGE_VIEWS[relation.type][0]
            named = relation.attrs.get("StereotypeName", "")
            text = f"<<{named}>>" if named else cls.FIXED_EDGE_STEREOTYPE.get(view_type, "")
            place = place_stereotype(text, points, lines, rects, labels) if text else None
            cls.add_line(document, diagram_view, relation, view_type, boxes[t], boxes[h], points,
                         rectilinear=False, stereotype_place=place)
    except Exception:
        document.delete(diagram)             # 반쯤 만든 다이어그램을 남기지 않는다
        raise
    notes = [f"자기 자신과 이어진 {r.type} '{r.name}' 은(는) 그리지 않았습니다." for r, _, _ in skipped]
    return diagram, notes


def describe_usecases(document) -> list[dict]:
    """파일에 있는 유스케이스 다이어그램을 usecase_diagram 편집과 같은 형식으로 되읽는다."""
    def spec(el) -> str:
        path = document.qualified_name(el)
        try:
            return path if document.find(path) is el else f"guid:{el.guid}"
        except DocError:
            return f"guid:{el.guid}"

    result = []
    for diagram in [e for e in document.elements() if e.type == "UMLUseCaseDiagram"]:
        view = diagram.owned.get("DiagramView")
        views = list(view.cols.get("OwnedViews", [])) if view is not None else []
        middle = lambda v: int(v.attrs.get("Left", 0)) + int(v.attrs.get("Width", 0)) / 2
        drawn, unread, boundary = [], defaultdict(int), None
        for v in views:
            model = document.index.get(v.refs["Model"].guid) if "Model" in v.refs else None
            if v.type == "UMLSystemBoundaryView" and boundary is None:
                boundary = v.attrs.get("Caption", "") or "System"
            elif model is not None and model.type in NODE_VIEWS and "Head" not in v.refs:
                if all(model is not m for m, _ in drawn):
                    drawn.append((model, v))
            elif model is None or model.type not in EDGE_VIEWS:
                unread[model.type if model is not None else v.type] += 1
        inner = [middle(v) for m, v in drawn if m.type == "UMLUseCase"]
        centre = sum(inner) / len(inner) if inner else 0
        drawn.sort(key=lambda mv: (mv[0].type != "UMLActor", int(mv[1].attrs.get("Top", 0))))
        one = {"delete": {"op": "delete", "target": f"guid:{diagram.guid}"},
               "in": spec(diagram.parent), "name": diagram.name, "elements": [spec(m) for m, _ in drawn]}
        right = [spec(m) for m, v in drawn if m.type == "UMLActor" and inner and middle(v) > centre]
        if right:
            one["right"] = right
        if boundary:
            one["boundary"] = boundary
        one["not_read"] = dict(unread)
        result.append(one)
    return result
