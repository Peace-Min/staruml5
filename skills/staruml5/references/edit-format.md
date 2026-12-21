# 편집 형식

`staruml5_edit.py apply 원본.uml 편집.json -o 결과.uml`에 주는 편집 파일의 전체 설명이다.
예시는 `assets/samples/library.edits.json`(도서 대출)에 통째로 있다.

예시의 `Library`는 그 예시 파일의 패키지 이름일 뿐이다. 패키지 구조는 파일마다 다르다. 클래스와
다이어그램을 한 패키지에 두는 파일도 있고, 기능별 패키지(`Design Model::Part`)나 종류별 패키지로 나눈
파일도 있다. 실제 경로는 읽기 결과에서 찾아 쓰고, 새 요소의 위치는 `SKILL.md`의 "새 요소의 위치"대로 정한다.

op가 읽지 않는 항목이 있으면 도구는 그 편집을 거부하고 `쓰이지 않은 항목이 있습니다: nodes[2].lable`처럼
위치를 알려 준다. 철자를 고치거나 그 op가 받는 항목인지 이 문서에서 확인한다. 되읽기 결과에만 있는 `delete`,
`set`, `not_read`, `class_name`과 `_`로 시작하는 항목(메모)은 받아서 버린다.

액티비티의 노드와 화살표와 구획, 상태와 전이, 시퀀스와 협력의 객체와 메시지, 시퀀스의 묶음에는 `"doc"`(설명,
StarUML의 Documentation)을 줄 수 있다. 묶음을 뺀 나머지는 `"stereotype"`도 받는다. 둘 다 되읽기에 담겨 나와서,
지우고 다시 만들어도 남는다.

## 요소를 가리키는 방법

- `"Library::Book"` 이름 경로. 최상위 프로젝트 이름은 쓰지 않는다. 깊은 경로도 같다
  (`"Design Model::Part::Shape"`).
- `"guid:XXXXXXXXXXXXXXXXXXXXXXXX"` 같은 이름이 여럿일 때, 그리고 다이어그램을 지울 때. 다이어그램의 guid는
  읽기 결과의 다이어그램 줄에 나온다. 시퀀스와 협력은 값이 둘이다. `guid:`는 그림 자체이고, "지울 때는 guid:"는
  객체와 메시지까지 든 묶음이다(`sequences`, `collaborations` 출력의 `"set"`, 적용 출력의 `만듦:` 줄과 같은 값).
  시퀀스와 협력을 지우거나 다시 만들 때는 묶음의 값을 쓴다. 클래스 같은 모델 요소의 guid는 읽기 결과에 나오지 않는다. 이름 경로가 겹치면
  도구의 오류 문구가 후보의 guid를 알려 준다.
- `"@별칭"` 같은 편집 파일에서 `"as"`로 붙인 이름. `create`와 다이어그램을 만드는 명령 모두 `"as"`를 받는다.
- `"/"` 프로젝트 자체. 최상위 패키지를 만들 때 `"in": "/"`로 쓴다.

## 모델 요소: create, set, delete

```json
{"edits": [
  {"op": "create", "as": "c", "type": "UMLClass", "in": "Library", "name": "LoanService",
   "attrs": {"Documentation": "설명", "StereotypeName": "control"}},
  {"op": "create", "type": "UMLAttribute", "in": "@c", "name": "maxLoans",
   "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate", "InitialValue": "5"}},
  {"op": "create", "as": "op", "type": "UMLOperation", "in": "@c", "name": "lend"},
  {"op": "create", "type": "UMLParameter", "in": "@op", "name": "title",
   "attrs": {"TypeExpression": "string"}},
  {"op": "create", "type": "UMLParameter", "in": "@op",
   "attrs": {"DirectionKind": "pdkReturn", "TypeExpression": "bool"}},
  {"op": "create", "type": "UMLGeneralization", "in": "Library",
   "refs": {"Child": "Library::Book", "Parent": "Library::LibraryItem"}},
  {"op": "create", "type": "UMLDependency", "in": "Library",
   "refs": {"Client": "@c", "Supplier": "Library::Catalog"}},
  {"op": "create", "as": "a", "type": "UMLAssociation", "in": "Library"},
  {"op": "create", "type": "UMLAssociationEnd", "in": "@a",
   "refs": {"Participant": "Library::Catalog"}, "attrs": {"Aggregation": "akComposite"}},
  {"op": "create", "type": "UMLAssociationEnd", "in": "@a", "name": "items",
   "refs": {"Participant": "Library::LibraryItem"}, "attrs": {"Multiplicity": "0..*"}},
  {"op": "set", "target": "Library::Book", "attrs": {"Documentation": "고친 설명"}},
  {"op": "delete", "target": "Library::Old"}
]}
```

