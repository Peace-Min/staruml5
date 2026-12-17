---
name: staruml5
description: 구세대 StarUML 5.0의 프로젝트 파일(.uml)을 읽고 쓴다. 모델을 Markdown으로 읽고, 클래스와 속성과 연산과 관계를 만들고, 클래스 다이어그램과 시퀀스 다이어그램을 상자와 선의 배치까지 파일에 써 넣고, StarUML로 캡처해 겹침을 검사한다. "StarUML 클래스 다이어그램 만들어줘", "이 .uml 파일 읽어줘", "StarUML 시퀀스 다이어그램 그려줘", "uml 파일에 클래스 추가해줘", "StarUML 다이어그램 캡처해줘", "다이어그램 겹치는지 봐줘" 같은 요청에는 반드시 이 스킬을 쓴다. StarUML 2 이후의 .mdj 파일, PlantUML, Mermaid에는 쓰지 않는다.
---

# StarUML 5.0 파일 읽고 쓰기

네 일은 **무엇을 만들지를 짧은 편집 파일(JSON)로 쓰고 도구를 실행하는 것**이다. `.uml` 파일의 내부 형식, ID,
양방향 참조, 좌표는 도구가 맞춘다.

아래에서 `<스킬경로>`는 이 `SKILL.md`가 있는 폴더다.

## 지켜야 할 원칙

- **`.uml` 파일의 XML을 직접 쓰거나 고치지 않는다.** 요소 하나에도 양쪽 참조와 개수 항목이 따라붙어서
  손으로 쓰면 파일이 깨진다. 전부 `scripts/staruml5_edit.py`로 한다.
- **원본은 고치지 않는다.** 결과는 항상 새 파일로 나온다. 도구가 덮어쓰기를 거부하니 `-o`에 새 이름을 준다.
- **먼저 선언하고, 그림에서는 참조한다.** 클래스, 액터, 관계는 모델에 먼저 만든다. 다이어그램은 그것을
  가리키기만 한다. 이미 있는 클래스는 다시 만들지 않는다.
- **"~ 다이어그램을 만들어 달라"는 요청은 끝까지 한다.** 필요한 클래스와 관계를 모델에 선언하고, 그것을
  참조하는 다이어그램을 `class_diagram`이나 `sequence`로 그린다. 사람이 끌어다 놓도록 남겨 두지 않는다.
- **새 리소스를 어디에 둘지는 네가 정하지 않는다.** 사용자가 위치를 말하지 않았으면, 그 종류의 리소스가
  이미 모여 있는 상위 패키지 바로 아래에 만든다. 하위 패키지를 새로 만들어 분류하지 않는다.
  어디가 그 패키지인지 알 수 없으면 한 번 묻는다.
- **사람과 동시에 같은 파일을 고치지 않는다.** 도구는 읽은 시점의 파일에 변경을 얹는다. 사용자가
  StarUML에서 저장하고 닫은 뒤에 작업한다.

## 순서

1. **읽는다.** 패키지, 클래스, 속성, 연산, 관계, 다이어그램 목록이 Markdown으로 나온다.

   ```
   python "<스킬경로>/scripts/staruml5_reader.py" 모델.uml -o 모델.md
   ```

   `[다이어그램에 없음]` 표시는 모델에만 있고 어느 그림에도 그려지지 않은 요소다.
   파일이 아직 없으면 빈 프로젝트부터 만든다.

   ```
   python "<스킬경로>/scripts/staruml5_edit.py" new 새모델.uml --packages Class,ClassDiagram,SequenceDiagram
   ```

2. **편집 파일을 쓴다.** 형식은 아래 "편집 형식"과 `references/edit-format.md`.

3. **적용한다.** 적용 뒤 형식 검사를 자동으로 하고, 실패하면 결과 파일을 남기지 않고 몇 번째 편집이
   왜 틀렸는지 알려 준다.

   ```
   python "<스킬경로>/scripts/staruml5_edit.py" apply 모델.uml 편집.json -o 결과.uml
   ```

   출력에 `알림:` 줄이 있으면 사용자에게 그대로 전한다(그리지 않은 관계, 모델에 중복된 관계).

