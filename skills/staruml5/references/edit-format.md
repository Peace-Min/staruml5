# 편집 형식

`staruml5_edit.py apply 원본.uml 편집.json -o 결과.uml`에 주는 편집 파일의 전체 설명이다.
예시는 `assets/samples/library.edits.json`(도서 대출)에 통째로 있다.

## 요소를 가리키는 방법

- `"Class::Book"` 이름 경로. 최상위 프로젝트 이름은 쓰지 않는다.
- `"guid:XXXXXXXXXXXXXXXXXXXXXXXX"` 같은 이름이 여럿일 때. guid는 읽기 결과와 적용 출력에 나온다.
- `"@별칭"` 같은 편집 파일에서 `"as"`로 붙인 이름.
- `"/"` 프로젝트 자체. 최상위 패키지를 만들 때 `"in": "/"`로 쓴다.

## 모델 요소: create, set, delete

```json
{"edits": [
  {"op": "create", "as": "c", "type": "UMLClass", "in": "Class", "name": "LoanService",
   "attrs": {"Documentation": "설명", "StereotypeName": "control"}},
  {"op": "create", "type": "UMLAttribute", "in": "@c", "name": "maxLoans",
   "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate", "InitialValue": "5"}},
  {"op": "create", "as": "op", "type": "UMLOperation", "in": "@c", "name": "lend"},
  {"op": "create", "type": "UMLParameter", "in": "@op", "name": "title",
   "attrs": {"TypeExpression": "string"}},
  {"op": "create", "type": "UMLParameter", "in": "@op",
   "attrs": {"DirectionKind": "pdkReturn", "TypeExpression": "bool"}},
  {"op": "create", "type": "UMLGeneralization", "in": "Class",
   "refs": {"Child": "Class::Book", "Parent": "Class::LibraryItem"}},
  {"op": "create", "type": "UMLDependency", "in": "Class",
   "refs": {"Client": "@c", "Supplier": "Class::Catalog"}},
  {"op": "create", "as": "a", "type": "UMLAssociation", "in": "Class"},
  {"op": "create", "type": "UMLAssociationEnd", "in": "@a",
   "refs": {"Participant": "@c"}, "attrs": {"Multiplicity": "1"}},
  {"op": "create", "type": "UMLAssociationEnd", "in": "@a", "name": "members",
   "refs": {"Participant": "Class::Member"},
   "attrs": {"Multiplicity": "0..*", "Aggregation": "akComposite"}},
  {"op": "set", "target": "Class::Book", "attrs": {"Documentation": "고친 설명"}},
  {"op": "delete", "target": "Class::Old"}
]}
```

`"in"`은 새 요소를 담을 부모다. 들어갈 자리는 종류에 맞춰 자동으로 고른다(속성은 `Attributes`, 연산은
`Operations`). 자리가 여럿이면 `"where"`로 지정한다. StarUML 화면에서 만들 수 없는 조합(패키지 바로 아래의
속성 같은 것)은 도구가 거부한다.

자주 쓰는 종류와 꼭 필요한 참조.

| 종류 | 담는 곳 (`in`) | 참조 (`refs`) |
|---|---|---|
| UMLPackage | 패키지, 프로젝트(`"/"`) | |
| UMLClass, UMLInterface, UMLEnumeration, UMLActor, UMLUseCase | 패키지 | |
| UMLAttribute, UMLOperation | 클래스 | 속성의 타입을 클래스로 걸려면 `Type_` |
| UMLParameter | 연산 | 반환값은 `DirectionKind: pdkReturn` |
| UMLEnumerationLiteral | 열거형 | |
| UMLGeneralization | 패키지 | `Child`, `Parent` |
| UMLDependency, UMLRealization | 패키지 | `Client`, `Supplier` |
| UMLAssociation + UMLAssociationEnd 2개 | 패키지, 끝은 연관 안 | 끝마다 `Participant` |
| UMLInclude, UMLExtend | 패키지 | `Base` 와 `Addition` 또는 `Extension` |

값이 기본값과 같으면 저장되지 않는다(예: `Visibility`의 `vkPublic`). 양방향 관계의 반대쪽은 자동으로 맞춰진다.
다른 종류와 속성은 `types`, `describe 종류이름`으로 본다.

## 클래스 다이어그램: class_diagram

클래스 상자, 속성 칸과 연산 칸, 관계선까지 통째로 만든다. 클래스와 관계는 위의 `create`로 먼저 모델에
만들어 두고, 여기서는 가리키기만 한다.

```json
{"op": "class_diagram", "in": "ClassDiagram", "name": "도서 대출 구조",
 "elements": ["@c", "Class::Catalog", "Class::Member", "Class::LibraryItem", "Class::Book"]}
```

- `elements`에는 클래스, 인터페이스, 열거형, 액터, 패키지를 넣을 수 있다.
- 관계선은 따로 적지 않는다. 그린 요소들 사이에 모델에 있는 일반화, 실체화, 의존, 연관을 찾아 모두 그린다.
  일부만 그리려면 `"relations": [관계를 가리키는 목록]`, 선 없이 그리려면 `"relations": []`.
