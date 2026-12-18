# staruml5

구세대 **StarUML 5.0**의 프로젝트 파일(`.uml`)을 LLM이 읽고 쓰게 해 주는 Claude Code 스킬이다.

StarUML 5.0은 2006년에 나온 오픈소스 UML 도구이고, 지금도 이 버전의 `.uml` 파일로 설계 문서를 관리하는 곳이
있다. 그런데 이 파일은 내부 구조가 알려져 있지 않아서, PlantUML이나 Mermaid처럼 LLM에게 맡기기가 어려웠다.
이 스킬은 그 구조를 도구가 대신 다룬다.

- **LLM은 내용만 쓴다.** "어떤 클래스가 있고, 누가 누구에게 무슨 메시지를 보내는가"를 짧은 JSON(편집 파일)으로
  쓰면 도구가 StarUML의 `.uml` 파일(XML)로 바꿔 쓴다. ID, 양방향 참조, 좌표는 도구가 맞춘다.
- **다이어그램의 배치까지 파일에 쓴다.** 이미지를 만드는 것이 아니다. 상자와 선의 위치를 StarUML의 형식 그대로
  `.uml` 파일에 써 넣으므로, StarUML에서 열면 다이어그램이 이미 그려져 있다. StarUML 5.0의 다이어그램 11종(클래스, 유스케이스, 시퀀스,
  협력, 역할 기반 시퀀스와 협력, 액티비티, 상태, 컴포넌트, 배치, 복합 구조)을 모두 만든다.
- **StarUML이 그린 그림으로 확인한다.** StarUML을 최소화해 띄워 다이어그램을 PNG로 뽑고, 라벨과 상자와 선의
  겹침을 StarUML이 계산한 실제 좌표로 검사한다.
- **원본은 고치지 않는다.** 결과는 항상 새 파일이고, 쓴 뒤 형식 검사를 통과해야 남는다.
- **패키지 구조를 정해 두지 않는다.** 파일에 이미 있는 구조를 따르고, 새 프로젝트는 사용자가 원하는 구조로 만든다.
- 읽기와 쓰기는 Python 3 기본 라이브러리만 쓴다. StarUML이 없어도, 인터넷이 없어도 된다.

현행 StarUML(2.0 이후, `.mdj` 파일)과는 파일 형식이 다르다. 이 스킬은 5.0의 `.uml`만 다룬다.

## 예시

`skills/staruml5/assets/samples/library.edits.json`(편집 파일)을 빈 프로젝트에 적용하면 `library.uml`이 된다.
아래 그림은 그 파일을 StarUML 5.0.2.1570이 그린 것이다.

| 클래스 다이어그램 | 시퀀스 다이어그램 |
|---|---|
| ![클래스 다이어그램](docs/images/class-diagram.png) | ![시퀀스 다이어그램](docs/images/sequence-diagram.png) |

| 유스케이스 다이어그램 | 액티비티 다이어그램 |
|---|---|
| ![유스케이스 다이어그램](docs/images/usecase-diagram.png) | ![액티비티 다이어그램](docs/images/activity-diagram.png) |

| 상태 다이어그램 | 컴포넌트 다이어그램 |
|---|---|
| ![상태 다이어그램](docs/images/statechart-diagram.png) | ![컴포넌트 다이어그램](docs/images/component-diagram.png) |

| 배치 다이어그램 | 복합 구조 다이어그램 |
|---|---|
| ![배치 다이어그램](docs/images/deployment-diagram.png) | ![복합 구조 다이어그램](docs/images/composite-structure-diagram.png) |

| 협력 다이어그램 | 역할 기반 협력 다이어그램 |
|---|---|
| ![협력 다이어그램](docs/images/collaboration-diagram.png) | ![역할 기반 협력 다이어그램](docs/images/collaboration-role-diagram.png) |

| 역할 기반 시퀀스 다이어그램 |
|---|
| ![역할 기반 시퀀스 다이어그램](docs/images/sequence-role-diagram.png) |

편집 파일의 모양은 이렇다.

```json
{"edits": [
  {"op": "create", "as": "svc", "type": "UMLClass", "in": "Library", "name": "LoanService"},
  {"op": "create", "type": "UMLAttribute", "in": "@svc", "name": "maxLoans",
   "attrs": {"TypeExpression": "int", "Visibility": "vkPrivate", "InitialValue": "5"}},
  {"op": "create", "type": "UMLDependency", "in": "Library",
   "refs": {"Client": "@svc", "Supplier": "Library::Catalog"}},
  {"op": "class_diagram", "in": "Library", "name": "대출 처리",
   "elements": ["@svc", "Library::Catalog", "Library::Book"]}
]}
```

## 설치

### 1. 마켓플레이스로 설치 (GitHub에 접근할 수 있는 PC)

```text
/plugin marketplace add Peace-Min/staruml5
/plugin install staruml5@staruml5
/reload-plugins
```

설치 뒤에는 "이 uml 파일에 클래스 다이어그램 만들어줘"처럼 요청하면 모델이 스킬을 스스로 쓴다.

### 2. 폐쇄망 PC (GitHub에 접근할 수 없음)

이 저장소 폴더를 통째로 반입한 뒤 둘 중 하나를 쓴다.

- **로컬 마켓플레이스로 등록**: 반입한 폴더 경로를 그대로 준다.

  ```text
  /plugin marketplace add C:\tools\staruml5
  /plugin install staruml5@staruml5
  /reload-plugins
  ```