4. **그림으로 확인한다.** StarUML 5.0이 설치된 Windows PC에서만 된다. 다이어그램을 만들었으면 반드시 한다.

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" 결과.uml -OutDir shots -NameLike "만든 다이어그램 이름" -Check
   ```

   마지막 줄이 `0 overlap(s)`인지 보고, 그다음 PNG를 열어 직접 본다. 겹침이 나오거나 그림이 어색하면
   편집을 고쳐 새 파일로 다시 쓴 뒤 다시 확인한다. 자세한 것은 `references/capture.md`.
   StarUML이 없는 PC에서는 이 단계를 건너뛰고, 그림은 확인하지 못했다고 사용자에게 말한다.

## 편집 형식

```json
{"edits": [
  {"op": "create", "as": "svc", "type": "UMLClass", "in": "Class", "name": "LoanService"},
  {"op": "create", "type": "UMLAttribute", "in": "@svc", "name": "maxLoans",
   "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate", "InitialValue": "5"}},
  {"op": "create", "as": "lend", "type": "UMLOperation", "in": "@svc", "name": "lend"},
  {"op": "create", "type": "UMLParameter", "in": "@lend", "name": "title", "attrs": {"TypeExpression": "string"}},
  {"op": "create", "type": "UMLDependency", "in": "Class",
   "refs": {"Client": "@svc", "Supplier": "Class::Catalog"}},

  {"op": "class_diagram", "in": "ClassDiagram", "name": "대출 처리",
   "elements": ["@svc", "Class::Catalog", "Class::Book"]},

  {"op": "sequence", "in": "SequenceDiagram", "name": "도서 대출",
   "objects": [{"as": "who", "class": "Class::Librarian"}, {"as": "s", "class": "@svc"}],
   "messages": [
     {"from": "who", "to": "s", "name": "lend", "operation": "@lend"},
     {"from": "s", "to": "s", "name": "대출 한도 확인"},
     {"from": "s", "to": "who", "name": "대출 완료", "kind": "return"}
   ]}
]}
```

- 요소는 `"패키지::클래스"`(이름 경로), `"guid:..."`, `"@별칭"`(같은 파일에서 `"as"`로 붙인 이름)으로 가리킨다.
- `class_diagram`: 그릴 요소만 적는다. 그 사이의 일반화, 실체화, 의존, 연관은 모델에서 찾아 선으로 그린다.
  자리는 자동이고, 직접 정하려면 `elements` 대신 `rows`를 쓴다.
- `sequence`: `objects`는 가로 순서, `messages`는 위에서 아래 순서다. 객체는 반드시 `"class"`로 선언된
  클래스나 액터를 가리킨다. `kind`는 `call`(기본), `send`, `return`, `create`, `destroy`.
  `fragments`로 `alt`, `opt`, `loop` 같은 묶음 상자를 넣는다.
- 모르는 종류는 `python "<스킬경로>/scripts/staruml5_edit.py" types`와 `describe UMLClass`로 본다.
- 전체 설명은 `references/edit-format.md`에 있다.

## 하지 않는 것

- 유스케이스, 액티비티, 상태 다이어그램의 **배치 데이터**(상자와 선의 위치)는 쓰지 않는다. 모델 요소는 `create`로 만들 수 있지만
  StarUML에서 열어 확인한 것은 클래스와 시퀀스 다이어그램뿐이다.
- 기존 다이어그램을 부분 수정하지 않는다. 지우고 다시 만든다. 사람이 손으로 옮긴 위치는 사라지니,
  기존 다이어그램을 고치기 전에 사용자에게 이 점을 말한다. 모델의 클래스와 관계는 지워지지 않는다.
- 자기 자신과 이어진 연관은 클래스 다이어그램에 그리지 않는다.
- 유닛 파일(`.unt`)로 쪼갠 프로젝트는 합쳐 읽지 않는다.
- 관계가 많은 클래스를 한 다이어그램에 다 넣으면 선이 엇갈려 읽기 어렵다. 한 다이어그램에는 한 가지
  주제의 클래스만 넣는다.

## 들어 있는 것

- `scripts/staruml5_reader.py`: `.uml`을 Markdown(또는 `--format mermaid`)으로 읽는다.
- `scripts/staruml5_edit.py`: 편집 명령(`new`, `apply`, `sequences`, `types`, `describe`).
- `scripts/validate_uml.py`: 파일이 StarUML 5.0의 형식 규칙에 맞는지 검사한다.
- `scripts/capture_diagrams.ps1`: StarUML을 띄워 다이어그램을 PNG로 뽑고 겹침을 검사한다.
- `scripts/staruml5_metamodel.json`: StarUML 5.0의 요소 종류 240개와 속성, 참조 규칙.
- `assets/samples/library.edits.json`, `library.uml`: 도서 대출 예시(편집 파일과 그 결과).
- `references/edit-format.md`, `references/capture.md`: 자세한 설명.

Python 3(기본 라이브러리만)이 필요하다. 캡처는 Windows PowerShell 5.1과 StarUML 5.0이 더 필요하다.