`"in"`은 새 요소를 담을 부모다. 들어갈 자리는 종류에 맞춰 자동으로 고른다(속성은 `Attributes`, 연산은
`Operations`). 자리가 여럿이면 `"where"`로 지정한다. StarUML 화면에서 만들 수 없는 조합(패키지 바로 아래의
속성 같은 것)은 도구가 거부한다. 형식 규칙상으로는 되는 조합을 그래도 만들어야 하면 `"force": true`를 준다.

자주 쓰는 종류와 꼭 필요한 참조. 표의 "패키지"에는 `UMLModel`(StarUML이 기본으로 만드는 `Design Model` 등)도 들어간다.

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

- 값이 기본값과 같으면 저장되지 않는다(예: `Visibility`의 `vkPublic`). 양방향 관계의 반대쪽은 자동으로 맞춰진다.
- 연산의 이름에는 괄호를 붙이지 않는다(`"name": "lend"`). 괄호와 매개변수는 그릴 때 붙는다.
- 같은 자리에 같은 이름, 같은 종류의 요소를 또 만들면 만들어지고 `알림:`이 나온다. 막지는 않는다.
- 합성과 집합은 `Aggregation`(`akComposite`, `akAggregate`)을 **전체 쪽 끝**에 준다. 마름모가 그 끝에 그려진다.
  위 예시에서는 `Catalog`가 전체다.
- 같은 두 클래스 사이에 연관을 여러 개 둘 수 있다(출발 공항과 도착 공항). 끝의 `name`(역할 이름)으로 구분한다.
- 다른 종류와 속성은 `types`, `describe 종류이름`으로 본다.

### delete가 함께 지우는 것

`delete`는 그 요소와 그 안에 든 것을 지우고, 다음도 함께 지운다. 남겨 두면 끝이 없는 관계와 모델이 없는
상자가 파일에 남기 때문이다.

- 그 요소를 끝으로 갖는 관계: 일반화, 의존, 실체화, 연관, 포함, 확장, 메시지, 전이.
- 그 요소를 그린 상자와, 그 상자에 붙은 선.

적용 출력의 `함께 지움` 줄에 종류별 개수가 나온다. 사용자에게 전한다.

지우지 않고 남지만 연결이 끊기는 것도 있다. 클래스를 지우면 그 클래스를 가리키던 시퀀스와 협력의 객체는 이름
없는 상자가 되고, 그 클래스의 연산을 부르던 메시지는 연산 연결을 잃는다. 이때 `알림: 지운 요소를 가리키던 참조가
끊겼습니다: Object의 Classifier 2개, CallAction의 Operation 4개.`와 그 다이어그램 이름이 나온다. 사용자에게 전하고
그 다이어그램을 다시 그릴지 묻는다.

같은 이름 경로에 모델 요소와 다이어그램이 함께 있으면(패키지 `Part`와 그 안의 다이어그램 `Part`가 아니라,
같은 부모 아래의 패키지 `Part`와 다이어그램 `Part`) `delete`는 거부하고 둘의 guid와 종류를 알려 준다.
그중 지우려는 것의 guid로 다시 쓴다.

## 클래스 다이어그램: class_diagram

클래스 상자, 속성 칸과 연산 칸, 관계선까지 통째로 만든다. 클래스와 관계는 위의 `create`로 먼저 모델에
만들어 두고, 여기서는 가리키기만 한다.

```json
{"op": "class_diagram", "in": "Library", "name": "도서 대출 구조",
 "elements": ["@c", "Library::Catalog", "Library::Member", "Library::LibraryItem", "Library::Book"]}
```

- `elements`에는 클래스, 인터페이스, 열거형, 액터, 패키지를 넣을 수 있다.
- 관계선은 따로 적지 않는다. 그린 요소들 사이에 모델에 있는 일반화, 실체화, 의존, 연관을 찾아 모두 그린다.
  일부만 그리려면 `"relations": [관계를 가리키는 목록]`, 선 없이 그리려면 `"relations": []`.
- 자리는 자동으로 잡는다. 일반화는 부모가 위, 의존은 쓰는 쪽이 위, 연관은 첫째 끝이 위다.
  자리를 직접 정하려면 `elements` 대신 `"rows": [["@base"], ["@c", "Library::Book"]]`처럼 위에서 아래로 줄을,
  줄 안에서는 왼쪽부터 적는다.
