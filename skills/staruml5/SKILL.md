---
name: staruml5
description: 구세대 StarUML 5.0의 프로젝트 파일(.uml, XPD 형식)을 읽고 고치고 다이어그램을 그려 넣는다. Use for reading, editing or drawing diagrams in a legacy StarUML 5.0 .uml file. "StarUML 클래스 다이어그램 만들어줘", "이 StarUML uml 파일 읽어줘", "StarUML 시퀀스 다이어그램 그려줘", "StarUML 유스케이스 다이어그램 만들어줘", "StarUML 액티비티 다이어그램 그려줘", "StarUML 상태 다이어그램 그려줘", "StarUML 컴포넌트 다이어그램이나 배치 다이어그램 만들어줘", "StarUML 협력 다이어그램 그려줘", "StarUML 파일에 클래스 추가해줘", "StarUML 다이어그램 캡처해줘", "StarUML 다이어그램 겹치는지 봐줘", "add a class to this StarUML .uml file", "draw a StarUML sequence diagram", "make a StarUML use case or activity diagram", "draw a StarUML state, component, deployment, composite structure or collaboration diagram", "read this StarUML 5 model" 같은 요청에는 반드시 이 스킬을 쓴다. StarUML 2 이후의 .mdj 파일, Eclipse UML2나 Papyrus의 .uml 파일, PlantUML, Mermaid에는 쓰지 않는다.
---

# StarUML 5.0 파일 읽고 쓰기

네 일은 **무엇을 만들지를 짧은 편집 파일(JSON)로 쓰고 도구를 실행하는 것**이다. `.uml` 파일의 내부 형식(XML), ID,
양방향 참조, 좌표는 도구가 맞춘다.

아래에서 `<스킬경로>`는 이 `SKILL.md`가 있는 폴더다. 예시의 `Library`는 예시 파일의 패키지 이름이다.
실제 경로는 파일마다 다르므로 읽기 결과에서 찾아 쓴다.

## 지켜야 할 원칙

- **`.uml` 파일의 XML을 직접 쓰거나 고치지 않는다.** 요소 하나에도 양쪽 참조와 개수 항목이 따라붙어서
  손으로 쓰면 파일이 깨진다. 전부 `scripts/staruml5_edit.py`로 한다.
- **원본은 고치지 않는다.** 결과는 새 파일로 나온다. 도구는 원본과 같은 경로에 쓰는 것을 거부한다. 형식
  검사에 실패하면 결과 파일을 지우는데, 그 자리가 원본이면 원본을 잃기 때문이다.
- **상자를 가리키는 다이어그램은 모델에 있는 것만 그린다.** 클래스, 유스케이스, 컴포넌트, 배치, 복합 구조
  다이어그램이 그렇다. StarUML의 상자는 모델 요소를 가리켜야 그려지고, 같은 클래스를 여러 그림에 그려도 모델에는
  하나다. 그래서 클래스, 액터, 유스케이스, 컴포넌트, 노드와 관계를 `create`로 먼저 만들고 그림은 그것을 가리킨다.
  이미 있는 것은 다시 만들지 않는다. 시퀀스와 협력의 메시지, 액티비티와 상태의 노드는 그림과 한 몸이라
  해당 편집(`sequence`, `collaboration`, `activity`, `statechart` 등)이 함께 만든다.
- **"다이어그램을 만들어 달라"는 요청은 그림까지 끝낸다.** 필요한 요소와 관계를 모델에 만들고, 아래 표에서 맞는
  편집으로 그림을 만든다. 사용자가 말하지 않은 속성, 연산, 관계는 지어내지 않는다.
  빠진 것이 눈에 띄면(다른 클래스와 이어지지 않은 상자 등) 마무리에서 추가할지 묻는다.
- **사용자의 파일 구조를 따른다.** 패키지를 어떻게 나누는지는 팀마다 다르고, 이 도구로는 만든 요소를 다른
  패키지로 옮길 수 없다. 위치는 아래 "새 요소의 위치"대로 정한다.
- **요청에 없던 것을 모델에 만들었으면 알린다.** 클래스, 패키지, 관계 모두 해당한다.
- **사람과 동시에 같은 파일을 고치지 않는다.** 도구는 읽은 시점의 파일에 변경을 얹는다. 사용자가
  StarUML에서 저장하고 닫은 뒤에 작업한다.

## 새 요소의 위치

이 순서로 정한다.