- **플러그인 설치 없이 사용**: 반입한 폴더에서 Claude Code를 시작하면 `.claude/skills/`의 진입점으로
  `/staruml5`가 바로 보인다. 다른 프로젝트에서 쓰려면 `skills/staruml5` 폴더를 그 프로젝트의
  `.claude/skills/` 아래에 복사한다.

### 3. Claude Code 없이 도구만 사용

```powershell
python skills\staruml5\scripts\staruml5_reader.py 모델.uml -o 모델.md
```

```powershell
python skills\staruml5\scripts\staruml5_edit.py apply 모델.uml 편집.json -o 결과.uml
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File skills\staruml5\scripts\capture_diagrams.ps1 결과.uml -OutDir out\shots -Check
```

## 요구 사항

- **읽기와 쓰기**: Python 3. 3.12에서 확인했다. 추가 패키지는 없다.
- **캡처와 겹침 검사**: Windows, Windows PowerShell 5.1, StarUML 5.0. 5.0.2.1570에서 확인했다.
  StarUML이 없는 PC에서는 이 단계만 못 한다.

## 확인된 범위

- **읽고 그대로 다시 쓰면 원본과 바이트 단위로 같다.** StarUML이 저장한 실제 파일들로 확인했다.
- **도구가 쓴 파일이 StarUML 5.0.2.1570에서 열리고 그림으로 그려진다.** 11종 모두, 그리고 빈 프로젝트에서 시작한
  파일로 확인했다. 위 예시 파일의 그림 11장이 그 결과다.
- **상자의 크기 계산이 StarUML이 잰 값과 같다.** 테스트에 실측값이 들어 있다.

## 알아 둘 한계

- **복합 구조 다이어그램은 겹침 검사를 못 한다.** StarUML이 이 종류의 좌표를 COM으로 알려 주지 않아서 캡처는
  StarUML 창 전체를 찍는다. 그림은 직접 본다.
- 상태 다이어그램의 합성 상태와 동시 영역, 컴포넌트 다이어그램의 아티팩트는 그리지 않는다.
- 협력 다이어그램은 객체를 타원 위에 놓는다. 객체가 많으면 연결선이 엇갈릴 수 있다.
- **기존 다이어그램은 부분 수정이 안 된다.** 지우고 다시 만든다. 사람이 손으로 옮긴 위치, 메모, 글상자는 사라진다.
  설명과 스테레오타입은 남는다. 그 밖에 다시 만들 때 사라지거나 바뀌는 것(그림에 없이 모델에만 남은 객체나 전이,
  다른 그림에도 그려진 요소 등)은 되읽기의 `not_read`에 나오고, 스킬은 진행 전에 이를 알린다.
- **요소를 다른 패키지로 옮길 수 없다.** StarUML에서 사람이 옮긴다.
- **도구의 출력과 오류 문구는 한국어다.**
- **관계가 많은 클래스 다이어그램은 선이 엇갈린다.** 선이 상자를 뚫지는 않게 놓지만 엇갈림은 줄이지 않는다.
- 인터페이스, 열거형, 액터 상자는 내용이 없는 것만 StarUML로 그려 크기를 확인했다. 패키지 상자는 확인하지 않았다.
- 자기 자신과 이어진 관계와 화살표는 그리지 않는다.
- 액티비티의 객체, 신호, 한 갈래 끝 상자는 StarUML이 좌표를 알려 주지 않아 겹침 검사에서 빠진다.
- 유닛 파일(`.unt`)로 쪼갠 프로젝트는 합쳐 읽지 않는다.
- 겹침 검사는 선끼리의 엇갈림, 시퀀스의 묶음 상자와 활성 막대는 보지 않는다. 그림을 직접 봐야 한다.
- 형식 규칙은 StarUML 5.0.1.1560의 소스에서 뽑았고, 5.0.2.1570이 저장한 파일과 어긋남이 없었다.
  다른 5.0.x 빌드는 확인하지 않았다.

## 문서

- [스킬 설명서](skills/staruml5/SKILL.md): 모델이 읽는 본문.
- [편집 형식](skills/staruml5/references/edit-format.md)
- [그림으로 확인하기](skills/staruml5/references/capture.md)
- [출처와 라이선스 고지](NOTICE.md)

## 구성

```text
.claude-plugin/            플러그인과 마켓플레이스 설정
.claude/skills/staruml5/   저장소를 그대로 열었을 때의 진입점
skills/staruml5/
  SKILL.md
  scripts/                 읽기, 쓰기, 검사, 캡처 도구와 형식 규칙표
  references/              편집 형식과 캡처 설명
  assets/samples/          도서 대출 예시 (편집 파일과 결과)
tests/                     단위 테스트와 시험용 파일
tools/                     규칙표를 StarUML 소스에서 뽑는 스크립트, 되쓰기 점검
docs/images/               README의 그림
```

## 검증

```powershell
python tests\test_staruml5_doc.py
```

```powershell
python tests\test_staruml5_reader.py
```

```powershell
python tests\test_staruml5_kinds.py
```

## 라이선스

GPL-2.0-or-later. 형식 규칙표(`staruml5_metamodel.json`)를 GPL로 배포된 StarUML 5.0의 소스에서 뽑았기
때문에 같은 라이선스를 따른다. 자세한 출처는 [NOTICE.md](NOTICE.md)에 있다.
이 저장소는 StarUML 프로젝트와 관계가 없다.