- 속성과 연산은 모델에서 읽어 그려진다. 다이어그램에 따로 적지 않는다. 이름만 그리려면 `"members": false`.
- 속성이나 연산이 없는 클래스도 StarUML처럼 빈 칸 두 개를 그린다. 빈 칸 없이 이름만 그리려면
  `"hide_empty": true`. 단, 숨긴 칸은 StarUML에서 "Suppress Attributes/Operations"를 켠 것과 같아서, 나중에
  속성을 추가해도 그 그림에는 나오지 않는다. 액터와 인터페이스는 StarUML의 기본값대로 빈 칸을 그리지 않는다.
- 화살촉은 일반화에서 부모 쪽, 의존에서 `Supplier` 쪽에 붙는다. 연관의 역할 이름과 다중성은
  `UMLAssociationEnd`의 `name`과 `Multiplicity`가 선 끝에 표시된다.
- 여러 줄을 건너뛰는 선은 사이 줄의 상자를 피해 옆으로 지나가게 놓는다. 선끼리 엇갈리는 것은 줄이지
  않는다. 캡처로 보고, 어색하면 `rows`로 자리를 바꾸거나 다이어그램을 나눈다.
- 자기 자신과 이어진 연관은 그리지 않는다. 적용 결과에 `알림:`이 나온다.
- 같은 두 요소 사이에 이름, 스테레오타입, 역할 이름까지 같은 관계가 모델에 여러 개 있으면 `알림:`이 나온다.
  같은 관계를 두 번 만든 것일 수 있다. 사용자에게 알리고, 지울지는 사용자가 정한다. 역할 이름이 다른 연관은
  정상이라 알리지 않는다.
- 기존 클래스 다이어그램을 고치려면 그 다이어그램을 guid로 `delete`하고 `class_diagram`으로 다시 만든다.
  guid는 읽기 결과의 다이어그램 줄에 있다. 이때 사람이 손으로 옮긴 위치, 사선으로 그은 선, 패키지 상자 안에
  넣은 배치, 기본 다이어그램 표시는 사라진다. 모델의 클래스와 관계는 지워지지 않는다.

## 유스케이스 다이어그램: usecase_diagram

액터와 유스케이스, 그 사이의 관계를 먼저 `create`로 만들고 여기서는 가리킨다.

```json
{"op": "usecase_diagram", "in": "Library", "name": "대출 업무", "boundary": "도서관 시스템",
 "elements": ["Library::Clerk", "@pay", "Library::도서 대출", "Library::회원 확인"], "right": ["@pay"]}
```

- `elements`에는 액터(`UMLActor`)와 유스케이스(`UMLUseCase`)만 넣는다. 그 사이의 연관, 포함, 확장, 일반화, 의존은
  모델에서 찾아 그린다. 일부만 그리려면 `"relations"`에 목록을, 선 없이 그리려면 `[]`를 준다.
- 액터와 유스케이스는 `UMLAssociation`으로 잇는다. 끝(`UMLAssociationEnd`) 두 개의 `Participant`가 액터와
  유스케이스다.
- `UMLInclude`는 `Base`(포함하는 쪽)에서 `Addition`(포함되는 쪽)으로, `UMLExtend`는 `Extension`(확장하는 쪽)에서
  `Base`(확장되는 쪽)로 화살표가 그려진다. `<<include>>`, `<<extend>>` 글자는 자동으로 붙는다.
- `boundary`는 시스템 경계 상자의 제목이다. 빼면 상자를 그리지 않는다. 경계는 그림에만 있고 모델에는 없다.
- `right`에 적은 액터는 오른쪽에 놓인다(결제 시스템 같은 외부 시스템). 나머지 액터는 왼쪽이다.
- 유스케이스는 세로 줄로 놓인다. 왼쪽 액터와 이어진 것이 첫째 줄, 포함되거나 확장하는 것이 다음 줄이다. 직접
  정하려면 `"columns": [["Library::도서 대출"], ["Library::회원 확인"]]`처럼 왼쪽 줄부터 적는다.
- 기존 다이어그램을 고칠 때는 `staruml5_edit.py usecases 모델.uml`로 되읽는다. 다이어그램마다 `elements`, `right`,
  `boundary`가 같은 형식으로 나온다. 함께 나오는 `"delete"`를 편집에 넣고 손본 내용으로 다시 만든다. 유스케이스를
  모델에서 `delete`하기만 할 때는 그림의 상자와 선도 함께 지워지므로 다시 그리지 않아도 된다.
- 연관의 끝 두 개는 어느 쪽을 먼저 만들어도 된다.

## 액티비티 다이어그램: activity

노드, 화살표, 구획(스윔레인)을 모델과 그림에 함께 만든다. `create`로 먼저 만들 것이 없다.