- 자리는 자동으로 잡는다. 일반화는 부모가 위, 의존은 쓰는 쪽이 위, 연관은 첫째 끝이 위다.
  자리를 직접 정하려면 `elements` 대신 `"rows": [["@base"], ["@c", "Class::Book"]]`처럼 위에서 아래로 줄을,
  줄 안에서는 왼쪽부터 적는다.
- 속성과 연산은 모델에서 읽어 그려진다. 다이어그램에 따로 적지 않는다. 이름만 그리려면 `"members": false`.
- 화살촉은 일반화에서 부모 쪽, 의존에서 `Supplier` 쪽에 붙는다. 연관의 역할 이름과 다중성은
  `UMLAssociationEnd`의 `name`과 `Multiplicity`가 선 끝에 표시된다.
- 여러 줄을 건너뛰는 선은 사이 줄의 상자를 피해 옆으로 지나가게 놓는다. 선끼리 엇갈리는 것은 줄이지
  않으므로, 관계가 많은 클래스를 한 다이어그램에 다 넣으면 읽기 어렵다.
- 자기 자신과 이어진 연관은 그리지 않는다. 적용 결과에 `알림:`이 나온다.
- 같은 두 클래스 사이에 같은 종류의 관계가 모델에 여러 개 있으면 적용 결과에 `알림:`이 나온다. 대개 그림에서만
  지우고 모델에 남은 것이다. 사용자에게 알리고, 지울지는 사용자가 정한다.
- 기존 클래스 다이어그램을 고치려면 그 다이어그램을 `delete`하고 `class_diagram`으로 다시 만든다.
  이때 사람이 손으로 옮긴 위치는 사라진다. 모델의 클래스와 관계는 지워지지 않는다.

## 시퀀스 다이어그램: sequence

객체 상자, 생명선, 화살표, 번호 라벨, 묶음 상자까지 통째로 만든다.

```json
{"op": "sequence", "in": "SequenceDiagram", "name": "도서 대출",
 "objects": [
   {"as": "who", "class": "Class::Librarian"},
   {"as": "svc", "class": "Class::LoanService"},
   {"as": "cat", "class": "Class::Catalog"}
 ],
 "messages": [
   {"from": "who", "to": "svc", "name": "lend", "operation": "Class::LoanService::lend"},
   {"from": "svc", "to": "cat", "name": "find"},
   {"from": "cat", "to": "svc", "name": "item", "kind": "return"},
   {"from": "svc", "to": "svc", "name": "대출 한도 확인"},
   {"from": "svc", "to": "who", "name": "대출 완료", "kind": "return"},
   {"from": "svc", "to": "who", "name": "대출 거절", "kind": "return"}
 ],
 "fragments": [
   {"kind": "alt", "from": 5, "to": 6,
    "operands": [{"guard": "한도 이내", "to": 5}, {"guard": "한도 초과"}]}
 ]}
```

- `objects`는 가로 순서, `messages`는 위에서 아래 순서다. 메시지 순서가 곧 번호다.
- 객체는 `"class"`로 선언된 클래스나 액터를 가리킨다. `"name"`만 있는 객체는 어떤 클래스와도 연결되지
  않으므로 쓰지 않는다. 필요한 클래스가 없으면 같은 편집 파일에서 `create`로 먼저 만든다.
- `kind`: `call`(기본, 활성 막대 표시), `send`, `return`(점선), `create`, `destroy`.
- `from`과 `to`가 같으면 자기 호출이다.
- `call`에 `"operation"`을 주면 실제 연산과 연결된다. 그 밖에 `"arguments"`, `"return"`, `"iteration"`,
  `"branch"`, `"stereotype"`.
- `fragments`의 `from`, `to`는 1부터 세는 메시지 번호다. 칸이 하나면 `operands` 대신 `"guard"`만 쓴다.
  종류는 `alt`, `opt`, `loop`, `par`, `break` 등 12가지다. 묶음끼리는 한쪽이 다른 쪽 안에 완전히 들어가야 한다.

기존 시퀀스를 고치려면 먼저 되읽는다.

```
python staruml5_edit.py sequences 모델.uml
```

같은 형식의 JSON이 나온다. 그 출력의 `"set"` 값을 `delete`하고 손본 내용으로 `sequence`를 다시 만든다.
이때 사람이 손으로 옮긴 위치와 글상자는 사라진다. `not_read.other_views`가 0이 아니면 글상자나 메모가
있다는 뜻이다. 글상자와 메모는 만들지도 되읽지도 않는다. 조건은 묶음 칸의 `guard`로 쓴다.

## 새 리소스의 위치

사용자가 위치를 말하지 않았으면, 그 종류가 이미 모여 있는 상위 패키지 바로 아래에 만든다. 예를 들어
클래스가 `Class` 패키지에, 클래스 다이어그램이 `ClassDiagram` 패키지에 모여 있는 프로젝트라면 새 클래스는
`Class` 바로 아래, 새 다이어그램은 `ClassDiagram` 바로 아래다. 그 아래의 하위 패키지로 나누는 일은 사람이
한다. 사용자가 위치를 말한 경우에만 그 하위 패키지에 넣는다.