1. 사용자가 위치를 말했으면 그곳이다.
2. 말하지 않았으면 파일의 기존 관례를 따른다. 같은 종류의 요소가 한 패키지에 모여 있으면 그 패키지에,
   기능별로 나뉘어 있으면 가장 가까운 요소(부모 클래스, 함께 쓰이는 클래스)가 있는 패키지에 둔다.
   다이어그램은 그 파일의 다른 다이어그램이 있는 곳(읽기 결과의 `위치:`에서 마지막 이름을 뺀 경로)에 둔다.
   다이어그램을 종류별 패키지에 나눠 둔 파일에 그 종류의 패키지가 없으면, 가장 가까운 종류(협력은 시퀀스, 복합
   구조와 컴포넌트와 배치는 클래스, 상태는 액티비티)의 패키지에 두고 알린다.
3. 관례가 보이지 않거나 둘로 갈리면 한 번 묻는다.

새 패키지는 사용자가 요청했거나 구조를 맡겼을 때만 만든다.

**파일이 아직 없으면** 빈 프로젝트부터 만든다. 패키지 구조는 사용자가 원하는 대로 한다. 말이 없으면 한 번
묻고, 물을 수 없으면 주제 이름의 패키지 하나에 클래스와 다이어그램을 함께 둔다.

```
python "<스킬경로>/scripts/staruml5_edit.py" new 새모델.uml --title Library --packages Library
```

`--title`은 프로젝트 이름이다. `--packages`는 쉼표로 여러 개를 줄 수 있고, 빼면 패키지 없이 만든다. 클래스는
프로젝트 바로 아래에 둘 수 없어서(StarUML의 규칙) 패키지가 하나는 필요하다. 이렇게 만든 빈 파일을 아래
순서의 "원본"으로 써서 편집을 적용한다. 끝나면 빈 파일은 필요 없으니 사용자에게 결과 파일만 알린다.

## 순서

1. **읽는다.** 패키지, 클래스, 속성, 연산, 관계, 다이어그램 목록이 Markdown으로 나온다.

   ```
   python "<스킬경로>/scripts/staruml5_reader.py" 모델.uml -o 모델.md
   ```

   다이어그램 줄에는 `guid:`가 붙어 있다. `[다이어그램에 없음]` 표시는 모델에만 있고 어느 그림에도 그려지지
   않은 요소다. 맨 위의 "요소 수"는 모델 요소만 센 것이고, 적용 출력의 "요소 N개"는 그림의 상자와 선까지 센
   것이라 서로 다르다.

   만들어 달라는 것이 이미 있는지 여기서 확인한다. 같은 이름의 클래스가 이미 있으면 다시 만들지 않고 그것을
   쓰며, 그렇게 했다고 알린다. 같은 자리에 같은 이름으로 또 만들면 도구가 `알림:`을 낸다.

2. **편집 파일을 쓴다.** 형식은 아래 "편집 형식"과 `references/edit-format.md`.

3. **적용한다.** 적용 뒤 형식 검사를 자동으로 하고, 실패하면 결과 파일을 남기지 않고 몇 번째 편집이
   왜 틀렸는지 알려 준다.

   ```
   python "<스킬경로>/scripts/staruml5_edit.py" apply 모델.uml 편집.json -o 모델_결과.uml
   ```

   결과 파일이 이미 있으면 거부한다. 편집을 고쳐 다시 적용할 때는 새 이름을 쓰거나, 앞서 만든 결과를 버려도
   되면 `--force`를 붙인다.

   출력에 `알림:` 줄이 있으면 빠뜨리지 말고 사용자의 언어로 전한다. 도구의 출력은 한국어다.