```json
{"op": "activity", "in": "Library", "name": "대출 절차",
 "lanes": [{"as": "m", "name": "회원"}, {"as": "s", "name": "대출 시스템"}],
 "nodes": [
   {"as": "start", "kind": "initial", "lane": "m"},
   {"as": "ask", "name": "대출 신청", "lane": "m"},
   {"as": "ok", "kind": "decision", "lane": "s"},
   {"as": "save", "name": "대출 기록 저장", "lane": "s"},
   {"as": "end", "kind": "final", "lane": "m"}],
 "flows": [
   {"from": "start", "to": "ask"}, {"from": "ask", "to": "ok"},
   {"from": "ok", "to": "save", "guard": "대출 가능"},
   {"from": "ok", "to": "end", "guard": "연체 중"},
   {"from": "save", "to": "end"}]}
```

| `kind` | 뜻 | 그림 |
|---|---|---|
| `action`(기본) | 동작 | 둥근 상자에 이름 |
| `initial`, `final`, `flow_final` | 시작, 끝, 한 갈래만 끝 | 검은 점, 테 두른 점, 가위표 |
| `decision`, `merge` | 조건으로 갈라짐, 다시 모임 | 마름모(StarUML에서는 둘이 같은 종류다) |
| `fork`, `join` | 동시에 진행, 모두 끝나면 합침 | 굵은 막대(둘이 같은 종류다) |
| `object` | 주고받는 자료 | 네모 상자에 `[이름]` |
| `send`, `accept` | 신호 보냄, 신호 받음 | 튀어나온 상자, 파인 상자 |

- 이름은 `action`, `object`, `send`, `accept`에만 쓴다. 그중 하나면 꼭 있어야 한다. 판단의 질문은 그림에
  나오지 않으므로, 나가는 화살표의 `guard`로 조건을 적는다. 대괄호는 자동으로 붙으니 쓰지 않는다.
- `guard`는 조건, `name`은 화살표의 이름이다. 둘 다 없어도 된다.
- `lanes`는 왼쪽부터의 순서다. 노드의 `lane`을 빼면 이어진 노드의 구획을 따른다. 구획이 필요 없으면 `lanes`를
  뺀다. StarUML은 노드가 어느 구획에 속하는지를 위치로만 나타낸다.
- 흐름은 위에서 아래로 놓이고, 되돌아가는 화살표는 옆으로 돌아간다. 자리는 직접 정할 수 없다. 판단에서 나가는
  화살표 중 `flows`에 먼저 적은 갈래가 곧게 내려가고 나머지는 옆으로 간다. 같은 구획에 남아 길게 이어지는 갈래를
  먼저 적는다. 그림이 어색하면 이 순서부터 바꿔 본다.
- 끝(`final`)은 여러 개여도 된다. "포기하면 끝"처럼 중간에 끝나는 갈래는 따로 끝을 두면 선이 짧아진다.
- 막대(`fork`, `join`)의 길이는 이어진 노드들을 덮게 자동으로 정해지고 여러 구획에 걸칠 수 있다. `lane`은 막대의
  기준 위치일 뿐이다.
- 자기 자신으로 가는 화살표는 만들 수 없다.
- `"in"`은 새로 만들 때는 패키지다. 도구가 그 아래에 `UMLActivityGraph`를 만들어 노드와 다이어그램을 넣는다.

기존 액티비티를 고치려면 먼저 되읽는다.

```
python staruml5_edit.py activities 모델.uml
```

다이어그램마다 같은 형식의 JSON이 나온다. 함께 나오는 `"delete"` 객체를 편집의 첫 항목으로 쓰고, 손본 내용을 같은
`"in"` 값으로 다시 만든다(`"op": "activity"`를 붙인다. `"delete"`와 `"not_read"`는 그대로 둬도 버려진다).

`not_read`에 있는 것은 다시 만들면 사라지거나 바뀐다. 사용자에게 먼저 알리고 진행할지 묻는다.

| `not_read`의 키 | 다시 만들면 |
|---|---|
| 뷰 종류 이름(`UMLNoteView`, `UMLTextView` 등), `other_views` | 메모, 글상자처럼 되읽지 못한 그림 요소가 사라진다 |
| `그림에 없는 전이(함께 지워짐)` | 모델에만 있던 전이가 지울 노드와 함께 지워진다 |
| `그림에 없는 객체`, `메시지`, `묶음`(`함께 지워짐`) | 시퀀스, 협력의 묶음에 모델로만 남아 있던 것이 지워진다 |
| `같은 묶음의 다른 다이어그램(함께 지워짐)` | 그 다이어그램도 함께 지워진다(이름 목록) |
| `다른 그림에도 그려진 요소(다시 만들면 하나 더 생김)` | 다른 그림의 것은 남고 같은 이름의 요소가 새로 생긴다 |
| `한 그림에 두 번 그려진 요소(다시 만들면 둘로 나뉨)` | 하나였던 요소가 둘이 된다 |
| `attributes` | 설명과 스테레오타입 밖에 사람이 정한 속성(`노드: 속성` 목록)이 사라진다 |

