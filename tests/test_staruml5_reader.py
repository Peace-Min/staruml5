"""staruml5_reader 검증.

실행: python -I test_staruml5_reader.py
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "skills" / "staruml5" / "scripts"      # 도구가 있는 곳
# -I 옵션으로 실행하면 스크립트 폴더가 import 경로에 없으므로 경로로 직접 불러온다.
_spec = importlib.util.spec_from_file_location("staruml5_reader", HERE / "staruml5_reader.py")
reader = importlib.util.module_from_spec(_spec)
import sys

sys.modules["staruml5_reader"] = reader
_spec.loader.exec_module(reader)

SAMPLE = ROOT / "tests" / "data" / "freecad" / "PythonClassModel.uml"      # FreeCAD 프로젝트의 파일
LIBRARY = ROOT / "skills" / "staruml5" / "assets" / "samples" / "library.uml"

# 직접 만든 작은 파일. 속성 이름 일부(Connections, Participant, TypeExpression 등)는
# StarUML 5.0 메타모델에 대한 기억을 따른 것이고 실제 파일로 확인한 것은 아니다.
SYNTHETIC = """<?xml version="1.0" encoding="{encoding}"?>
<XPD:PROJECT xmlns:XPD="http://www.staruml.com" version="1">
<XPD:HEADER><XPD:SUBUNITS>{subunits}</XPD:SUBUNITS></XPD:HEADER>
<XPD:BODY>
<XPD:OBJ name="DocumentElement" type="UMLProject" guid="P">
<XPD:ATTR name="Title" type="string">주문 시스템</XPD:ATTR>
<XPD:OBJ name="OwnedElements[0]" type="UMLModel" guid="M">
<XPD:ATTR name="Name" type="string">설계</XPD:ATTR>
<XPD:REF name="Namespace">P</XPD:REF>
<XPD:OBJ name="OwnedElements[0]" type="UMLClass" guid="C1">
<XPD:ATTR name="Name" type="string">주문</XPD:ATTR>
<XPD:REF name="Namespace">M</XPD:REF>
<XPD:ATTR name="#Associations" type="integer">1</XPD:ATTR>
<XPD:REF name="Associations[0]">E1</XPD:REF>
<XPD:REF name="Views[0]">V1</XPD:REF>
<XPD:OBJ name="Operations[0]" type="UMLOperation" guid="O1">
<XPD:ATTR name="Name" type="string">합계</XPD:ATTR>
<XPD:ATTR name="Visibility" type="UMLVisibilityKind">vkPrivate</XPD:ATTR>
<XPD:REF name="Owner">C1</XPD:REF>
<XPD:OBJ name="Parameters[0]" type="UMLParameter" guid="PA1">
<XPD:ATTR name="Name" type="string">할인율</XPD:ATTR>
<XPD:ATTR name="TypeExpression" type="string">double</XPD:ATTR>
</XPD:OBJ>
<XPD:OBJ name="Parameters[1]" type="UMLParameter" guid="PA2">
<XPD:ATTR name="DirectionKind" type="UMLParameterDirectionKind">pdkReturn</XPD:ATTR>
<XPD:ATTR name="TypeExpression" type="string">int</XPD:ATTR>
</XPD:OBJ>
</XPD:OBJ>
<XPD:OBJ name="Attributes[0]" type="UMLAttribute" guid="A1">
<XPD:ATTR name="Name" type="string">고객</XPD:ATTR>
<XPD:REF name="Type_">C2</XPD:REF>
<XPD:REF name="Owner">C1</XPD:REF>
<XPD:ATTR name="Multiplicity" type="string">1</XPD:ATTR>
</XPD:OBJ>
</XPD:OBJ>
<XPD:OBJ name="OwnedElements[1]" type="UMLClass" guid="C2">
<XPD:ATTR name="Name" type="string">고객</XPD:ATTR>
<XPD:REF name="Namespace">M</XPD:REF>
<XPD:REF name="TypedFeatures[0]">A1</XPD:REF>
<XPD:REF name="Associations[0]">E2</XPD:REF>
</XPD:OBJ>
<XPD:OBJ name="OwnedElements[2]" type="UMLAssociation" guid="AS">
<XPD:REF name="Namespace">M</XPD:REF>
<XPD:OBJ name="Connections[0]" type="UMLAssociationEnd" guid="E1">
<XPD:REF name="Association">AS</XPD:REF>
<XPD:REF name="Participant">C1</XPD:REF>
</XPD:OBJ>
<XPD:OBJ name="Connections[1]" type="UMLAssociationEnd" guid="E2">
<XPD:ATTR name="Multiplicity" type="string">0..*</XPD:ATTR>
<XPD:REF name="Association">AS</XPD:REF>
<XPD:REF name="Participant">C2</XPD:REF>
</XPD:OBJ>
</XPD:OBJ>
<XPD:OBJ name="OwnedElements[3]" type="UMLDependency" guid="D1">
<XPD:REF name="Namespace">M</XPD:REF>
<XPD:REF name="Client">C1</XPD:REF>
<XPD:REF name="Supplier">GONE</XPD:REF>
</XPD:OBJ>
<XPD:OBJ name="OwnedDiagrams[0]" type="UMLClassDiagram" guid="DG">
<XPD:ATTR name="Name" type="string">주문도</XPD:ATTR>
<XPD:REF name="DiagramOwner">M</XPD:REF>
<XPD:OBJ name="DiagramView" type="UMLClassDiagramView" guid="DV">
<XPD:OBJ name="OwnedViews[0]" type="UMLClassView" guid="V1">
<XPD:ATTR name="Left" type="integer">10</XPD:ATTR>
<XPD:REF name="Model">C1</XPD:REF>
</XPD:OBJ>
</XPD:OBJ>
</XPD:OBJ>
</XPD:OBJ>
</XPD:OBJ>
</XPD:BODY>
</XPD:PROJECT>
"""


def write_synthetic(folder, encoding="UTF-8", subunits=""):
    path = Path(folder) / "synthetic.uml"
    text = SYNTHETIC.format(encoding=encoding, subunits=subunits)
    path.write_bytes(text.encode(encoding))
    return path


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = write_synthetic(self._tmp.name)
        self.md = reader.to_markdown(reader.parse_project(self.path), "synthetic.uml")

    def test_title_and_korean_names(self):
        self.assertIn("# StarUML 5 모델: 주문 시스템", self.md)
        self.assertIn("Class `주문`", self.md)

    def test_layout_is_dropped(self):
        self.assertNotIn("Left", self.md)
        self.assertNotIn("ClassView", self.md)

    def test_operation_signature_includes_params_and_return(self):
        self.assertIn("Operation `-합계(할인율: double): int`", self.md)
        # 시그니처에 이미 들어간 매개변수는 따로 줄을 차지하지 않는다.
        self.assertNotIn("Parameter `", self.md)

    def test_attribute_type_resolved_through_reference(self):
        self.assertIn("Attribute `고객: 고객` (Multiplicity=1)", self.md)

    def test_back_references_hidden_but_forward_kept(self):
        self.assertNotIn("Associations[0]", self.md)
        self.assertNotIn("TypedFeatures[0]", self.md)
        self.assertNotIn("Namespace", self.md)
        self.assertIn("Participant → `설계::주문`", self.md)
        self.assertIn("AssociationEnd (Multiplicity=0..*, Participant → `설계::고객`)", self.md)

    def test_missing_reference_is_reported(self):
        self.assertIn("Supplier → (이 파일에 없는 요소)", self.md)
        self.assertIn("찾지 못한 참조가 1개", self.md)

    def test_diagram_lists_shown_elements(self):
        # guid 가 함께 나와야 패키지와 이름이 같은 다이어그램도 가리킬 수 있다.
        self.assertIn("- `주문도` (ClassDiagram, 위치: `설계`, guid:DG): Class `주문`", self.md)

    def test_elements_missing_from_every_diagram_are_marked(self):
        # 주문은 그림에 있고, 고객은 같은 종류인데 어느 그림에도 없다.
        self.assertIn("Class `고객` [다이어그램에 없음]", self.md)
        self.assertNotIn("Class `주문` [다이어그램에 없음]", self.md)
        self.assertIn("그려지지 않은 요소가 1개", self.md)

    def test_mermaid(self):
        mermaid = reader.to_mermaid(reader.parse_project(self.path))
        self.assertTrue(mermaid.startswith("classDiagram\n"))
        self.assertIn('["주문"]', mermaid)
        self.assertIn(" : -합계(할인율: double): int", mermaid)
        self.assertRegex(mermaid, r"\n  \w+ -- \w+\n")
        self.assertIn("그리지 못한 Dependency: 1개", mermaid)


class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def test_cp949_file_is_readable(self):
        path = write_synthetic(self._tmp.name, encoding="cp949")
        md = reader.to_markdown(reader.parse_project(path))
        self.assertIn("Class `주문`", md)

    def test_subunits_are_flagged(self):
        path = write_synthetic(self._tmp.name, subunits="<XPD:SUBUNIT>part.unt</XPD:SUBUNIT>")
        md = reader.to_markdown(reader.parse_project(path))
        self.assertIn("유닛 파일", md)
        self.assertIn("part.unt", md)

    def test_dtd_is_rejected(self):
        path = Path(self._tmp.name) / "evil.uml"
        path.write_text('<!DOCTYPE x [<!ENTITY a "b">]><x/>', encoding="utf-8")
        with self.assertRaises(reader.ReaderError):
            reader.parse_project(path)

    def test_non_staruml5_file_is_rejected(self):
        path = Path(self._tmp.name) / "new.mdj"
        path.write_text('{"_type": "Project"}', encoding="utf-8")
        with self.assertRaises(reader.ReaderError):
            reader.parse_project(path)

    def test_cli_returns_error_code_for_missing_file(self):
        self.assertEqual(reader.main([str(Path(self._tmp.name) / "none.uml")]), 2)


@unittest.skipUnless(SAMPLE.exists(), "공개 샘플 파일이 없음")
class FreeCadSampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = reader.parse_project(SAMPLE)
        cls.md = reader.to_markdown(cls.project, SAMPLE.name)

    def test_counts_match_the_file(self):
        kinds = [n.type for n in self.project.nodes]
        self.assertEqual(kinds.count("UMLClass"), 13)
        self.assertEqual(kinds.count("UMLGeneralization"), 11)
        self.assertEqual(kinds.count("UMLPackage"), 2)

    def test_class_members_and_docs(self):
        self.assertIn("Class `Shape`: Topologic shape Base Class", self.md)
        self.assertIn("Attribute `Edges`: List of all Edges", self.md)
        self.assertIn("Operation `fuse()`", self.md)

    def test_generalization_names_both_ends(self):
        self.assertIn(
            "Generalization (Child → `Design Model::Part::Wire`, "
            "Parent → `Design Model::Part::Shape`)",
            self.md,
        )

    def test_no_guids_or_layout_leak(self):
        self.assertNotIn("k5Q9xp7TY0eYDL0XnL5rhwAA", self.md)
        self.assertNotIn("clMaroon", self.md)

    def test_output_is_much_smaller(self):
        self.assertLess(len(self.md.encode("utf-8")), SAMPLE.stat().st_size / 10)


if __name__ == "__main__":
    unittest.main()
