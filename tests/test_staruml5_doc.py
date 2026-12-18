"""staruml5_doc, staruml5_edit 검증.

실행: python -I test_staruml5_doc.py
"""
import importlib.util
import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "skills" / "staruml5" / "scripts"      # 도구가 있는 곳


def _load(name):
    # -I 옵션으로 실행하면 스크립트 폴더가 import 경로에 없으므로 경로로 직접 불러온다.
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


doc_mod = _load("staruml5_doc")
edit = _load("staruml5_edit")
seq = _load("staruml5_seq")
cls = _load("staruml5_class")
SAMPLE = ROOT / "tests" / "data" / "freecad" / "PythonClassModel.uml"      # FreeCAD 프로젝트의 파일
LIBRARY = ROOT / "skills" / "staruml5" / "assets" / "samples" / "library.uml"
GUID = re.compile(r'guid="[^"]+"|>[A-Za-z0-9+/]{22}AA<')


def lines_of(document, element, key="X"):
    lines = []
    document._write(element, key, lines)
    return lines


def normalized(lines, skip=()):
    """guid 를 지우고, 비교에서 뺄 줄을 걸러 낸다."""
    out = []
    for line in lines:
        if any(s in line for s in skip):
            continue
        out.append(GUID.sub("GUID", line))
    return out


@unittest.skipUnless(SAMPLE.exists(), "공개 샘플 파일이 없음")
class SampleTests(unittest.TestCase):
    def setUp(self):
        self.doc = doc_mod.Document.load(SAMPLE)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name) / "out.uml"

    def save_and_validate(self):
        self.doc.save(self.out)
        self.assertEqual(edit.validate_file(self.out), [])
        return doc_mod.Document.load(self.out)

    def test_unchanged_file_is_written_back_byte_for_byte(self):
        self.assertEqual(self.doc.to_text().encode("utf-8"), SAMPLE.read_bytes())

    def test_find_by_path(self):
        shape = self.doc.find("Design Model::Part::Shape")
        self.assertEqual((shape.type, shape.name), ("UMLClass", "Shape"))
        with self.assertRaises(doc_mod.DocError):
            self.doc.find("Design Model::Part::없는클래스")

    def test_recreating_a_class_gives_the_same_lines_staruml_wrote(self):
        # StarUML 이 저장한 Shape 을 같은 내용으로 새로 만들어 보고, 나온 줄을 비교한다.
        original = self.doc.find("Design Model::Part::Shape")
        package = self.doc.find("Design Model::Part")
        copy = self.doc.create("UMLClass", package, attrs=dict(original.attrs))
        for kind, type_name in (("Operations", "UMLOperation"), ("Attributes", "UMLAttribute")):
            for child in original.cols[kind]:
                self.doc.create(type_name, copy, attrs=dict(child.attrs))
        # 그림에 올린 흔적과 상속 관계는 새로 만든 쪽에 없으므로 비교에서 뺀다.
        skip = ("Views", "Generalizations", "Specializations")
        self.assertEqual(
            normalized(lines_of(self.doc, copy), skip),
            normalized(lines_of(self.doc, original), skip),
        )
        self.save_and_validate()

    def test_new_guid_has_staruml_shape(self):
        el = self.doc.create("UMLClass", self.doc.find("Design Model::Part"), attrs={"Name": "N"})
        self.assertRegex(el.guid, r"^[A-Za-z0-9+/]{22}AA$")

    def test_attribute_goes_to_the_most_specific_slot(self):
        shape = self.doc.find("Design Model::Part::Shape")
        attribute = self.doc.create("UMLAttribute", shape, attrs={"Name": "area"})
        self.assertEqual(attribute.slot, "Attributes")
        self.assertEqual(attribute.refs["Owner"].guid, shape.guid)
        self.assertNotIn("Namespace", attribute.refs)

    def test_dependency_is_stored_on_both_sides(self):
        wire = self.doc.find("Design Model::Part::Wire")
        edge = self.doc.find("Design Model::Part::Edge")
        dep = self.doc.create("UMLDependency", self.doc.find("Design Model::Part"),
                              refs={"Client": wire, "Supplier": edge})
        self.assertEqual([r.guid for r in wire.cols["ClientDependencies"]], [dep.guid])
        self.assertEqual([r.guid for r in edge.cols["SupplierDependencies"]], [dep.guid])
        reloaded = self.save_and_validate()
        self.assertEqual(reloaded.index[dep.guid].refs["Supplier"].guid, edge.guid)

    def test_changing_a_reference_moves_the_other_side(self):
        wire = self.doc.find("Design Model::Part::Wire")
        edge = self.doc.find("Design Model::Part::Edge")
        solid = self.doc.find("Design Model::Part::Solid")
        dep = self.doc.create("UMLDependency", self.doc.find("Design Model::Part"),
                              refs={"Client": wire, "Supplier": edge})
        self.doc.set_ref(dep, "Supplier", solid)
        self.assertEqual(edge.cols.get("SupplierDependencies", []), [])
        self.assertEqual([r.guid for r in solid.cols["SupplierDependencies"]], [dep.guid])
        self.save_and_validate()

    def test_association_with_two_ends(self):
        part = self.doc.find("Design Model::Part")
        line = self.doc.find("Design Model::Part::Line")
        shape = self.doc.find("Design Model::Part::Shape")
        assoc = self.doc.create("UMLAssociation", part)
        self.doc.create("UMLAssociationEnd", assoc, refs={"Participant": line})
        end = self.doc.create("UMLAssociationEnd", assoc, refs={"Participant": shape},
                              attrs={"Aggregation": "akComposite", "Multiplicity": "0..*"})
        self.assertEqual(end.slot, "Connections")
        self.assertEqual(end.refs["Association"].guid, assoc.guid)
        self.assertEqual([r.guid for r in shape.cols["Associations"]], [end.guid])
        self.save_and_validate()

    def test_default_values_are_not_stored(self):
        shape = self.doc.find("Design Model::Part::Shape")
        self.doc.set_attr(shape, "Visibility", "vkPrivate")
        self.assertEqual(shape.attrs["Visibility"], "vkPrivate")
        self.doc.set_attr(shape, "Visibility", "vkPublic")
        self.assertNotIn("Visibility", shape.attrs)
        self.doc.set_attr(shape, "IsAbstract", True)
        self.assertEqual(shape.attrs["IsAbstract"], "True")
        self.doc.set_attr(shape, "IsAbstract", False)
        self.assertNotIn("IsAbstract", shape.attrs)

    def test_wrong_values_are_refused(self):
        shape = self.doc.find("Design Model::Part::Shape")
        for name, value in (("Visibility", "private"), ("NoSuchThing", "x"), ("IsAbstract", "yes")):
            with self.assertRaises(doc_mod.DocError, msg=name):
                self.doc.set_attr(shape, name, value)
        # 패키지 바로 아래에 속성을 두는 것은 StarUML 규칙이 막는다.
        with self.assertRaises(doc_mod.DocError):
            self.doc.create("UMLAttribute", self.doc.find("Design Model::Part"))
        # 프로젝트 바로 아래에는 패키지 종류만 올 수 있다.
        with self.assertRaises(doc_mod.DocError):
            self.doc.create("UMLClass", self.doc.find("/"))
        self.doc.create("UMLPackage", self.doc.find("/"), attrs={"Name": "새패키지"})
        # 상속의 자식 자리에 연산을 넣는 것처럼 종류가 맞지 않는 참조는 거부한다.
        with self.assertRaises(doc_mod.DocError):
            self.doc.create("UMLGeneralization", self.doc.find("Design Model::Part"),
                            refs={"Child": shape.cols["Operations"][0], "Parent": shape})

    def test_delete_leaves_no_dangling_reference(self):
        wire = self.doc.find("Design Model::Part::Wire")
        guid = wire.guid
        self.doc.delete(wire)
        text = self.doc.to_text()
        self.assertNotIn(guid, text)
        self.save_and_validate()

    def test_text_with_special_characters_and_newlines_survives(self):
        shape = self.doc.find("Design Model::Part::Shape")
        note = 'a < b & "c" > d\n둘째 줄'
        self.doc.set_attr(shape, "Documentation", note)
        reloaded = self.save_and_validate()
        self.assertEqual(reloaded.index[shape.guid].attrs["Documentation"], note)
        self.assertIn(b"a &lt; b &amp; &quot;c&quot; &gt; d\r\n", self.out.read_bytes())

    def test_save_refuses_to_overwrite(self):
        self.doc.save(self.out)
        with self.assertRaises(doc_mod.DocError):
            self.doc.save(self.out)