4. **그림으로 확인한다.** StarUML 5.0이 설치된 Windows PC에서만 된다. 다이어그램을 만들었으면 한다. 라벨의
   위치와 상자의 크기는 StarUML이 그릴 때 정해져서, 파일만 봐서는 겹침을 알 수 없기 때문이다.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" 모델_결과.uml -OutDir shots -NameLike "만든 다이어그램 이름" -Check
   ```

   `-NameLike`를 빼면 파일의 모든 다이어그램을 검사한다. 사용자가 원래 그린 그림의 겹침도 나오므로 새로 만든 것과
   구분해서 전한다. 마지막 줄이 `0 overlap(s)`인지 보고, 그다음 PNG를 열어 직접 본다. 겹침이 나오거나 그림이 어색하면
   편집을 고쳐 새 파일로 다시 쓴 뒤 다시 확인한다. 자세한 것은 `references/capture.md`.

   - StarUML이 없는 PC에서는 이 단계를 건너뛰고, 그림은 확인하지 못했다고 말한다.
   - 종료 코드 5는 사용자가 StarUML에서 다른 프로젝트를 열어 둔 것이다. 그 창을 닫지 말고, 닫아 달라고
     부탁하거나 확인을 건너뛰었다고 말한다.

5. **마무리한다.** 결과 파일의 이름, 만든 것, 확인한 것과 못 한 것을 알린다. 원본을 결과로 바꿔 끼울지는
   사용자가 정한다. 사용자가 같은 이름을 원하면 결과를 확인한 뒤 원본 자리에 복사한다.

## 다이어그램 종류와 편집

StarUML 5.0의 다이어그램 11종을 모두 만든다.

| 다이어그램 | 편집 | 먼저 만들 것 |
|---|---|---|
| 클래스 | `class_diagram` | 클래스, 인터페이스, 관계 |
| 유스케이스 | `usecase_diagram` | 액터, 유스케이스, 관계 |
| 컴포넌트 | `component_diagram` | 컴포넌트, 인터페이스, 의존과 실체화 |
| 배치 | `deployment_diagram` | 노드(와 그 위에 놓을 컴포넌트), 연관과 의존 |
| 복합 구조 | `composite_structure` | 클래스와 그 속성(부품), 포트, 연결자 |
| 시퀀스 | `sequence`, 역할 기반은 `sequence_role` | 참여할 클래스나 액터(있으면) |
| 협력 | `collaboration`, 역할 기반은 `collaboration_role` | 참여할 클래스나 액터(있으면) |
| 액티비티 | `activity` | 없음(노드와 화살표를 함께 적는다) |
| 상태 | `statechart` | 없음(상태와 전이를 함께 적는다) |

- 사용자가 "협력 다이어그램", "커뮤니케이션 다이어그램"이라고 하면 `collaboration`이다. "역할"을 말하지 않으면
  객체 기반(`sequence`, `collaboration`)을 쓴다. 역할 기반은 이름이 `/역할 : 클래스`로 굵게 나온다.
- 각 편집의 칸은 `references/edit-format.md`에 있다.

## 편집 형식

```json
{"edits": [
  {"op": "create", "as": "svc", "type": "UMLClass", "in": "Library", "name": "LoanService"},
  {"op": "create", "type": "UMLAttribute", "in": "@svc", "name": "maxLoans",
   "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate", "InitialValue": "5"}},
  {"op": "create", "as": "lend", "type": "UMLOperation", "in": "@svc", "name": "lend"},
  {"op": "create", "type": "UMLParameter", "in": "@lend", "name": "title", "attrs": {"TypeExpression": "string"}},
  {"op": "create", "type": "UMLDependency", "in": "Library",
   "refs": {"Client": "@svc", "Supplier": "Library::Catalog"}},

  {"op": "class_diagram", "in": "Library", "name": "대출 처리",
   "elements": ["@svc", "Library::Catalog", "Library::Book"]},

  {"op": "sequence", "in": "Library", "name": "도서 대출",
   "objects": [{"as": "who", "class": "Library::Librarian"}, {"as": "s", "class": "@svc"},
               {"as": "mail", "name": "메일 서버"}],
   "messages": [
     {"from": "who", "to": "s", "name": "lend", "operation": "@lend"},
     {"from": "s", "to": "s", "name": "대출 한도 확인"},
     {"from": "s", "to": "mail", "name": "반납일 안내", "kind": "send"},
     {"from": "s", "to": "who", "name": "대출 완료", "kind": "return"}
   ]}
]}
```

- 요소는 `"패키지::클래스"`(이름 경로), `"guid:..."`, `"@별칭"`(같은 파일에서 `"as"`로 붙인 이름)으로 가리킨다.
- `class_diagram`: 그릴 요소만 적는다. 그 사이의 일반화, 실체화, 의존, 연관은 모델에서 찾아 선으로 그린다.
  자리는 자동이고, 직접 정하려면 `elements` 대신 `rows`를 쓴다. 선끼리 엇갈리는 것은 줄여 주지 않는다.
  관계가 촘촘한 클래스가 많으면 주제별로 나누는 것을 제안하고, 사용자가 전체 그림을 원하면 그대로 그려
  캡처로 확인한다.
- `sequence`: `objects`는 가로 순서, `messages`는 위에서 아래 순서다. `kind`는 `call`(기본), `send`,
  `return`, `create`, `destroy`. `fragments`로 `alt`, `opt`, `loop` 같은 묶음 상자를 넣는다.
- **시퀀스의 객체**: 모델에 그 클래스나 액터가 있으면 `"class"`로 연결한다. 연결해 두면 클래스 이름이 바뀔 때
  그림도 따라 바뀌고 메시지를 연산에 걸 수 있다. 모델에 없는 참여자(외부 시스템, 아직 설계하지 않은 것)는
  사용자가 모델에 넣기를 원하면 `create`로 먼저 만들고, 그림에만 필요하면 `"name"`만 준다. 어느 쪽인지
  모르겠으면 이름만 쓰고 그렇게 했다고 알린다.
- 나머지 종류는 아래 예시와 `references/edit-format.md`의 해당 절을 본다.
- 모르는 종류는 `python "<스킬경로>/scripts/staruml5_edit.py" types`와 `describe UMLClass`로 본다.
- 전체 설명은 `references/edit-format.md`에 있다.

유스케이스 다이어그램은 액터, 유스케이스, 관계를 만든 뒤 가리킨다. 액티비티 다이어그램은 노드와 화살표를 한 번에
적는다.

```json
{"edits": [
  {"op": "create", "as": "who", "type": "UMLActor", "in": "Library", "name": "Clerk"},
  {"op": "create", "as": "lend", "type": "UMLUseCase", "in": "Library", "name": "도서 대출"},
  {"op": "create", "as": "check", "type": "UMLUseCase", "in": "Library", "name": "회원 확인"},
  {"op": "create", "as": "a", "type": "UMLAssociation", "in": "Library"},
  {"op": "create", "type": "UMLAssociationEnd", "in": "@a", "refs": {"Participant": "@who"}},
  {"op": "create", "type": "UMLAssociationEnd", "in": "@a", "refs": {"Participant": "@lend"}},
  {"op": "create", "type": "UMLInclude", "in": "Library", "refs": {"Base": "@lend", "Addition": "@check"}},
  {"op": "usecase_diagram", "in": "Library", "name": "대출 업무", "boundary": "도서관 시스템",
   "elements": ["@who", "@lend", "@check"]},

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
     {"from": "ok", "to": "save", "guard": "대출 가능"}, {"from": "ok", "to": "end", "guard": "연체 중"},
     {"from": "save", "to": "end"}]}
]}
```

상태 다이어그램과 협력 다이어그램은 이렇게 적는다. 협력은 시퀀스와 같은 `objects`, `messages`를 받는다.

```json
{"edits": [
  {"op": "statechart", "in": "Library", "name": "대출 상태",
   "states": [
     {"as": "s0", "kind": "initial"},
     {"as": "shelf", "name": "OnShelf"},
     {"as": "loan", "name": "OnLoan", "entry": "recordDueDate"},
     {"as": "end", "kind": "final"}],
   "transitions": [
     {"from": "s0", "to": "shelf"},
     {"from": "shelf", "to": "loan", "trigger": "lend", "guard": "member ok"},
     {"from": "loan", "to": "shelf", "trigger": "giveBack"},
     {"from": "loan", "to": "end", "trigger": "after 90 days", "trigger_kind": "time"}]},

  {"op": "collaboration", "in": "Library", "name": "대출 협력",
   "objects": [{"as": "m", "class": "Library::Member", "name": "kim"}, {"as": "s", "class": "Library::LoanService"}],
   "messages": [{"from": "m", "to": "s", "name": "lend"}, {"from": "s", "to": "m", "name": "true", "kind": "return"}]}
]}
```

## 이미 있는 것을 고칠 때

- **다이어그램은 부분 수정이 안 된다.** 지우고 다시 만든다. 다시 만들면 사람이 손으로 옮긴 위치, 사선으로
  그은 선, 클래스를 패키지 상자 안에 넣은 배치, 기본 다이어그램 표시가 사라진다. 사람이 그린 다이어그램을
  고치기 전에는 이 점을 말하고 진행할지 묻는다. 모델의 클래스와 관계는 지워지지 않는다.
- **다이어그램을 지울 때는 guid로 가리킨다.** 읽기 결과의 다이어그램 줄에 있다. 시퀀스와 협력은 그 줄의
  "지울 때는 guid:..." 값(`sequences`, `collaborations` 명령의 `"set"`과 같다)을 쓴다. 그림만이 아니라 객체와
  메시지까지 든 묶음을 지워야 하기 때문이다. 패키지와 이름이 같은 다이어그램이 흔해서, 그런 이름 경로로 지우면 도구가 거부하고
  guid를 알려 준다.
- **되읽기 명령으로 지금 그림을 편집 형식으로 받는다.** `sequences`, `collaborations`, `usecases`, `activities`,
  `statecharts`가 있다. `"delete"`가 함께 나오면 그것을 편집에 넣고(시퀀스와 협력은 `"set"`을 `delete`의
  `target`으로 쓴다), 나머지를 손봐서 같은 편집으로 다시 만든다. `"in"`은 나온 값을 그대로 쓴다(액티비티와 상태는
  패키지가 아니라 노드를 담은 그래프나 상태 기계의 guid가 나온다). 클래스, 컴포넌트, 배치, 복합 구조는 되읽기
  명령이 없다. 읽기 결과의 다이어그램 줄에 그려진 요소가 나오므로 그것으로 `elements`를 다시 적는다.
- **다이어그램을 지우면 그림만 사라진다.** 모델의 요소는 남는다(액티비티와 상태는 `"with_contents": true`를 주면
  그 그림에만 있던 노드, 화살표, 구획까지 지운다). 그 그림에만 그려져 있던 요소는 어느
  그림에도 없게 되므로, 지운 뒤 다시 읽어 `[다이어그램에 없음]`이 새로 붙은 것을 사용자에게 알린다.
- **모델 요소를 `delete`하면 그 요소에 걸린 관계와 그 요소를 그린 상자도 함께 지워진다.** 그때 출력에
  `함께 지움` 줄이 나온다. 사용자에게 전한다. 다이어그램을 지울 때는 이 줄이 나오지 않는다.
- **클래스의 속성이나 연산을 바꿨으면 그 클래스가 그려진 그림을 확인한다.** 칸을 숨긴 채 그려진 상자는 새
  속성을 보여 주지 않는다. 그때는 도구가 `알림:`을 낸다. `알림:`이 없으면 칸이 숨겨져 있지 않다는 뜻이고,
  상자의 크기는 StarUML이 열 때 내용에 맞게 넓힌다.
- **이름은 `set`으로 바꾼다.** `{"op": "set", "target": "Library::Book", "attrs": {"Name": "새 이름"}}`. 그 요소를
  가리키는 그림에도 새 이름이 나온다.
- **요소를 다른 패키지로 옮길 수 없다.** 옮겨야 하면 StarUML에서 사람이 옮긴다.

## 하지 않는 것

- 복합 구조 다이어그램은 겹침 검사를 못 한다. StarUML이 이 종류의 좌표를 알려 주지 않아 창 전체를 캡처한다.
  PNG를 직접 보고 확인했다고 말한다.
- 상태 다이어그램의 합성 상태(상태 안의 상태)와 동시 영역, 컴포넌트 다이어그램의 아티팩트는 그리지 않는다.
- 자기 자신과 이어진 관계는 그리지 않는다. 클래스와 유스케이스에서는 `알림:`이 나오고, 액티비티에서는 거부한다.
- 유닛 파일(`.unt`)로 쪼갠 프로젝트는 합쳐 읽지 않는다.
- 글상자와 메모는 만들지 않는다.

## 들어 있는 것

- `scripts/staruml5_reader.py`: `.uml`을 Markdown(또는 `--format mermaid`)으로 읽는다.
- `scripts/staruml5_edit.py`: 편집 명령(`new`, `apply`, `sequences`, `collaborations`, `usecases`, `activities`,
  `statecharts`, `types`, `describe`).
- `scripts/validate_uml.py`: 파일이 StarUML 5.0의 형식 규칙에 맞는지 검사한다. `apply`가 자동으로 돌리므로
  따로 돌릴 일은 드물다. 출력의 `note:` 줄은 규칙표의 선언과 실제 파일이 다른 곳의 집계이고 오류가 아니다.
- `scripts/capture_diagrams.ps1`: StarUML을 띄워 다이어그램을 PNG로 뽑고 겹침을 검사한다.
- `scripts/staruml5_metamodel.json`: StarUML 5.0의 요소 종류 240개와 속성, 참조 규칙.
- `assets/samples/library.edits.json`, `library.uml`: 11종의 다이어그램이 모두 든 도서 대출 예시(편집 파일과 그 결과).
- `references/edit-format.md`, `references/capture.md`: 자세한 설명.

Python 3(기본 라이브러리만)이 필요하다. 캡처는 Windows PowerShell 5.1과 StarUML 5.0이 더 필요하다.
Windows 콘솔에서 한글이 깨지면 `python -X utf8`로 실행한다.