StarUML에서 그림의 Delete 키는 상자만 지우고 모델 요소는 남긴다. 그래서 실무 파일에는 "그림에 없는" 요소가 흔하다.

## 시퀀스 다이어그램: sequence

객체 상자, 생명선, 화살표, 번호 라벨, 묶음 상자까지 통째로 만든다.

```json
{"op": "sequence", "in": "Library", "name": "도서 대출",
 "objects": [
   {"as": "who", "class": "Library::Librarian"},
   {"as": "svc", "class": "Library::LoanService"},
   {"as": "cat", "class": "Library::Catalog"},
   {"as": "mail", "name": "메일 서버"}
 ],
 "messages": [
   {"from": "who", "to": "svc", "name": "lend", "operation": "Library::LoanService::lend"},
   {"from": "svc", "to": "cat", "name": "find"},
   {"from": "cat", "to": "svc", "name": "item", "kind": "return"},
   {"from": "svc", "to": "svc", "name": "대출 한도 확인"},
   {"from": "svc", "to": "mail", "name": "반납일 안내", "kind": "send"},
   {"from": "svc", "to": "who", "name": "대출 완료", "kind": "return"},
   {"from": "svc", "to": "who", "name": "대출 거절", "kind": "return"}
 ],
 "fragments": [
   {"kind": "alt", "from": 5, "to": 7,
    "operands": [{"guard": "한도 이내", "to": 6}, {"guard": "한도 초과"}]}
 ]}
```

- `"in"`은 다이어그램을 둘 패키지다. 도구가 그 아래에 `CollaborationInstanceSet`과 `InteractionInstanceSet`을
  만들어 다이어그램을 넣는다(StarUML이 하는 것과 같다).
- `objects`는 가로 순서, `messages`는 위에서 아래 순서다. 메시지 순서가 곧 번호다.
- 객체에는 `"class"`와 `"name"` 중 하나가 있어야 한다. `"class"`는 모델에 있는 클래스나 액터를 가리키고
  상자에 `: LoanService`로 표시된다. `"name"`만 주면 어떤 클래스와도 연결되지 않은 객체가 되고 상자에 이름만
  표시된다. 둘 다 주면 `이름 : 클래스`다. 언제 어느 쪽을 쓰는지는 `SKILL.md`의 "시퀀스의 객체"를 따른다.
- `kind`: `call`(기본, 활성 막대 표시), `send`, `return`(점선), `create`, `destroy`.
- `from`과 `to`가 같으면 자기 호출이다.
- `call`에 `"operation"`을 주면 실제 연산과 연결된다. 그 밖에 `"arguments"`, `"return"`, `"iteration"`,
  `"branch"`, `"stereotype"`.
- 라벨에는 `call`, `create`, `destroy`면 이름 뒤에 `()`가 붙는다(StarUML의 표기). `"이륙 명령"` 같은 우리말 문장에
  괄호가 붙는 게 어색하면 `send`로 쓴다. 괄호 안에는 `arguments`가 나오지 않는다.
- 객체의 `"stereotype"`을 빼면 클래스의 스테레오타입을 따른다. 되읽기에서도 클래스와 같으면 나오지 않는다.
- `fragments`의 `from`, `to`는 1부터 세는 메시지 번호다. 칸이 하나면 `operands` 대신 `"guard"`만 쓴다.
  종류는 `alt`, `opt`, `loop`, `par`, `break` 등 12가지다. 묶음끼리는 한쪽이 다른 쪽 안에 완전히 들어가야 한다.

### 활성 막대 길이: until

`call`, `create`, `destroy` 메시지는 받는 쪽 생명선에 활성 막대(그 호출을 실행하는 구간)를 그린다. 기본은 짧은
막대라서, 그 호출 안에서 다른 객체를 부르면 막대가 먼저 끝나 호출의 포함 관계가 보이지 않는다. 이때 메시지에
`"until": N`을 주면 막대가 N번 메시지까지 이어진다. N은 `fragments`와 같은 기준(1부터 세는 메시지 번호)이다.

```json
"messages": [
  {"from": "ui", "to": "svc", "name": "lend", "until": 3},
  {"from": "svc", "to": "repo", "name": "save"},
  {"from": "repo", "to": "svc", "name": "", "kind": "return"}
]
```

