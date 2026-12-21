"""상태, 컴포넌트, 배치, 복합 구조, 역할 기반 시퀀스, 협력 다이어그램 쓰기 시험.

크기와 글자는 StarUML 5.0.2.1570 이 같은 파일을 열어 알려 준 값과 맞춘 것이다.

    python -I -X utf8 tests/test_staruml5_kinds.py
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "skills" / "staruml5" / "scripts"


def _load(name):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


doc_mod = _load("staruml5_doc")
edit = _load("staruml5_edit")
LIBRARY = ROOT / "skills" / "staruml5" / "assets" / "samples" / "library.uml"

CLASSES = [
    {"op": "create", "as": "p", "type": "UMLPackage", "in": "", "name": "P"},
    {"op": "create", "as": "a", "type": "UMLClass", "in": "@p", "name": "Customer"},
    {"op": "create", "as": "b", "type": "UMLClass", "in": "@p", "name": "Shop"},
    {"op": "create", "as": "c", "type": "UMLClass", "in": "@p", "name": "Bank"},
]
TALK = [{"from": "x", "to": "y", "name": "order"}, {"from": "y", "to": "z", "name": "charge"},
        {"from": "z", "to": "y", "name": "ok", "kind": "return"}, {"from": "y", "to": "x", "name": "receipt", "kind": "send"},
        {"from": "y", "to": "y", "name": "record"}]
PEOPLE = [{"as": "x", "class": "@a", "name": "buyer"}, {"as": "y", "class": "@b"}, {"as": "z", "class": "@c"}]


def _box(view):
    l, t = int(view.attrs["Left"]), int(view.attrs["Top"])
    return l, t, l + int(view.attrs["Width"]), t + int(view.attrs["Height"])


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.empty = self.dir / "empty.uml"
        edit.main(["new", str(self.empty), "--title", "T"])

    def apply(self, edits, source=None):
        path = self.dir / "edits.json"
        path.write_text(json.dumps({"edits": edits}, ensure_ascii=False), encoding="utf-8")
        out = self.dir / f"out{len(list(self.dir.glob('out*.uml')))}.uml"
        code = edit.main(["apply", str(source or self.empty), str(path), "-o", str(out)])
        return code, (doc_mod.Document.load(out) if code == 0 else None), out

    @staticmethod
    def of_type(document, type_):
        return [e for e in document.elements() if e.type == type_]


class StatechartTests(Base):
    STATES = {"op": "statechart", "in": "P", "name": "Timer",
              "states": [{"as": "i", "kind": "initial"}, {"as": "idle", "name": "Idle"},
                         {"as": "busy", "name": "Busy", "entry": "startTimer", "do": "work", "exit": "stopTimer"},
                         {"as": "c", "kind": "choice"}, {"as": "f", "kind": "final"}],
              "transitions": [{"from": "i", "to": "idle"},
                              {"from": "idle", "to": "busy", "trigger": "start", "guard": "ready", "effect": "log"},
                              {"from": "busy", "to": "c", "trigger": "done", "trigger_kind": "call"},
                              {"from": "c", "to": "idle", "guard": "more"}, {"from": "c", "to": "f", "guard": "else"},
                              {"from": "busy", "to": "busy", "trigger": "after 5s", "trigger_kind": "time"}]}

    def test_sizes_are_what_staruml_measures(self):
        state = _load("staruml5_state")
        self.assertEqual(state.state_size("Idle", "", []), (80, 40))
        self.assertEqual(state.state_size("Busy", "", ["entry/startTimer", "do/work", "exit/stopTimer"]), (89, 72))

    def test_transition_label_is_written_like_staruml(self):
        state = _load("staruml5_state")
        self.assertEqual(state.transition_text("", ["start"], "ready", ["log"]), "start [ ready ] / log")
        self.assertEqual(state.transition_text("t1", [], "", []), "t1")

    def test_reads_back_as_written_and_boxes_do_not_overlap(self):
        code, document, _ = self.apply(CLASSES[:1] + [self.STATES])
        self.assertEqual(code, 0)
        one = _load("staruml5_state").describe_statecharts(document)[0]
        self.assertEqual(one["not_read"], {})
        self.assertEqual(len(one["states"]), 5)
        self.assertEqual(len(one["transitions"]), 6)
        boxes = [_box(v) for v in self.of_type(document, "UMLStateView") + self.of_type(document, "UMLPseudostateView")]
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (a, b))

    def test_arrow_to_an_unknown_state_leaves_nothing(self):
        bad = dict(self.STATES, transitions=[{"from": "i", "to": "nowhere"}])
        code, _, out = self.apply(CLASSES[:1] + [bad])
        self.assertEqual(code, 2)
        self.assertFalse(out.exists())


class BoxDiagramTests(Base):
    PARTS = [
        {"op": "create", "as": "web", "type": "UMLComponent", "in": "@p", "name": "WebFrontend"},
        {"op": "create", "as": "ord", "type": "UMLComponent", "in": "@p", "name": "OrderService"},
        {"op": "create", "as": "iord", "type": "UMLInterface", "in": "@p", "name": "IOrder"},
        {"op": "create", "as": "ipay", "type": "UMLInterface", "in": "@p", "name": "IPayment"},
        {"op": "create", "as": "svc1", "type": "UMLComponentInstance", "in": "@p", "name": "svc1",
         "refs": {"Classifier": "@ord"}},
        {"op": "create", "type": "UMLRealization", "in": "@p", "refs": {"Client": "@ord", "Supplier": "@iord"}},
        {"op": "create", "type": "UMLDependency", "in": "@p", "refs": {"Client": "@web", "Supplier": "@iord"}},
        {"op": "create", "as": "app", "type": "UMLNode", "in": "@p", "name": "AppServer"},
        {"op": "create", "as": "prod1", "type": "UMLNodeInstance", "in": "@p", "name": "prod1",
         "refs": {"Classifier": "@app"}},
    ]

    def test_component_sizes_and_icons_are_what_staruml_measures(self):
        code, document, _ = self.apply(CLASSES[:1] + self.PARTS + [
            {"op": "component_diagram", "in": "@p", "name": "C", "elements": ["@web", "@ord", "@iord", "@ipay", "@svc1"]}])
        self.assertEqual(code, 0)
        sizes = {document.index[v.refs["Model"].guid].name: _box(v) for v in document.elements()
                 if v.type in ("UMLComponentView", "UMLInterfaceView", "UMLComponentInstanceView")}
        width = {k: b[2] - b[0] for k, b in sizes.items()}
        self.assertEqual((width["WebFrontend"], width["OrderService"], width["IOrder"], width["IPayment"],
                          width["svc1"]), (106, 104, 47, 66, 119))
        icon = next(v for v in document.elements() if v.type == "UMLInterfaceView")
        self.assertEqual(icon.attrs.get("StereotypeDisplay"), "sdkIcon")
        label = next(c for c in document.elements() if c.slot == "NameLabel"
                     and c.parent.parent.type == "UMLComponentInstanceView")
        self.assertEqual((label.attrs["Text"], label.attrs.get("FontStyle")), ("svc1:OrderService", "4"))

    def test_deployment_sizes_are_what_staruml_measures(self):
        code, document, _ = self.apply(CLASSES[:1] + self.PARTS + [
            {"op": "deployment_diagram", "in": "@p", "name": "D", "elements": ["@app", "@prod1"]}])
        self.assertEqual(code, 0)
        sizes = sorted((b[2] - b[0], b[3] - b[1]) for b in map(_box, self.of_type(document, "UMLNodeView")
                                                              + self.of_type(document, "UMLNodeInstanceView")))
        self.assertEqual(sizes, [(85, 55), (103, 55)])

    def test_middle_label_moves_off_its_own_line(self):
        cls = _load("staruml5_class")
        # 짧은 가로 구간 위의 라벨은 기본 자리(위로 15)에서 양옆의 세로 구간에 걸친다.
        points = [(200, 60), (200, 120), (230, 120), (230, 160)]
        alpha, distance = cls._clear_spot(points, 1, "deploy", math.pi / 2, 15, [], [])
        theta = 0.0
        cx = 215 + distance * math.cos(theta + float(alpha))
        cy = 120 - distance * math.sin(theta + float(alpha))
        half = cls.label_width("deploy") / 2
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            touches = (cx - half - 2 < max(ax, bx) + 1 and min(ax, bx) - 1 < cx + half + 2
                       and cy - 8.5 < max(ay, by) + 1 and min(ay, by) - 1 < cy + 8.5)
            self.assertFalse(touches, ((ax, ay), (bx, by), cx, cy))


class CompositeStructureTests(Base):
    def test_parts_ports_and_connectors_are_drawn_once(self):
        code, document, _ = self.apply(CLASSES + [
            {"op": "create", "as": "x1", "type": "UMLAttribute", "in": "@b", "name": "bank", "refs": {"Type_": "@c"}},
            {"op": "create", "as": "x2", "type": "UMLAttribute", "in": "@b", "name": "who", "attrs": {"Multiplicity": "2"},
             "refs": {"Type_": "@a"}},
            {"op": "create", "as": "pt", "type": "UMLPort", "in": "@b", "name": "door"},
            {"op": "create", "as": "k", "type": "UMLConnector", "in": "@b", "name": "pays"},
            {"op": "create", "type": "UMLConnectorEnd", "in": "@k", "refs": {"Role": "@x1"}},
            {"op": "create", "type": "UMLConnectorEnd", "in": "@k", "refs": {"Role": "@x2"}},
            {"op": "composite_structure", "in": "@p", "name": "Inside", "class": "@b"}])
        self.assertEqual(code, 0)
        parts = self.of_type(document, "UMLPartView")
        self.assertEqual(sorted(p.owned["NameCompartment"].owned["NameLabel"].attrs["Text"] for p in parts),
                         ["bank: Bank", "who: Customer[2]"])
        self.assertEqual(len(self.of_type(document, "UMLPortView")), 1)
        self.assertEqual(len(self.of_type(document, "UMLConnectorView")), 1)
        # StarUML 은 부품을 OwnedViews 와 ContainedViews 양쪽에 두지만, 쓸 때는 한 곳에만 둔다(GUID 가 둘이 되지 않게).
        diagram_view = self.of_type(document, "UMLCompositeStructureDiagramView")[0]
        self.assertEqual(sum(v.type == "UMLPartView" for v in diagram_view.cols["OwnedViews"]), 2)


class SequenceRoleTests(Base):
    def test_role_sequence_uses_role_types_and_bold_slash_labels(self):
        code, document, _ = self.apply(CLASSES + [
            {"op": "sequence_role", "in": "@p", "name": "S", "objects": PEOPLE, "messages": TALK}])
        self.assertEqual(code, 0)
        for type_, count in (("UMLCollaboration", 1), ("UMLInteraction", 1), ("UMLSequenceRoleDiagram", 1),
                             ("UMLClassifierRole", 3), ("UMLMessage", 5), ("UMLSeqMessageView", 5),
                             ("UMLObject", 0), ("UMLStimulus", 0)):
            self.assertEqual(len(self.of_type(document, type_)), count, type_)
        labels = [v.owned["NameCompartment"].owned["NameLabel"].attrs for v in
                  self.of_type(document, "UMLSeqClassifierRoleView")]
        self.assertEqual([(a["Text"], a["FontStyle"]) for a in labels],
                         [("/buyer : Customer", "1"), ("/ : Shop", "1"), ("/ : Bank", "1")])

    def test_role_sequence_reads_back(self):
        code, document, _ = self.apply(CLASSES + [
            {"op": "sequence_role", "in": "@p", "name": "S", "objects": PEOPLE, "messages": TALK}])
        self.assertEqual(code, 0)
        one = _load("staruml5_seq").describe_sequences(document)[0]
        self.assertTrue(one["roles"])
        self.assertEqual([(m["from"], m["to"], m["name"]) for m in one["messages"]],
                         [("o1", "o2", "order"), ("o2", "o3", "charge"), ("o3", "o2", "ok"), ("o2", "o1", "receipt"),
                          ("o2", "o2", "record")])
        self.assertEqual(one["not_read"], {"messages": 0, "fragments": 0, "other_views": 0})


class CollaborationTests(Base):
    def make(self, op):
        code, document, out = self.apply(CLASSES + [
            {"op": op, "in": "@p", "name": "C", "objects": PEOPLE, "messages": TALK}])
        self.assertEqual(code, 0)
        return document, out

    def arrow_centres(self, document, arrow_type):
        """StarUML 의 CalcPosition 을 그대로 따라 화살의 가운데와 방향을 구한다."""
        found = []
        for view in self.of_type(document, arrow_type):
            host = document.index[view.refs["HostEdge"].guid]
            points = [tuple(map(int, p.split(","))) for p in host.attrs["Points"].split(";")]
            index = len(points) // 2 - (1 if len(points) % 2 == 0 else 0)
            (x1, y1), (x2, y2) = points[index], points[index + 1]
            theta = math.atan2(-(y2 - y1), x2 - x1)
            alpha, distance = float(view.attrs["Alpha"]), float(view.attrs["Distance"])
            cx = (x1 + x2) / 2 + distance * math.cos(theta + alpha)
            cy = (y1 + y2) / 2 - distance * math.sin(theta + alpha)
            found.append((document.index[view.refs["Model"].guid], host, (cx, cy), (x1, y1), (x2, y2)))
        return found

    def test_every_message_names_its_link(self):
        # 연결선이 없는 메시지는 StarUML 이 다이어그램을 열다 멈춘다.
        for op, message, via in (("collaboration", "UMLStimulus", "CommunicationLink"),
                                 ("collaboration_role", "UMLMessage", "CommunicationConnection")):
            document, _ = self.make(op)
            for m in self.of_type(document, message):
                self.assertIn(via, m.refs, op)

    def test_arrows_sit_beside_their_link_and_point_the_right_way(self):
        document, _ = self.make("collaboration")
        for message, host, (cx, cy), p1, p2 in self.arrow_centres(document, "UMLColStimulusView"):
            link = document.index[host.refs["Model"].guid]
            first = link.cols["Connections"][0].refs["Instance"].guid
            # 연결선에서 떨어져 있다
            if p1 != p2 and p1[0] != p2[0] or p1[1] != p2[1]:
                length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                gap = abs((p2[0] - p1[0]) * (p1[1] - cy) - (p1[0] - cx) * (p2[1] - p1[1])) / length
                self.assertGreater(gap, 5, message.name)
            # 첫째 끝이 보내는 메시지와 거꾸로 가는 메시지는 연결선의 서로 다른 쪽에 있다
            cross = (p2[0] - p1[0]) * (cy - p1[1]) - (p2[1] - p1[1]) * (cx - p1[0])
            forward = message.refs["Sender"].guid == first
            if message.refs["Sender"].guid != message.refs["Receiver"].guid:
                self.assertEqual(cross < 0, forward, message.name)

    def test_object_and_role_labels(self):
        document, _ = self.make("collaboration")
        texts = [v.owned["NameCompartment"].owned["NameLabel"].attrs for v in self.of_type(document, "UMLColObjectView")]
        self.assertEqual([(t["Text"], t["FontStyle"]) for t in texts],
                         [("buyer : Customer", "4"), (" : Shop", "4"), (" : Bank", "4")])
        document, _ = self.make("collaboration_role")
        texts = [v.owned["NameCompartment"].owned["NameLabel"].attrs["Text"]
                 for v in self.of_type(document, "UMLColClassifierRoleView")]
        self.assertEqual(texts, ["/buyer : Customer", " : Shop", " : Bank"])

    def test_reads_back_and_can_be_replaced(self):
        document, out = self.make("collaboration")
        one = _load("staruml5_collab").describe_collaborations(document)[0]
        self.assertEqual(one["not_read"], {})
        self.assertEqual([(m["from"], m["to"], m["name"], m["kind"]) for m in one["messages"]],
                         [("o1", "o2", "order", "call"), ("o2", "o3", "charge", "call"), ("o3", "o2", "ok", "return"),
                          ("o2", "o1", "receipt", "send"), ("o2", "o2", "record", "call")])
        before = len(document.index)
        code, again, _ = self.apply([{"op": "delete", "target": one["set"]},
                                     {"op": "collaboration", "in": "P", "name": "C",
                                      "objects": [{"as": "x", "class": "P::Customer", "name": "buyer"},
                                                  {"as": "y", "class": "P::Shop"}, {"as": "z", "class": "P::Bank"}],
                                      "messages": TALK}], source=out)
        self.assertEqual(code, 0)
        self.assertEqual(len(again.index), before)
        self.assertEqual(len(self.of_type(again, "UMLCollaborationDiagram")), 1)

    def test_message_to_an_unknown_object_leaves_nothing(self):
        code, _, out = self.apply(CLASSES + [
            {"op": "collaboration", "in": "@p", "name": "C", "objects": PEOPLE,
             "messages": [{"from": "x", "to": "nobody", "name": "m"}]}])
        self.assertEqual(code, 2)
        self.assertFalse(out.exists())


class ReeditKeepsWordsTests(Base):
    """되읽고 다시 만들어도 설명과 스테레오타입이 남고, 남길 수 없는 값은 not_read 에 이름이 나온다."""

    def noted(self):
        document = doc_mod.Document.load(LIBRARY)
        marks = {}
        for element in document.elements():
            key = (element.type, element.name)
            if key in {("UMLActionState", "대출 신청"), ("UMLTransition", "lend"), ("UMLPartition", "회원"),
                       ("UMLStimulus", "lend"), ("UMLObject", "kim"), ("UMLCombinedFragment", "")} \
                    or (element.type == "UMLCompositeState" and element.name == "OnLoan"):
                element.attrs["Documentation"] = f"메모 {element.type}"
                marks[element.type] = marks.get(element.type, 0) + 1
        element = next(e for e in document.elements() if e.type == "UMLCompositeState" and e.name == "Overdue")
        element.attrs["StereotypeName"] = "late"
        source = self.dir / "noted.uml"
        document.save(source, overwrite=True)
        return source

    @staticmethod
    def again(one, op):
        body = {k: v for k, v in one.items() if k not in ("delete", "set", "not_read", "roles")}
        for entry in body.get("objects", []):
            entry.pop("class_name", None)
        return [one["delete"] if "delete" in one else {"op": "delete", "target": one["set"]}, {**body, "op": op}]

    def docs(self, document, type_):
        return sorted(e.attrs.get("Documentation", "") for e in self.of_type(document, type_)
                      if e.attrs.get("Documentation"))

    def test_activity_and_statechart_keep_documentation_and_stereotype(self):
        source = self.noted()
        document = doc_mod.Document.load(source)
        act = next(a for a in _load("staruml5_activity").describe_activities(document) if a["name"] == "대출 절차")
        state = next(s for s in _load("staruml5_state").describe_statecharts(document) if s["name"] == "대출 상태")
        self.assertNotIn("attributes", act["not_read"])
        self.assertNotIn("attributes", state["not_read"])
        code, out, _ = self.apply(self.again(act, "activity") + self.again(state, "statechart"), source=source)
        self.assertEqual(code, 0)
        for type_ in ("UMLActionState", "UMLPartition", "UMLCompositeState"):
            self.assertEqual(self.docs(out, type_), self.docs(document, type_), type_)
        self.assertEqual(self.docs(out, "UMLTransition"), self.docs(document, "UMLTransition"))
        overdue = next(e for e in out.elements() if e.type == "UMLCompositeState" and e.name == "Overdue")
        self.assertEqual(overdue.attrs.get("StereotypeName"), "late")

    def test_sequence_and_collaboration_keep_documentation(self):
        source = self.noted()
        document = doc_mod.Document.load(source)
        seq = next(s for s in _load("staruml5_seq").describe_sequences(document) if s["name"] == "도서 대출")
        col = next(c for c in _load("staruml5_collab").describe_collaborations(document) if c["name"] == "대출 협력")
        self.assertNotIn("attributes", seq["not_read"])
        code, out, _ = self.apply(self.again(seq, "sequence") + self.again(col, "collaboration"), source=source)
        self.assertEqual(code, 0)
        for type_ in ("UMLStimulus", "UMLObject", "UMLCombinedFragment"):
            self.assertEqual(self.docs(out, type_), self.docs(document, type_), type_)

    def test_values_a_rebuild_would_drop_are_named(self):
        document = doc_mod.Document.load(LIBRARY)
        node = next(e for e in document.elements() if e.type == "UMLActionState" and e.name == "대출 신청")
        node.attrs["IsDynamic"] = "True"
        state = next(e for e in document.elements() if e.type == "UMLCompositeState" and e.name == "OnLoan")
        state.attrs["Visibility"] = "vkPrivate"
        act = next(a for a in _load("staruml5_activity").describe_activities(document) if a["name"] == "대출 절차")
        sta = next(s for s in _load("staruml5_state").describe_statecharts(document) if s["name"] == "대출 상태")
        self.assertEqual(act["not_read"]["attributes"], ["대출 신청: IsDynamic"])
        self.assertEqual(sta["not_read"]["attributes"], ["OnLoan: Visibility"])


UNTIL_EDIT = {"op": "sequence", "in": "Library", "name": "막대",
              "objects": [{"as": "main", "name": "Main"}, {"as": "task", "name": "Task"},
                          {"as": "link", "name": "Link"}, {"as": "repo", "name": "Repo"}, {"as": "bus", "name": "Bus"}],
              "messages": [
                  {"from": "main", "to": "task", "name": "init", "until": 3},
                  {"from": "task", "to": "repo", "name": "load"},
                  {"from": "repo", "to": "task", "name": "", "kind": "return"},
                  {"from": "bus", "to": "task", "name": "onData", "until": 9},
                  {"from": "task", "to": "task", "name": "parse"},
                  {"from": "task", "to": "link", "name": "connect", "until": 7},
                  {"from": "link", "to": "task", "name": "ack"},
                  {"from": "task", "to": "repo", "name": "save"},
                  {"from": "repo", "to": "task", "name": "", "kind": "return"},
                  {"from": "main", "to": "task", "name": "status"}]}


class UntilTests(Base):
    """활성 막대 길이(until). StarUML 의 PUMLActivationView.ArrangeObject 와 같은 모양이어야 한다."""

    def _apply(self, edits):
        import contextlib
        import io
        path = self.dir / "u.json"
        path.write_text(json.dumps({"edits": edits}, ensure_ascii=False), encoding="utf-8")
        out = self.dir / "u.uml"
        if out.exists():
            out.unlink()
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            code = edit.main(["apply", str(LIBRARY), str(path), "-o", str(out)])
        return code, text.getvalue(), (doc_mod.Document.load(out) if code == 0 else None)

    def arrows(self, document):
        """메시지 번호 순서의 (꺾은 점, 막대 속성)."""
        result = []
        for arrow in document.elements():
            if arrow.type != "UMLSeqStimulusView" or arrow.parent.parent.name != "막대":
                continue
            points = [tuple(map(int, p.split(","))) for p in arrow.attrs["Points"].split(";")]
            bar = arrow.owned["Activation"].attrs
            result.append((points, {k: int(bar[k]) for k in ("Left", "Top", "Height")}, bar.get("Visible", "True")))
        return sorted(result, key=lambda r: r[0][0][1])

    def test_bars_nest_and_arrows_meet_their_edges(self):
        code, text, document = self._apply([UNTIL_EDIT])
        self.assertEqual(code, 0, text)
        a = self.arrows(document)
        bottom = lambda n: a[n - 1][1]["Top"] + a[n - 1][1]["Height"]
        right = lambda n: a[n - 1][1]["Left"] + 13
        self.assertGreater(bottom(1), a[2][0][0][1])            # 1번 막대가 3번 return 아래까지
        self.assertGreater(bottom(4), a[8][0][0][1])            # 4번 막대가 9번까지
        self.assertLess(bottom(4), a[9][0][0][1])               # 10번 전에 끝난다
        self.assertEqual(a[2 - 1][0][0][0], right(1))           # 2번은 1번 막대의 오른쪽 변에서 나간다
        self.assertEqual(a[3 - 1][0][-1][0], right(1))          # 3번 return 은 그 변에 닿는다
        self.assertEqual(a[5 - 1][1]["Left"], a[4 - 1][1]["Left"] + 7)   # 자기 호출 막대는 7 오른쪽
        self.assertEqual(a[7 - 1][1]["Left"], a[4 - 1][1]["Left"] + 7)   # 콜백 막대도
        self.assertEqual(a[7 - 1][0][-1][0], right(7))          # 콜백은 왼쪽으로 와서 자기 막대의 오른쪽 변에 닿는다
        self.assertEqual(a[10 - 1][1]["Height"], 29)            # until 이 없으면 전과 같은 짧은 막대

    def test_until_reads_back_and_survives_a_rebuild(self):
        code, text, document = self._apply([UNTIL_EDIT])
        self.assertEqual(code, 0, text)
        spec = [s for s in _load("staruml5_seq").describe_sequences(document) if s["name"] == "막대"][0]
        self.assertEqual([m.get("until") for m in spec["messages"]], [3, None, None, 9, None, 7, None, None, None, None])

    def test_bad_until_is_refused(self):
        import copy
        for k, value, words in ((3, 9, "until 은 활성 막대가 있는 메시지"), (4, 2, "4 이상 10 이하"),
                                (7, 10, "엇갈립니다"), (4, "9", "정수")):
            bad = copy.deepcopy(UNTIL_EDIT)
            bad["messages"][k - 1]["until"] = value
            code, text, _ = self._apply([bad])
            self.assertNotEqual(code, 0, (k, value))
            self.assertIn(words, text)


class ReviewFixTests(Base):
    """독립 검토(0.3.0)에서 나온 문제의 회귀 시험."""

    def run_apply(self, edits, source=LIBRARY, out=None, force=False):
        import contextlib
        import io
        path = self.dir / "e.json"
        path.write_text(json.dumps({"edits": edits}, ensure_ascii=False), encoding="utf-8")
        out = out or self.dir / "r.uml"
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            code = edit.main(["apply", str(source), str(path), "-o", str(out)] + (["--force"] if force else []))
        return code, text.getvalue(), out

    def test_reader_gives_the_package_a_new_diagram_goes_in(self):
        reader = _load("staruml5_reader")
        md = reader.to_markdown(reader.parse_project(LIBRARY))
        self.assertIn("(ActivityDiagram, 위치: `Library::대출 절차`, 패키지: `Library`", md)
        self.assertIn("패키지: `Library`, guid:", md.split("`도서 대출` (SequenceDiagram")[1])
        self.assertNotIn("패키지:", md.split("`도서 대출 구조` (ClassDiagram")[1].splitlines()[0])

    def test_deleting_a_class_names_the_objects_and_messages_it_breaks(self):
        code, text, _ = self.run_apply([{"op": "delete", "target": "Library::LoanService"}])
        self.assertEqual(code, 0, text)
        self.assertIn("Object의 Classifier 2개", text)
        self.assertIn("CallAction의 Operation 4개", text)
        self.assertIn("'도서 대출'", text)

    def test_misspelt_key_is_refused(self):
        code, text, out = self.run_apply([
            {"op": "create", "as": "c", "type": "UMLClass", "in": "Library", "name": "Torus"},
            {"op": "create", "type": "UMLAttribute", "in": "@c", "name": "r", "attr": {"TypeExpression": "double"}}])
        self.assertNotEqual(code, 0)
        self.assertIn("쓰이지 않은 항목이 있습니다: attr", text)
        self.assertFalse(out.exists())
        code, text, _ = self.run_apply([{"op": "activity", "in": "Library", "name": "a",
                                         "nodes": [{"as": "s", "kind": "initial", "lable": "x"}]}])
        self.assertIn("nodes[1].lable", text)

    def test_drawing_prints_full_path_and_capture_command(self):
        """0.3.1 검토: 결과 경로가 상대 경로로만 나오고, 캡처를 넘기라는 안내가 없었다."""
        code, text, out = self.run_apply([{"op": "class_diagram", "in": "Library", "name": "새 구조",
                                           "elements": ["Library::Book"]}])
        self.assertEqual(code, 0, text)
        self.assertIn(f"결과 파일: {out.resolve()}", text)
        self.assertIn("다음 단계: 그린 다이어그램 1개('새 구조')", text)
        command = [line for line in text.splitlines() if "캡처 명령:" in line][0]
        self.assertIn("capture_diagrams.ps1", command)
        self.assertIn(str(out.resolve().with_name("r_shots")), command)
        made = [e for e in edit.doc_mod.Document.load(out).elements() if e.name == "새 구조"][0]
        self.assertIn(f'-Guid "{made.guid}" -Check', command)

    def test_no_capture_hint_without_a_drawing(self):
        code, text, _ = self.run_apply([{"op": "create", "type": "UMLClass", "in": "Library", "name": "Shelf"}])
        self.assertEqual(code, 0, text)
        self.assertNotIn("캡처 명령:", text)

    def test_list_given_as_text_and_missing_elements_say_so(self):
        code, text, _ = self.run_apply([{"op": "class_diagram", "in": "Library", "name": "d",
                                         "elements": "Library::Book"}])
        self.assertIn("elements 는 목록([...])이어야 합니다", text)
        code, text, _ = self.run_apply([{"op": "class_diagram", "in": "Library", "name": "d",
                                         "element": ["Library::Book"]}])
        self.assertIn("그릴 요소가 없습니다", text)

    def test_role_sequence_readback_with_roles_flag_is_accepted(self):
        seq = next(s for s in _load("staruml5_seq").describe_sequences(doc_mod.Document.load(LIBRARY)) if s.get("roles"))
        code, text, _ = self.run_apply([{"op": "delete", "target": seq["set"]}, {**seq, "op": "sequence_role"}])
        self.assertEqual(code, 0, text)

    def test_file_with_a_single_edit_is_accepted(self):
        path = self.dir / "one.json"
        path.write_text(json.dumps({"op": "create", "type": "UMLClass", "in": "Library", "name": "Solo"}), encoding="utf-8")
        self.assertEqual(edit.main(["apply", str(LIBRARY), str(path), "-o", str(self.dir / "one.uml")]), 0)
        path.write_text(json.dumps({"edit": []}), encoding="utf-8")
        self.assertEqual(edit.main(["apply", str(LIBRARY), str(path), "-o", str(self.dir / "two.uml")]), 2)

    def test_failed_check_keeps_the_old_result_file(self):
        out = self.dir / "kept.uml"
        out.write_bytes(b"old")
        real = edit.validate_file
        edit.validate_file = lambda path: ["일부러 낸 실패"]
        try:
            code, text, _ = self.run_apply([{"op": "create", "type": "UMLClass", "in": "Library", "name": "X"}],
                                           out=out, force=True)
        finally:
            edit.validate_file = real
        self.assertEqual(code, 1)
        self.assertEqual(out.read_bytes(), b"old")
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.endswith(".tmp")], [])


class SampleTests(unittest.TestCase):
    def test_reader_gives_the_guid_a_collaboration_is_deleted_by(self):
        reader = _load("staruml5_reader")
        text = reader.to_markdown(reader.parse_project(LIBRARY), LIBRARY.name)
        found = _load("staruml5_collab").describe_collaborations(doc_mod.Document.load(LIBRARY))
        self.assertEqual(len(found), 2)
        for one in found:
            self.assertIn("지울 때는 " + one["set"], text)

    def test_sample_has_every_kind_of_diagram(self):
        document = doc_mod.Document.load(LIBRARY)
        kinds = {e.type for e in document.elements() if e.type.endswith("Diagram")}
        self.assertEqual(kinds, {
            "UMLClassDiagram", "UMLSequenceDiagram", "UMLUseCaseDiagram", "UMLActivityDiagram",
            "UMLStatechartDiagram", "UMLComponentDiagram", "UMLDeploymentDiagram", "UMLCompositeStructureDiagram",
            "UMLSequenceRoleDiagram", "UMLCollaborationDiagram", "UMLCollaborationRoleDiagram"})


if __name__ == "__main__":
    unittest.main()
