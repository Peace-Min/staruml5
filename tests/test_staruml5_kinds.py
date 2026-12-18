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