- **언제 쓰나:** 받은 쪽이 그 호출을 처리하는 동안 다른 메시지를 보내거나 받을 때. 보통 그 처리의 마지막
  메시지(돌아오는 `return`이나 마지막으로 내보내는 호출)의 번호를 준다. 안에서 아무것도 하지 않는 호출에는 쓰지 않는다.
- **구간은 편집을 쓰는 쪽이 정한다.** StarUML에는 "몇 번 메시지까지"라는 정보가 없고, 사람이 막대 끝을 끌어서
  눈대중으로 맞춘다. 도구는 그 번호를 막대 높이로 바꿀 뿐, 어디까지가 맞는 구간인지는 판단하지 않는다.
- 같은 생명선에서 다른 막대 안에서 시작하는 막대(자기 호출, 콜백, 안쪽 호출)는 StarUML처럼 7픽셀 오른쪽에
  어긋나게 그린다. 화살표는 막대의 변에서 나가고 막대의 변에 닿는다. 바깥 막대는 안쪽 막대를 다 덮도록 늘어난다.
- 거부하는 경우: `until`이 자기 번호보다 작거나 메시지 수보다 클 때, 활성 막대가 없는 메시지(`send`, `return`)에
  줄 때, 같은 생명선의 두 막대가 엇갈릴 때(안쪽 막대의 `until`이 바깥 막대의 `until`보다 클 때).
- 되읽기(`sequences`)는 그려진 막대 높이를 `until`로 돌려준다. 막대 끝보다 위에서 시작하는 마지막 메시지의 번호다.
  그래서 사람이 StarUML에서 눈대중으로 늘린 막대도 `until`로 읽히고, 다시 만들어도 길이가 유지된다. 메시지 사이
  어중간한 곳에서 끝나던 막대는 그 위 메시지 기준으로 맞춰지므로 몇 픽셀 달라질 수 있다.

기존 시퀀스를 고치려면 먼저 되읽는다.

```
python staruml5_edit.py sequences 모델.uml
```

같은 형식의 JSON이 나온다. 그 출력의 `"set"` 값을 `delete`하고 손본 내용으로 `sequence`를 다시 만든다.
이때 사람이 손으로 옮긴 위치와 글상자는 사라진다. `not_read`의 `messages`, `fragments`는 되읽지 못한 메시지와
묶음의 수, `other_views`는 글상자나 메모의 수다. 나머지 키는 액티비티 절의 표와 같다. 0이 아닌 것이 있으면
사용자에게 먼저 알린다. 글상자와 메모는 만들지도 되읽지도 않는다. 조건은 묶음 칸의 `guard`로 쓴다.

## 역할 기반 시퀀스: sequence_role

`sequence`와 칸이 모두 같다. 객체 대신 분류자 역할(`UMLClassifierRole`), 자극 대신 메시지(`UMLMessage`)로
만들고, 상자 이름은 굵은 `/역할 : 클래스`다. 패키지 아래에 `Collaboration`과 `Interaction`을 만들어 넣는다.
`"name"`은 역할 이름이다. 되읽기는 `sequences`가 함께 하고, 역할 기반이면 `"roles": true`가 붙는다.

## 협력 다이어그램: collaboration, collaboration_role

객체(또는 역할) 상자, 그 사이의 연결선, 연결선 옆의 번호 붙은 메시지 화살을 만든다. 시퀀스와 같은
`objects`, `messages`를 받는다. 시퀀스를 협력으로 바꾸려면 같은 목록을 그대로 쓰면 된다.

```json
{"op": "collaboration", "in": "Library", "name": "대출 협력",
 "objects": [{"as": "m", "class": "Library::Member", "name": "kim"},
             {"as": "s", "class": "Library::LoanService"},
             {"as": "c", "class": "Library::Catalog"}],
 "messages": [
   {"from": "m", "to": "s", "name": "lend", "arguments": "kim, title"},
   {"from": "s", "to": "c", "name": "find"},
   {"from": "c", "to": "s", "name": "book", "kind": "return"},
   {"from": "s", "to": "s", "name": "record"},
   {"from": "s", "to": "m", "name": "true", "kind": "return"}],
 "links": [{"from": "m", "to": "c"}]}
```

- 메시지가 오가는 두 객체 사이에는 연결선(객체 기반은 `UMLLink`, 역할 기반은 `UMLAssociationRole`)이 저절로
  하나 생긴다. 메시지 없이 이어만 두려면 `links`에 적는다.
- 객체는 타원 위에 `objects` 순서대로 놓인다(첫 객체가 왼쪽, 시계 방향). 연결선끼리 엇갈리면 순서를 바꿔 본다.
- 한 연결선에서 같은 방향의 메시지는 선의 한쪽에 나란히, 반대 방향은 반대쪽에 놓인다. 자기 호출은 상자 오른쪽의
  고리에 붙는다.