@unittest.skipUnless(SAMPLE.exists(), "공개 샘플 파일이 없음")
class SequenceTests(unittest.TestCase):
    OBJECTS = [
        {"as": "a", "class": "Design Model::Part::Wire"},
        {"as": "b", "class": "Design Model::Part::Shape", "name": "target"},
        {"as": "c", "name": "이름만있는객체"},
    ]
    MESSAGES = [
        {"from": "a", "to": "b", "name": "요청", "kind": "send"},
        {"from": "b", "to": "b", "name": "계산", "return": "결과"},
        {"from": "b", "to": "c", "name": "저장", "kind": "call"},
        {"from": "c", "to": "b", "name": "완료", "kind": "return"},
        {"from": "b", "to": "a", "name": "응답", "kind": "return"},
    ]
    FRAGMENTS = [
        {"kind": "alt", "from": 2, "to": 4, "operands": [{"guard": "정상", "to": 2}, {"guard": "그 밖"}]},
        {"kind": "loop", "from": 3, "to": 4, "guard": "항목마다"},
    ]

    def setUp(self):
        self.doc = doc_mod.Document.load(SAMPLE)
        self.owner = self.doc.find("Design Model::Part")
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name) / "out.uml"

    def build(self, **changes):
        args = {"objects": self.OBJECTS, "messages": self.MESSAGES, "fragments": self.FRAGMENTS, **changes}
        return seq.build_sequence(self.doc, self.owner, "시험 시퀀스", args["objects"], args["messages"], args["fragments"])

    def views(self, made, type_name):
        return [e for e in made.walk() if e.type == type_name]

    def test_file_with_a_sequence_passes_validation(self):
        self.build()
        self.doc.save(self.out)
        self.assertEqual(edit.validate_file(self.out), [])

    def test_every_part_staruml_needs_is_there(self):
        made = self.build()
        self.assertEqual(len(self.views(made, "UMLSeqObjectView")), 3)
        self.assertEqual(len(self.views(made, "UMLLifeLineView")), 3)
        self.assertEqual(len(self.views(made, "UMLSeqStimulusView")), 5)
        self.assertEqual(len(self.views(made, "EdgeLabelView")), 15)        # 화살표마다 라벨 3개
        self.assertEqual(len(self.views(made, "UMLActivationView")), 5)
        self.assertEqual(len(self.views(made, "UMLInteractionOperandView")), 3)
        for stimulus in self.views(made, "UMLStimulus"):
            self.assertEqual(len(stimulus.cols["Views"]), 4)                # 화살표 + 라벨 3개
            self.assertIn("Action", stimulus.owned)

    def test_message_order_is_top_to_bottom(self):
        made = self.build()
        ys = [int(v.attrs["Points"].split(";")[0].split(",")[1]) for v in self.views(made, "UMLSeqStimulusView")]
        self.assertEqual(ys, sorted(ys))
        self.assertEqual(len(set(ys)), len(ys))

    def test_labels_follow_staruml_rules(self):
        made = self.build()
        texts = [v.owned["NameLabel"].attrs["Text"] for v in self.views(made, "UMLSeqStimulusView")]
        self.assertEqual(texts, ["1 : 요청", "2 : 결과 := 계산()", "3 : 저장()", "4 : 완료", "5 : 응답"])
        names = [v.owned["NameCompartment"].owned["NameLabel"].attrs["Text"] for v in self.views(made, "UMLSeqObjectView")]
        self.assertEqual(names, [" : Wire", "target : Shape", "이름만있는객체"])

    def test_only_calls_show_an_activation_bar(self):
        made = self.build()
        shown = [v.owned["Activation"].attrs.get("Visible", "True") for v in self.views(made, "UMLSeqStimulusView")]
        self.assertEqual(shown, ["False", "True", "True", "False", "False"])

    def test_label_width_is_what_staruml_measures(self):
        # StarUML 5.0.2.1570 이 그린 뒤 알려 준 라벨 폭.
        for text, measured in [("1 : 시험 명령", 63), ("3 : 상태 갱신()", 71), ("2 : 결과 := 메시지처리()", 119)]:
            self.assertEqual(seq.label_width(text), measured)

    def test_self_message_label_sits_beside_its_loop(self):
        # 기본 거리 10 이면 라벨이 고리 위에 겹친다. StarUML 로 그려서 확인한 문제다.
        made = self.build()
        labels = [e for e in self.views(made, "EdgeLabelView") if e.slot == "NameLabel"]
        distances = {e.attrs["Text"]: int(e.attrs["Distance"]) for e in labels}
        own = next(text for text in distances if "계산" in text)
        self.assertEqual(distances.pop(own), seq.label_width(own) // 2 + seq.SELF_LABEL_GAP)
        self.assertEqual(set(distances.values()), {10})

    def test_self_message_stereotype_goes_above_the_name(self):
        alpha, distance = seq.self_label_place("<<internal>>", seq.LABEL_LINE_STEP)
        across = seq.label_width("<<internal>>") // 2 + seq.SELF_LABEL_GAP
        angle = float(alpha) - float(seq.HALF_PI)
        self.assertAlmostEqual(distance * math.cos(angle), across, delta=1)
        self.assertAlmostEqual(distance * math.sin(angle), seq.LABEL_LINE_STEP, delta=1)

    def test_fragment_edge_stays_clear_of_the_activation_bar(self):
        messages = [{"from": "a", "to": "b", "name": "먼저", "kind": "call"},
                    {"from": "a", "to": "b", "name": "안쪽", "kind": "call"},
                    {"from": "b", "to": "a", "name": "뒤", "kind": "return"}]
        made = self.build(messages=messages, fragments=[{"kind": "opt", "from": 2, "to": 2, "guard": "조건"}])
        ys = [int(v.attrs["Points"].split(";")[0].split(",")[1]) for v in self.views(made, "UMLSeqStimulusView")]
        box = self.views(made, "UMLCombinedFragmentView")[0]
        top, bottom = int(box.attrs["Top"]), int(box.attrs["Top"]) + int(box.attrs["Height"])
        self.assertGreater(top, ys[0] + seq.ACTIVATION_HEIGHT)
        self.assertGreater(bottom, ys[1] + seq.ACTIVATION_HEIGHT)
        self.assertGreater(ys[2], bottom)

    def test_fragments_enclose_their_messages(self):
        made = self.build()
        ys = [int(v.attrs["Points"].split(";")[0].split(",")[1]) for v in self.views(made, "UMLSeqStimulusView")]
        alt, loop = self.views(made, "UMLCombinedFragmentView")
        box = lambda v: (int(v.attrs["Top"]), int(v.attrs["Top"]) + int(v.attrs["Height"]))
        self.assertTrue(box(alt)[0] < ys[1] and ys[3] < box(alt)[1])
        self.assertTrue(box(alt)[0] < box(loop)[0] and box(loop)[1] < box(alt)[1])      # loop 는 alt 안에
        self.assertFalse(box(alt)[0] < ys[0] < box(alt)[1])
        self.assertFalse(box(alt)[0] < ys[4] < box(alt)[1])
        first, second = alt.cols["ContainedViews"]
        self.assertTrue(box(first)[0] < ys[1] < box(first)[1] <= box(second)[0] < ys[2])
        self.assertEqual(first.owned["GuardLabel"].attrs["Text"], "[정상]")

    def test_reading_back_gives_what_was_written(self):
        made = self.build()
        back = next(s for s in seq.describe_sequences(self.doc) if s["set"] == f"guid:{made.guid}")
        self.assertEqual([(m["from"], m["to"], m["name"], m["kind"]) for m in back["messages"]],
                         [("o1", "o2", "요청", "send"), ("o2", "o2", "계산", "call"), ("o2", "o3", "저장", "call"),
                          ("o3", "o2", "완료", "return"), ("o2", "o1", "응답", "return")])
        self.assertEqual(back["fragments"], [
            {"kind": "alt", "from": 2, "to": 4, "operands": [{"guard": "정상", "to": 2}, {"guard": "그 밖"}]},
            {"kind": "loop", "from": 3, "to": 4, "guard": "항목마다"},
        ])
        self.assertEqual(back["not_read"], {"messages": 0, "fragments": 0, "other_views": 0})

    def test_operation_can_be_linked(self):
        shape = self.doc.find("Design Model::Part::Shape")
        operation = shape.cols["Operations"][0]
        made = self.build(messages=[{"from": "a", "to": "b", "operation": operation}], fragments=[])
        action = self.views(made, "UMLCallAction")[0]
        self.assertEqual(action.refs["Operation"].guid, operation.guid)
        self.assertIn(action.guid, [r.guid for r in operation.cols["CallActions"]])
        self.assertEqual(self.views(made, "UMLSeqStimulusView")[0].owned["NameLabel"].attrs["Text"],
                         f"1 : {operation.name}()")

    def test_bad_input_leaves_nothing_behind(self):
        before = self.doc.to_text()
        for changes in (
            {"messages": [{"from": "a", "to": "없는객체", "name": "x"}]},
            {"messages": [{"from": "a", "to": "b", "name": "x", "kind": "async"}]},
            {"fragments": [{"kind": "alt", "from": 4, "to": 9}]},
            {"fragments": [{"kind": "alt", "from": 1, "to": 3}, {"kind": "opt", "from": 2, "to": 5}]},   # 엇갈림
            {"objects": [{"as": "a", "class": "Design Model::Part"}]},                                   # 패키지
        ):
            with self.assertRaises(doc_mod.DocError, msg=str(changes)):
                self.build(**changes)
            self.assertEqual(self.doc.to_text(), before)

    def test_deleting_the_set_removes_every_trace(self):
        before = self.doc.to_text()
        made = self.build()
        self.doc.delete(made)
        self.assertEqual(self.doc.to_text(), before)


@unittest.skipUnless(SAMPLE.exists(), "공개 샘플 파일이 없음")
class ClassDiagramTests(unittest.TestCase):
    """그림은 모델을 참조만 한다. 클래스와 관계는 모델에 있고, 다이어그램에는 상자와 선이 놓인다."""

    def setUp(self):
        self.doc = doc_mod.Document.load(SAMPLE)
        self.owner = self.doc.find("Design Model::Part")
        create = self.doc.create
        self.base = create("UMLClass", self.owner, attrs={"Name": "기반", "IsAbstract": True})
        self.left = create("UMLClass", self.owner, attrs={"Name": "왼쪽자식"})
        self.right = create("UMLClass", self.owner, attrs={"Name": "오른쪽자식", "StereotypeName": "모듈"})
        self.used = create("UMLClass", self.owner, attrs={"Name": "쓰이는것"})
        create("UMLAttribute", self.left, attrs={"Name": "값", "TypeExpression": "int"})
        create("UMLOperation", self.left, attrs={"Name": "계산"})
        self.gen = [create("UMLGeneralization", self.owner, refs={"Child": c, "Parent": self.base})
                    for c in (self.left, self.right)]
        self.dep = create("UMLDependency", self.owner, refs={"Client": self.left, "Supplier": self.used})
        self.assoc = create("UMLAssociation", self.owner)
        create("UMLAssociationEnd", self.assoc, attrs={"Multiplicity": "1"}, refs={"Participant": self.right})
        create("UMLAssociationEnd", self.assoc, attrs={"Name": "대상", "Multiplicity": "0..*"},
               refs={"Participant": self.used})
        self.models = [self.base, self.left, self.right, self.used]
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name) / "out.uml"

    def build(self, **changes):
        args = {"elements": self.models, **changes}
        diagram, self.notes = cls.build_class_diagram(self.doc, self.owner, "시험 클래스도", **args)
        self.views = list(diagram.owned["DiagramView"].cols["OwnedViews"])
        self.boxes = {v.refs["Model"].guid: v for v in self.views if "Head" not in v.refs}
        self.lines = [v for v in self.views if "Head" in v.refs]
        return diagram

    def rect(self, model):
        a = self.boxes[model.guid].attrs
        return int(a["Left"]), int(a["Top"]), int(a["Left"]) + int(a["Width"]), int(a["Top"]) + int(a["Height"])

    def test_file_with_a_class_diagram_passes_validation(self):
        self.build()
        self.doc.save(self.out)
        self.assertEqual(edit.validate_file(self.out), [])

    def test_boxes_point_at_the_declared_classes_and_copy_nothing(self):
        before = len([e for e in self.doc.elements() if e.type == "UMLClass"])
        self.build()
        self.assertEqual(len(self.boxes), 4)
        self.assertEqual(len([e for e in self.doc.elements() if e.type == "UMLClass"]), before)
        self.assertEqual({v.type for v in self.boxes.values()}, {"UMLClassView"})

    def test_relations_between_the_drawn_classes_are_found_in_the_model(self):
        self.build()
        drawn = sorted(v.type for v in self.lines)
        self.assertEqual(drawn, ["UMLAssociationView", "UMLDependencyView",
                                 "UMLGeneralizationView", "UMLGeneralizationView"])

    def test_arrow_head_is_at_the_parent_and_at_the_supplier(self):
        self.build()
        for line in self.lines:
            head_model = next(g for g, v in self.boxes.items() if v.guid == line.refs["Head"].guid)
            if line.type == "UMLGeneralizationView":
                self.assertEqual(head_model, self.base.guid)
            if line.type == "UMLDependencyView":
                self.assertEqual(head_model, self.used.guid)

    def test_parent_is_drawn_above_its_children_and_nothing_overlaps(self):
        self.build()
        self.assertLess(self.rect(self.base)[3], self.rect(self.left)[1])
        self.assertLess(self.rect(self.base)[3], self.rect(self.right)[1])
        rects = [self.rect(m) for m in self.models]
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (a, b))

    def test_lines_turn_only_at_right_angles(self):
        self.build()
        for line in self.lines:
            points = [tuple(map(int, p.split(","))) for p in line.attrs["Points"].split(";")]
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                self.assertTrue(x1 == x2 or y1 == y2, points)

    def test_lines_between_the_same_rows_do_not_run_on_top_of_each_other(self):
        # 한 상자에서 아래로 나가는 선 둘. 가로 구간의 높이가 같으면 한 줄로 포개져 보인다.
        far = self.doc.create("UMLClass", self.owner, attrs={"Name": "멀리있는것"})
        self.doc.create("UMLDependency", self.owner, refs={"Client": self.left, "Supplier": far})
        self.build(elements=None, rows=[[self.left], [self.used, far]], relations="auto")
        flat = []
        for line in self.lines:
            points = [tuple(map(int, p.split(","))) for p in line.attrs["Points"].split(";")]
            flat += [(a, b) for a, b in zip(points, points[1:]) if a[1] == b[1]]
        for i, (a, b) in enumerate(flat):
            for c, d in flat[i + 1:]:
                overlap = min(max(a[0], b[0]), max(c[0], d[0])) - max(min(a[0], b[0]), min(c[0], d[0]))
                self.assertFalse(a[1] == c[1] and overlap > 0, (a, b, c, d))

    def test_line_that_skips_a_row_goes_around_the_boxes_in_between(self):
        # 맨 위 클래스가 맨 아래 클래스를 직접 쓴다. 곧장 내려가면 가운데 줄의 상자를 뚫는다.
        top = self.doc.create("UMLClass", self.owner, attrs={"Name": "맨위"})
        mid = self.doc.create("UMLClass", self.owner, attrs={"Name": "가운데에있는긴이름의클래스"})
        low = self.doc.create("UMLClass", self.owner, attrs={"Name": "맨아래"})
        for client, supplier in ((top, mid), (mid, low), (top, low)):
            self.doc.create("UMLDependency", self.owner, refs={"Client": client, "Supplier": supplier})
        self.build(elements=[top, mid, low])
        self.assertEqual(len(self.lines), 3)
        l, t_, r, b = self.rect(mid)
        for line in self.lines:
            ends = {line.refs["Head"].guid, line.refs["Tail"].guid}
            if self.boxes[mid.guid].guid in ends:
                continue
            points = [tuple(map(int, p.split(","))) for p in line.attrs["Points"].split(";")]
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                crosses = min(x1, x2) < r and max(x1, x2) > l and min(y1, y2) < b and max(y1, y2) > t_
                self.assertFalse(crosses, (points, (l, t_, r, b)))

    def test_box_is_widened_when_many_lines_end_on_one_side(self):
        hub = self.doc.create("UMLClass", self.owner, attrs={"Name": "H"})
        users = [self.doc.create("UMLClass", self.owner, attrs={"Name": f"U{i}"}) for i in range(8)]
        for user in users:
            self.doc.create("UMLDependency", self.owner, refs={"Client": user, "Supplier": hub})
        self.build(elements=[hub] + users)
        l, _, r, _ = self.rect(hub)
        self.assertGreaterEqual(r - l, 9 * 9)

    def test_repeated_relations_are_reported(self):
        self.doc.create("UMLDependency", self.owner, refs={"Client": self.left, "Supplier": self.used})
        self.build()
        self.assertTrue(any("여러 개" in note for note in self.notes), self.notes)

    def hidden(self, model, slot):
        return str(self.boxes[model.guid].owned[slot].attrs.get("Visible", "True")) == "False"

    def test_empty_compartments_are_drawn_like_staruml_does(self):
        # 숨긴 칸은 StarUML 의 Suppress Attributes 와 같아서, 나중에 추가한 속성이 그림에 나오지 않는다.
        self.build()
        for model in (self.left, self.base):
            self.assertFalse(self.hidden(model, "AttributeCompartment"))
            self.assertFalse(self.hidden(model, "OperationCompartment"))

    def test_empty_compartments_can_be_hidden_on_request(self):
        self.build(hide_empty=True)
        self.assertFalse(self.hidden(self.left, "AttributeCompartment"))
        self.assertTrue(self.hidden(self.base, "AttributeCompartment"))
        self.assertTrue(self.hidden(self.base, "OperationCompartment"))

    def test_two_associations_with_different_roles_are_not_called_duplicates(self):
        # 출발 공항과 도착 공항처럼 역할이 다른 연관 둘은 정상이다. 역할 라벨이 포개지지 않게 선을 벌린다.
        create = self.doc.create
        flight = create("UMLClass", self.owner, attrs={"Name": "Flight"})
        airport = create("UMLClass", self.owner, attrs={"Name": "Airport"})
        for role in ("origin", "destination"):
            assoc = create("UMLAssociation", self.owner)
            create("UMLAssociationEnd", assoc, refs={"Participant": flight})
            create("UMLAssociationEnd", assoc, attrs={"Name": role, "Multiplicity": "1"}, refs={"Participant": airport})
        self.build(elements=[flight, airport])
        self.assertFalse(any("여러 개" in note for note in self.notes), self.notes)
        ends = sorted(int(v.attrs["Points"].split(";")[-1].split(",")[0]) for v in self.lines)
        self.assertGreaterEqual(ends[1] - ends[0], seq.label_width("+destination") + seq.label_width("1"))

    def test_deleting_a_class_takes_its_relations_and_its_boxes_with_it(self):
        self.build()
        count = self.doc.delete(self.used)
        self.assertEqual(self.doc.last_delete_also.get("UMLDependency"), 1)
        self.assertEqual(self.doc.last_delete_also.get("UMLAssociation"), 1)
        self.assertGreater(count, 1)
        ends = {"UMLGeneralization": ("Child", "Parent"), "UMLDependency": ("Client", "Supplier"),
                "UMLAssociationEnd": ("Participant",)}
        for el in self.doc.elements():
            for name in ends.get(el.type, ()):
                self.assertIn(name, el.refs, el.type)
            if el.type.endswith("View") and el.type.startswith("UML") and el.parent.slot == "DiagramView":
                self.assertIn("Model", el.refs, el.type)
        self.doc.save(self.out)
        self.assertEqual(edit.validate_file(self.out), [])

    def test_members_can_be_left_out(self):
        self.build(members=False)
        box = self.boxes[self.left.guid]
        self.assertEqual(str(box.owned["AttributeCompartment"].attrs["Visible"]), "False")

    def test_abstract_class_name_is_italic(self):
        self.build()
        style = lambda m: int(self.boxes[m.guid].owned["NameCompartment"].owned["NameLabel"].attrs["FontStyle"])
        self.assertEqual((style(self.base), style(self.left)), (3, 1))

    def test_association_end_labels_carry_role_and_multiplicity(self):
        self.build()
        line = next(v for v in self.lines if v.type == "UMLAssociationView")
        text = lambda slot: line.owned[slot].attrs.get("Text", "")
        self.assertEqual((text("TailMultiplicityLabel"), text("HeadMultiplicityLabel")), ("1", "0..*"))
        self.assertEqual((text("TailRoleNameLabel"), text("HeadRoleNameLabel")), ("", "+대상"))

    def test_end_labels_stand_clear_of_the_line_by_half_their_width(self):
        # 기본 위치(30도, 30)로는 세로 끝 구간 양쪽의 역할 이름과 다중성이 서로 겹쳤다.
        self.build()
        line = next(v for v in self.lines if v.type == "UMLAssociationView")
        for slot in ("HeadRoleNameLabel", "HeadMultiplicityLabel", "TailMultiplicityLabel"):
            label = line.owned[slot]
            across = abs(float(label.attrs["Distance"]) * math.sin(float(label.attrs["Alpha"])))
            self.assertGreaterEqual(across + 1, seq.label_width(label.attrs["Text"]) / 2 + 5, slot)
        sign = lambda slot: float(line.owned[slot].attrs["Alpha"]) > 0
        self.assertNotEqual(sign("HeadRoleNameLabel"), sign("HeadMultiplicityLabel"))
        self.assertEqual(float(line.owned["TailRoleNameLabel"].attrs["Distance"]), 30)     # 글자가 없으면 기본값 그대로

    def test_rows_put_the_boxes_where_asked(self):
        self.build(elements=None, rows=[[self.used], [self.left, self.base, self.right]])
        self.assertLess(self.rect(self.used)[3], self.rect(self.base)[1])
        self.assertLess(self.rect(self.left)[2], self.rect(self.base)[0])
        self.assertLess(self.rect(self.base)[2], self.rect(self.right)[0])

    def test_only_the_listed_relations_are_drawn(self):
        self.build(relations=[self.dep])
        self.assertEqual([v.type for v in self.lines], ["UMLDependencyView"])
        self.build(relations=[])
        self.assertEqual(self.lines, [])

    def test_bad_input_leaves_nothing_behind(self):
        count = len(list(self.doc.elements()))
        for bad in ({"elements": [self.base, self.base]}, {"elements": [self.gen[0]]},
                    {"elements": self.models, "rows": [[self.base]]},
                    {"elements": [self.base, self.left], "relations": [self.assoc]}):
            with self.assertRaises(doc_mod.DocError):
                cls.build_class_diagram(self.doc, self.owner, "잘못된 것", **bad)
        self.assertEqual(len(list(self.doc.elements())), count)

    def test_box_size_is_what_staruml_measures(self):
        # StarUML 5.0.2.1570 이 스스로 잰 크기. 상자를 일부러 10x10 으로 써 넣고, StarUML 이
        # 최소 크기로 넓힌 값을 capture_diagrams.ps1 -Check 의 boxes 로 읽어 왔다.
        library = doc_mod.Document.load(LIBRARY)
        for name, measured in [("LoanService", (215, 69)), ("Catalog", (158, 56)), ("Member", (102, 82)),
                               ("LibraryItem", (103, 69)), ("Book", (67, 56)), ("Dvd", (106, 56))]:
            model = library.find("Library::" + name)
            self.assertEqual(cls.box_size(library, model, "UMLClassView", True)[:2], measured, name)
        # 칸을 숨긴 상자(hide_empty)
        for name, stereotype, measured in [("ReservationQueue", "", (115, 30)), ("연체료계산기", "control", (76, 36))]:
            model = self.doc.create("UMLClass", self.owner, attrs={"Name": name, "StereotypeName": stereotype})
            self.assertEqual(cls.box_size(self.doc, model, "UMLClassView", True, True)[:2], measured, name)
        # 내용이 없는 요소. 클래스와 열거형은 빈 칸을 그리고, 액터와 인터페이스는 그리지 않는다.
        for kind, name, measured in [("UMLClass", "Empty", (46, 43)), ("UMLEnumeration", "Color", (102, 56)),
                                     ("UMLActor", "Clerk", (40, 78)), ("UMLInterface", "Printable", (85, 36))]:
            model = self.doc.create(kind, self.owner, attrs={"Name": name})
            self.assertEqual(cls.box_size(self.doc, model, cls.NODE_VIEWS[kind], True)[:2], measured, name)


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def run_apply(self, edits, output="out.uml"):
        edits_path = self.dir / "edits.json"
        edits_path.write_text(json.dumps({"edits": edits}, ensure_ascii=False), encoding="utf-8")
        return edit.main(["apply", str(SAMPLE), str(edits_path), "-o", str(self.dir / output)])

    def test_edit_script_with_aliases(self):
        code = self.run_apply([
            {"op": "create", "as": "c", "type": "UMLClass", "in": "Design Model::Part", "name": "새클래스"},
            {"op": "create", "as": "op", "type": "UMLOperation", "in": "@c", "name": "run"},
            {"op": "create", "type": "UMLParameter", "in": "@op", "name": "count",
             "attrs": {"TypeExpression": "int"}},
            {"op": "create", "type": "UMLGeneralization", "in": "Design Model",
             "refs": {"Child": "@c", "Parent": "Design Model::Part::Shape"}},
            {"op": "set", "target": "Design Model::Part::Wire", "attrs": {"Documentation": "설명"}},
        ])
        self.assertEqual(code, 0)
        result = doc_mod.Document.load(self.dir / "out.uml")
        created = result.find("Design Model::Part::새클래스")
        self.assertEqual(created.cols["Operations"][0].cols["Parameters"][0].attrs["TypeExpression"], "int")
        self.assertEqual(len(created.cols["Generalizations"]), 1)
        self.assertEqual(SAMPLE.read_bytes(), SAMPLE.read_bytes())

    def test_sequence_edit(self):
        code = self.run_apply([
            {"op": "create", "as": "c", "type": "UMLClass", "in": "Design Model::Part", "name": "Controller"},
            {"op": "sequence", "in": "Design Model::Part", "name": "새 시퀀스",
             "objects": [{"as": "x", "class": "@c"}, {"as": "y", "class": "Design Model::Part::Shape"}],
             "messages": [{"from": "x", "to": "y", "name": "run"}, {"from": "y", "to": "x", "name": "done", "kind": "return"}],
             "fragments": [{"kind": "opt", "from": 1, "to": 2, "guard": "ready"}]},
        ])
        self.assertEqual(code, 0)
        result = doc_mod.Document.load(self.dir / "out.uml")
        found = [s for s in seq.describe_sequences(result) if s["name"] == "새 시퀀스"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["objects"][0]["class_name"], "Design Model::Part::Controller")

    def test_class_diagram_edit_declares_then_draws(self):
        code = self.run_apply([
            {"op": "create", "as": "a", "type": "UMLClass", "in": "Design Model::Part", "name": "선언A"},
            {"op": "create", "as": "b", "type": "UMLClass", "in": "Design Model::Part", "name": "선언B"},
            {"op": "create", "type": "UMLDependency", "in": "Design Model::Part",
             "refs": {"Client": "@a", "Supplier": "@b"}},
            {"op": "class_diagram", "in": "Design Model::Part", "name": "새 클래스도", "elements": ["@a", "@b"]},
        ])
        self.assertEqual(code, 0)
        result = doc_mod.Document.load(self.dir / "out.uml")
        diagram = next(e for e in result.elements() if e.type == "UMLClassDiagram" and e.name == "새 클래스도")
        views = diagram.owned["DiagramView"].cols["OwnedViews"]
        self.assertEqual(sorted(v.type for v in views), ["UMLClassView", "UMLClassView", "UMLDependencyView"])

    def test_new_makes_an_empty_project_that_edits_apply_to(self):
        empty = self.dir / "empty.uml"
        self.assertEqual(edit.main(["new", str(empty), "--title", "T", "--packages", "Class,ClassDiagram"]), 0)
        self.assertEqual(edit.validate_file(empty), [])
        self.assertEqual(edit.main(["new", str(empty)]), 2)                     # 이미 있으면 덮어쓰지 않는다
        edits_path = self.dir / "edits.json"
        edits_path.write_text(json.dumps({"edits": [
            {"op": "create", "as": "a", "type": "UMLClass", "in": "Class", "name": "A"},
            {"op": "class_diagram", "in": "ClassDiagram", "name": "D", "elements": ["@a"]},
        ]}), encoding="utf-8")
        self.assertEqual(edit.main(["apply", str(empty), str(edits_path), "-o", str(self.dir / "out.uml")]), 0)
        result = doc_mod.Document.load(self.dir / "out.uml")
        self.assertEqual(result.find("Class::A").type, "UMLClass")
        self.assertTrue((self.dir / "out.uml").read_bytes().startswith(b'<?xml version="1.0" encoding="UTF-8"?>\r\n'))

    def test_shipped_sample_is_what_the_shipped_edits_produce(self):
        # assets/samples 의 library.uml 은 library.edits.json 을 빈 프로젝트에 적용한 결과다.
        empty = self.dir / "empty.uml"
        edit.main(["new", str(empty), "--title", "Library", "--packages", "Library"])
        self.assertEqual(edit.main(["apply", str(empty), str(LIBRARY.with_name("library.edits.json")),
                                    "-o", str(self.dir / "out.uml")]), 0)
        strip = lambda path: GUID.sub("GUID", path.read_text(encoding="utf-8"))
        self.assertEqual(strip(self.dir / "out.uml"), strip(LIBRARY))

    # ---------------------------------------------------------------- 유스케이스와 액티비티

    USECASES = [
        {"op": "create", "as": "who", "type": "UMLActor", "in": "Design Model", "name": "Clerk"},
        {"op": "create", "as": "ext", "type": "UMLActor", "in": "Design Model", "name": "Bank"},
        {"op": "create", "as": "a", "type": "UMLUseCase", "in": "Design Model", "name": "Lend"},
        {"op": "create", "as": "b", "type": "UMLUseCase", "in": "Design Model", "name": "Check"},
        {"op": "create", "as": "c", "type": "UMLUseCase", "in": "Design Model", "name": "Pay"},
        {"op": "create", "as": "l", "type": "UMLAssociation", "in": "Design Model"},
        {"op": "create", "type": "UMLAssociationEnd", "in": "@l", "refs": {"Participant": "@who"}},
        {"op": "create", "type": "UMLAssociationEnd", "in": "@l", "refs": {"Participant": "@a"}},
        {"op": "create", "as": "r", "type": "UMLAssociation", "in": "Design Model"},
        {"op": "create", "type": "UMLAssociationEnd", "in": "@r", "refs": {"Participant": "@c"}},
        {"op": "create", "type": "UMLAssociationEnd", "in": "@r", "refs": {"Participant": "@ext"}},
        {"op": "create", "type": "UMLInclude", "in": "Design Model", "refs": {"Base": "@a", "Addition": "@b"}},
        {"op": "create", "type": "UMLExtend", "in": "Design Model", "refs": {"Extension": "@c", "Base": "@a"}},
    ]
    FLOW = {"op": "activity", "in": "Design Model", "name": "Flow",
            "lanes": [{"as": "x", "name": "Left"}, {"as": "y", "name": "Right"}],
            "nodes": [{"as": "s", "kind": "initial", "lane": "x"}, {"as": "a", "name": "Ask", "lane": "x"},
                      {"as": "d", "kind": "decision", "lane": "y"}, {"as": "b", "name": "Save", "lane": "y"},
                      {"as": "e", "kind": "final", "lane": "x"}],
            "flows": [{"from": "s", "to": "a"}, {"from": "a", "to": "d"}, {"from": "d", "to": "b", "guard": "ok"},
                      {"from": "d", "to": "a", "guard": "retry"}, {"from": "b", "to": "e"}]}

    def views(self, name):
        result = doc_mod.Document.load(self.dir / "out.uml")
        diagram = next(e for e in result.elements() if e.name == name and e.type.endswith("Diagram"))
        return result, diagram, list(diagram.owned["DiagramView"].cols["OwnedViews"])

    def test_usecase_diagram_puts_actors_outside_and_arrows_the_right_way(self):
        self.assertEqual(self.run_apply(self.USECASES + [
            {"op": "usecase_diagram", "in": "Design Model", "name": "UC", "boundary": "System",
             "elements": ["@who", "@ext", "@a", "@b", "@c"], "right": ["@ext"]}]), 0)
        result, _, views = self.views("UC")
        box = {result.index[v.refs["Model"].guid].name: v for v in views if "Model" in v.refs and "Head" not in v.refs}
        left = lambda v: int(v.attrs["Left"])
        edge = next(v for v in views if v.type == "UMLSystemBoundaryView")
        self.assertEqual(edge.attrs["Caption"], "System")
        self.assertNotIn("Model", edge.refs)
        inside = lambda v: left(edge) < left(v) and left(v) + int(v.attrs["Width"]) < left(edge) + int(edge.attrs["Width"])
        self.assertEqual({n: inside(v) for n, v in box.items()},
                         {"Clerk": False, "Bank": False, "Lend": True, "Check": True, "Pay": True})
        self.assertLess(left(box["Clerk"]), left(box["Lend"]))
        self.assertGreater(left(box["Bank"]), left(box["Pay"]))
        # 화살촉(Head)은 포함되는 쪽과 확장되는 쪽이다.
        ends = {v.type: (v.refs["Tail"].guid, v.refs["Head"].guid, v.owned["StereotypeLabel"].attrs["Text"])
                for v in views if v.type in ("UMLIncludeView", "UMLExtendView")}
        self.assertEqual(ends["UMLIncludeView"], (box["Lend"].guid, box["Check"].guid, "<<include>>"))
        self.assertEqual(ends["UMLExtendView"], (box["Pay"].guid, box["Lend"].guid, "<<extend>>"))

    def test_include_and_extend_labels_stay_with_their_own_line(self):
        # StarUML 의 기본 위치에서는 <<include>> 가 옆의 확장 선에 붙어 둘이 바뀐 것처럼 보였다.
        usecase = edit._load("staruml5_usecase")
        lines = [[(349, 162), (466, 162)], [(349, 177), (488, 214)]]
        labels = []
        for line in lines:
            usecase.place_stereotype("<<include>>", line, lines, [], labels)
        for label, own, other in ((labels[0], *lines), (labels[1], *reversed(lines))):
            self.assertFalse(usecase._crosses(*own, label, 0))
            self.assertTrue(usecase._crosses(*own, label, 8))
            self.assertFalse(usecase._crosses(*other, label, 8))

    def test_usecase_diagram_reads_back_as_it_was_written(self):
        made = {"op": "usecase_diagram", "in": "Design Model", "name": "UC", "boundary": "System",
                "elements": ["@who", "@ext", "@a", "@b", "@c"], "right": ["@ext"]}
        self.assertEqual(self.run_apply(self.USECASES + [made]), 0)
        result = doc_mod.Document.load(self.dir / "out.uml")
        one = next(b for b in edit._load("staruml5_usecase").describe_usecases(result) if b["name"] == "UC")
        self.assertEqual((one["in"], one["boundary"], one["right"], one["not_read"]),
                         ("Design Model", "System", ["Design Model::Bank"], {}))
        self.assertEqual(sorted(one["elements"]), sorted(f"Design Model::{n}" for n in ("Clerk", "Bank", "Lend", "Check", "Pay")))

    def test_usecase_diagram_refuses_a_class(self):
        self.assertEqual(self.run_apply([
            {"op": "create", "as": "k", "type": "UMLClass", "in": "Design Model", "name": "K"},
            {"op": "usecase_diagram", "in": "Design Model", "name": "UC", "elements": ["@k"]}]), 2)

    def test_usecase_sizes_are_what_staruml_measures(self):
        usecase = edit._load("staruml5_usecase")

        class Named:
            attrs: dict = {}

            def __init__(self, name):
                self.name = name
        for name, size in (("도서 대출", (95, 45)), ("Search catalog", (132, 45)), ("연체료 정산", (96, 45))):
            self.assertEqual(usecase.usecase_size(Named(name)), size)

    def test_activity_sizes_are_what_staruml_measures(self):
        activity = edit._load("staruml5_activity")
        for kind, name, size in (("action", "대출 신청", (90, 25)), ("action", "회원 정보 조회", (93, 25)),
                                 ("decision", "", (50, 30)), ("initial", "", (20, 20)), ("final", "", (26, 26))):
            self.assertEqual(activity.node_size(kind, name), size)

    def test_activity_reads_back_as_it_was_written(self):
        self.assertEqual(self.run_apply([self.FLOW]), 0)
        result, diagram, views = self.views("Flow")
        back = edit._load("staruml5_activity").describe_activities(result)
        one = next(b for b in back if b["name"] == "Flow")
        names = {n["as"]: (n["kind"], n.get("name", "")) for n in one["nodes"]}
        self.assertEqual(sorted(names.values()), sorted(
            (n.get("kind", "action"), n.get("name", "")) for n in self.FLOW["nodes"]))
        self.assertEqual([lane["name"] for lane in one["lanes"]], ["Left", "Right"])
        self.assertEqual({(names[f["from"]], names[f["to"]], f.get("guard")) for f in one["flows"]}, {
            (("initial", ""), ("action", "Ask"), None), (("action", "Ask"), ("decision", ""), None),
            (("decision", ""), ("action", "Save"), "ok"), (("decision", ""), ("action", "Ask"), "retry"),
            (("action", "Save"), ("final", ""), None)})
        self.assertEqual(one["not_read"], {})
        # 구획의 이름표는 LabelView 여야 StarUML 이 연다(정의에는 NodeLabelView 로 되어 있다).
        self.assertEqual({v.owned["NameLabel"].type for v in views if v.type == "UMLSwimlaneView"}, {"LabelView"})

    def test_activity_can_be_replaced_without_leftovers(self):
        self.assertEqual(self.run_apply([self.FLOW]), 0)
        first = doc_mod.Document.load(self.dir / "out.uml")
        one = edit._load("staruml5_activity").describe_activities(first)[0]
        again = {"op": "activity", **{k: one[k] for k in ("in", "name", "lanes", "nodes", "flows")}}
        path = self.dir / "again.json"
        path.write_text(json.dumps({"edits": [one["delete"], again]}), encoding="utf-8")
        self.assertEqual(edit.main(["apply", str(self.dir / "out.uml"), str(path), "-o", str(self.dir / "two.uml")]), 0)
        second = doc_mod.Document.load(self.dir / "two.uml")
        count = lambda d: sorted(e.type for e in d.elements())
        self.assertEqual(count(first), count(second))

    def test_activity_lines_stay_clear_of_boxes_and_of_each_other(self):
        import random
        activity = edit._load("staruml5_activity")
        for seed in range(60):
            rng = random.Random(seed)
            n, lanes = rng.randint(4, 16), rng.randint(0, 3)
            kinds = ["initial"] + [rng.choice(["action"] * 5 + ["decision", "fork", "join"]) for _ in range(n - 2)] + ["final"]
            pairs = [(rng.randrange(max(0, i - 3), i), i) for i in range(1, n)]
            pairs += [(rng.randrange(1, n - 1), rng.randrange(1, n - 1)) for _ in range(rng.randint(0, 3))]
            pairs = [p for p in dict.fromkeys(pairs) if p[0] != p[1]]
            lane_of = [rng.randrange(lanes) if lanes else 0 for _ in range(n)]
            boxes, routes, _, _ = activity.lay_out(kinds, ["x" * rng.randint(2, 20)] * n, pairs, lane_of, ["lane"] * lanes)
            for i in range(n):
                for j in range(i):
                    self.assertFalse(activity._hits(boxes[i], boxes[j]), seed)
            for (a, b), points in zip(pairs, routes):
                for (x1, y1), (x2, y2) in zip(points, points[1:]):
                    self.assertTrue(x1 == x2 or y1 == y2, seed)
                    for i in set(range(n)) - {a, b}:
                        l, t, r, d = boxes[i]
                        self.assertFalse(activity._hits((min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)),
                                                        (l + 1, t + 1, r - 1, d - 1)), seed)

    def test_activity_refuses_an_arrow_to_nowhere_and_leaves_nothing(self):
        bad = {**self.FLOW, "flows": [{"from": "s", "to": "zzz"}]}
        self.assertEqual(self.run_apply([bad]), 2)
        self.assertFalse((self.dir / "out.uml").exists())

    def test_delete_refuses_a_path_shared_by_a_package_and_a_diagram(self):
        # 이 파일에는 패키지 Part 와 클래스 다이어그램 Part 가 같은 자리에 있다. 다이어그램을 지우려고
        # 이름 경로를 쓰면 패키지가 통째로 지워졌다.
        self.assertEqual(self.run_apply([{"op": "delete", "target": "Design Model::Part"}]), 2)
        self.assertFalse((self.dir / "out.uml").exists())
        source = doc_mod.Document.load(SAMPLE)
        diagram = next(e for e in source.elements() if e.type == "UMLClassDiagram" and e.name == "Part")
        self.assertEqual(self.run_apply([{"op": "delete", "target": f"guid:{diagram.guid}"}]), 0)
        result = doc_mod.Document.load(self.dir / "out.uml")
        self.assertEqual(result.find("Design Model::Part").type, "UMLPackage")
        self.assertEqual(result.find("Design Model::Part::Shape").type, "UMLClass")
        self.assertNotIn(diagram.guid, result.index)

    def test_member_added_to_a_box_with_hidden_compartments_is_reported(self):
        def run(document, edits):
            return [line for line in edit.apply_edits(document, edits) if "알림" in line]
        for hide, expected in ((True, 1), (False, 0)):
            document = doc_mod.Document.load(SAMPLE)
            self.assertEqual(run(document, [
                {"op": "create", "type": "UMLClass", "in": "Design Model::Part", "name": "Account"},
                {"op": "class_diagram", "in": "Design Model::Part", "name": "D", "hide_empty": hide,
                 "elements": ["Design Model::Part::Account"]}]), [])
            notes = run(document, [{"op": "create", "type": "UMLAttribute", "in": "Design Model::Part::Account",
                                    "name": "balance"}])
            self.assertEqual(len(notes), expected, notes)

    def test_reader_gives_the_guid_a_diagram_is_deleted_by(self):
        source = doc_mod.Document.load(SAMPLE)
        diagram = next(e for e in source.elements() if e.type == "UMLClassDiagram" and e.name == "Part")
        reader = _load("staruml5_reader")
        text = reader.to_markdown(reader.parse_project(SAMPLE), SAMPLE.name)
        self.assertIn(f"guid:{diagram.guid}", text)

    def test_reader_gives_the_guid_a_sequence_is_deleted_by(self):
        # 시퀀스는 그림의 guid 가 아니라 sequences 의 "set" 으로 지운다. 읽기 결과에 그 값이 나와야 한다.
        reader = _load("staruml5_reader")
        text = reader.to_markdown(reader.parse_project(LIBRARY), LIBRARY.name)
        found = seq.describe_sequences(doc_mod.Document.load(LIBRARY))
        self.assertEqual(len(found), 2)                 # 객체 기반 하나, 역할 기반 하나
        for one in found:
            self.assertIn("지울 때는 " + one["set"], text)

    def test_making_a_second_element_of_the_same_name_is_reported(self):
        document = doc_mod.Document.load(SAMPLE)
        log = edit.apply_edits(document, [
            {"op": "create", "type": "UMLClass", "in": "Design Model::Part", "name": "Shape"},
            {"op": "create", "type": "UMLClass", "in": "Design Model::Part", "name": "아직없는것"}])
        self.assertEqual(len([line for line in log if "알림" in line]), 1, log)

    def test_deleting_a_diagram_says_the_model_stays_and_names_the_lost_default(self):
        document = doc_mod.Document.load(SAMPLE)
        diagram = next(e for e in document.elements() if e.type == "UMLClassDiagram" and e.name == "Part")
        log = edit.apply_edits(document, [{"op": "delete", "target": f"guid:{diagram.guid}"}])
        self.assertTrue(any("그림만" in line for line in log), log)
        self.assertTrue(any("기본 다이어그램" in line for line in log), log)

    def test_bad_edit_leaves_no_output_and_reports_which_edit(self):
        code = self.run_apply([
            {"op": "create", "type": "UMLClass", "in": "Design Model::Part", "name": "A"},
            {"op": "create", "type": "UMLClass", "in": "Design Model::없는곳", "name": "B"},
        ])
        self.assertEqual(code, 2)
        self.assertFalse((self.dir / "out.uml").exists())

    def test_never_writes_over_the_source(self):
        edits_path = self.dir / "edits.json"
        edits_path.write_text("[]", encoding="utf-8")
        before = SAMPLE.read_bytes()
        self.assertEqual(edit.main(["apply", str(SAMPLE), str(edits_path), "-o", str(SAMPLE)]), 2)
        self.assertEqual(SAMPLE.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