- 메시지의 `kind`, `operation`, `arguments`, `return`, `iteration`, `branch`, `stereotype`와 객체의
  `stereotype`은 시퀀스와 같다. 묶음 상자(`fragments`)는 없으니, 시퀀스에서 옮길 때 조건은 메시지의
  `branch`(`[조건]`으로 나온다)로 적는다.
- 역할 기반(`collaboration_role`)은 이름이 굵은 `/역할 : 클래스`로 나온다.

되읽기는 `python staruml5_edit.py collaborations 모델.uml`이다. 편집과 같은 형식이고 `"op"`가 붙어 나온다. 고칠 때는
`"set"`을 `delete`하고 같은 `"in"`, 손본 내용으로 다시 만든다. `not_read`는 액티비티 절의 표와 같다.

## 상태 다이어그램: statechart

상태, 의사 상태, 전이를 모델과 그림에 함께 만든다. `create`로 먼저 만들 것이 없다.

```json
{"op": "statechart", "in": "Library", "name": "대출 상태",
 "states": [
   {"as": "s0", "kind": "initial"},
   {"as": "shelf", "name": "OnShelf"},
   {"as": "loan", "name": "OnLoan", "entry": "recordDueDate", "exit": "clearDueDate"},
   {"as": "late", "name": "Overdue", "do": "sendReminder"},
   {"as": "end", "kind": "final"}],
 "transitions": [
   {"from": "s0", "to": "shelf"},
   {"from": "shelf", "to": "loan", "trigger": "lend", "trigger_kind": "call", "guard": "member ok"},
   {"from": "loan", "to": "late", "trigger": "after 14 days", "trigger_kind": "time"},
   {"from": "late", "to": "shelf", "trigger": "giveBack", "effect": "chargeFee"},
   {"from": "late", "to": "late", "trigger": "after 7 days", "trigger_kind": "time"},
   {"from": "late", "to": "end"}]}
```

| `kind` | 뜻 |
|---|---|
| `state`(기본) | 상태. `name`이 꼭 있다. `entry`, `do`, `exit`에 동작 이름(여럿이면 목록)을 줄 수 있다 |
| `initial`, `final` | 시작, 끝 |
| `choice`, `junction` | 조건 분기, 합류 |
| `shallow_history`, `deep_history` | 이력(H, H*) |
| `fork`, `join` | 동시 진행 막대 |

- 전이의 `trigger`(사건), `guard`(조건), `effect`(동작)는 모두 없어도 된다. `trigger`와 `effect`는 목록도 된다.
  라벨은 StarUML처럼 `사건 [ 조건 ] / 동작`으로 나온다.
- `trigger_kind`는 `signal`(기본), `call`, `time`, `change`다.
- `from`과 `to`가 같으면 자기 전이다. 상자 오른쪽의 고리로 그린다.
- 흐름은 위에서 아래로 놓이고, 되돌아가는 전이는 옆으로 돌아간다. 놓는 방식은 액티비티와 같다.
- `"in"`이 패키지나 클래스면 그 아래에 `UMLStateMachine`을 만들고, 상태 기계를 가리키면 그 안에 다이어그램만 더한다.
- 합성 상태(상태 안의 상태)와 동시 영역은 만들지 않는다.

되읽기는 `python staruml5_edit.py statecharts 모델.uml`이다. 함께 나오는 `"delete"`(그림에만 있던 상태와 전이까지
지운다)를 첫 편집으로 쓰고, 손본 내용을 같은 `"in"`으로 다시 만든다. `not_read`는 액티비티 절의 표와 같다.

## 컴포넌트와 배치 다이어그램: component_diagram, deployment_diagram

`class_diagram`과 칸(`elements` 또는 `rows`, `relations`, `members`, `hide_empty`)이 같다. 요소와 관계를 `create`로
먼저 만들고 가리킨다.

```json
{"edits": [
  {"op": "create", "as": "core", "type": "UMLComponent", "in": "Library", "name": "LoanCore"},
  {"op": "create", "as": "iLoan", "type": "UMLInterface", "in": "Library", "name": "ILoan"},
  {"op": "create", "as": "kiosk", "type": "UMLComponent", "in": "Library", "name": "Kiosk"},
  {"op": "create", "type": "UMLRealization", "in": "Library", "refs": {"Client": "@core", "Supplier": "@iLoan"}},
  {"op": "create", "type": "UMLDependency", "in": "Library", "refs": {"Client": "@kiosk", "Supplier": "@iLoan"}},
  {"op": "component_diagram", "in": "Library", "name": "구성 요소", "elements": ["@kiosk", "@core", "@iLoan"]},

  {"op": "create", "as": "srv", "type": "UMLNode", "in": "Library", "name": "LibraryServer"},
  {"op": "create", "as": "main", "type": "UMLNodeInstance", "in": "Library", "name": "main",
   "refs": {"Classifier": "@srv"}},
  {"op": "create", "type": "UMLDependency", "in": "Library", "name": "deploy",
   "refs": {"Client": "@core", "Supplier": "@srv"}},
  {"op": "deployment_diagram", "in": "Library", "name": "배치", "elements": ["@srv", "@main", "@core"]}
]}
```

- 컴포넌트 다이어그램에는 컴포넌트(`UMLComponent`), 컴포넌트 인스턴스, 인터페이스, 클래스, 패키지를 넣는다.
  배치 다이어그램에는 여기에 노드(`UMLNode`)와 노드 인스턴스(`UMLNodeInstance`)를 더 넣을 수 있다.
- 두 다이어그램에서 인터페이스는 동그라미로 그린다. 실체화는 막대 사탕 모양, 의존은 소켓 모양으로 붙는다.
  자동 배치는 인터페이스를 이어진 상자들보다 아래 줄에 둔다. 이름이 동그라미 밑에 붙어서, 아래에서 들어오는
  선은 이름을 가로지르기 때문이다. `rows`로 직접 놓을 때도 인터페이스를 아래 줄에 둔다.
- `rows`의 줄마다 상자 수가 달라도 된다. 빈 칸은 둘 수 없고, 줄 안에서는 왼쪽부터 붙여 놓는다.
- 인스턴스는 `"refs": {"Classifier": ...}`로 종류를 걸면 `이름:종류`로 밑줄과 함께 나온다.
- 노드 사이의 통신은 `UMLAssociation`, 노드에 올리는 것은 `UMLDependency`(이름 `deploy` 등)로 만든다. 사용자가
  노드만 말했으면 통신선은 지어내지 않는다. 그리는 편이 자연스러우면 만들고 마무리에서 알린다.
- 고칠 때는 다이어그램을 guid로 `delete`하고 다시 만든다. 되읽기 명령은 없다. 읽기 결과의 다이어그램 줄에 그려진
  요소가 나온다.
- 아티팩트(`UMLArtifact`)는 그리지 않는다.

## 복합 구조 다이어그램: composite_structure

클래스 하나의 안쪽(부품, 포트, 연결자)을 그린다. 부품은 그 클래스의 속성, 포트는 `UMLPort`, 연결자는
`UMLConnector`로 먼저 만든다.

```json
{"edits": [
  {"op": "create", "as": "desk", "type": "UMLClass", "in": "Library", "name": "LoanCounter"},
  {"op": "create", "as": "pc", "type": "UMLAttribute", "in": "@desk", "name": "catalog",
   "refs": {"Type_": "Library::Catalog"}},
  {"op": "create", "as": "pn", "type": "UMLAttribute", "in": "@desk", "name": "notifier",
   "attrs": {"Multiplicity": "2"}, "refs": {"Type_": "Library::Notifier"}},
  {"op": "create", "as": "door", "type": "UMLPort", "in": "@desk", "name": "desk"},
  {"op": "create", "as": "k", "type": "UMLConnector", "in": "@desk", "name": "overdue"},
  {"op": "create", "type": "UMLConnectorEnd", "in": "@k", "refs": {"Role": "@pc"}},
  {"op": "create", "type": "UMLConnectorEnd", "in": "@k", "refs": {"Role": "@pn"}},
  {"op": "composite_structure", "in": "Library", "name": "대출 창구 내부", "class": "@desk"}
]}
```

- `parts`를 빼면 종류(`Type_`)가 걸린 속성을 모두 부품으로 그린다. 종류 없는 속성은 빼고 `알림:`을 낸다.
  일부만 그리려면 `"parts": ["@pc"]`. 포트도 같다(`"ports"`).
- 부품은 `이름: 종류[다중성]`으로 나온다. 포트는 클래스 테두리의 왼쪽과 오른쪽에 번갈아 놓인다.
- 포트에 종류를 걸려면 `"refs": {"Type_": 인터페이스나 클래스}`. 그림에는 포트 이름만 나온다.
- 연결자의 끝(`UMLConnectorEnd`)의 `Role`은 부품(속성)이나 포트다. 양 끝이 그려진 연결자는 모두 그린다.
- StarUML이 이 종류의 좌표를 알려 주지 않아 캡처는 창 전체를 찍고, 겹침 검사는 하지 않는다. PNG를 직접 본다.
- 되읽기 명령은 없다. 고칠 때는 다이어그램을 guid로 `delete`하고 다시 만든다.

