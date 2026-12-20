# 그림으로 확인하기: capture_diagrams.ps1

StarUML 5.0이 직접 그린 다이어그램을 PNG로 뽑는다. 자체 렌더러가 아니라 StarUML의 그리기 코드가 그린
결과라서, 라벨 겹침이나 간격 깨짐을 실제 화면과 같은 모습으로 검토할 수 있다.

드라이버는 `scripts/capture_diagrams.ps1` 하나다. StarUML을 COM 자동화로 최소화해서 띄우고, 프로젝트를 열고,
다이어그램마다 `ExportDiagramAsBitmap`을 호출한 뒤 PNG로 바꾼다. 프로젝트는 저장하지 않는다.

아래에서 `<스킬경로>`는 `SKILL.md`가 있는 폴더다. 이 저장소의 최상위 폴더에서 실행한다면
`skills\staruml5`다.

## 준비물

- Windows, Windows PowerShell 5.1(기본 설치분).
- StarUML 5.0. 공식 설치 파일은 SourceForge의 staruml 프로젝트에 있는 `staruml-5.0-with-cm.exe`다.
  설치하면 `C:\Program Files (x86)\StarUML\StarUML.exe`(파일 버전 5.0.2.1570)가 생기고
  COM 등록(`StarUML.StarUMLApplication`)도 설치 과정에서 된다.

준비가 됐는지는 이것으로 확인한다. 둘째 줄이 `True`여야 한다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" -SelfTest
```

## 실행

다이어그램 목록만 본다. 종류, 그림 요소 수, 이름이 나온다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" "<스킬경로>\assets\samples\library.uml" -List
```

전부 PNG로 뽑는다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" "<스킬경로>\assets\samples\library.uml" -OutDir out\shots
```

골라서 뽑는다. `-Kind`(종류), `-NameLike`(이름 와일드카드), `-Guid`(다이어그램 ID)는 함께 쓸 수 있다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" "<스킬경로>\assets\samples\library.uml" -OutDir out\shots_seq -Kind UMLSequenceDiagram
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" "<스킬경로>\assets\samples\library.uml" -OutDir out\shots_one -NameLike "도서 대출*"
```

겹침을 숫자로 검사한다. `-Check`를 붙이면 뽑으면서 함께 검사한다. 복합 구조를 뺀 10종이 대상이고, 종류마다 무엇을
보는지는 아래 "`-Check`가 보는 것"에 있다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<스킬경로>\scripts\capture_diagrams.ps1" "<스킬경로>\assets\samples\library.uml" -OutDir out\shots_check -Check
```

마지막 줄에 `checked 10 diagram(s): 0 overlap(s)`처럼 합계가 나온다. 겹치면 그 다이어그램 아래에 줄이 나온다.

- 시퀀스(역할 기반 포함): `OVERLAP  label '3 : 확인()' lies on the arrow of '3 : 확인()'`
- 나머지: `OVERLAP  line 'A -> B' runs through box 'C'`, `box 'A' overlaps box 'B'`,
  `label '+items' lies on label '0..*'`
- 액티비티와 상태: `line 'A -> B' lies on line 'C -> D'`(두 화살표가 포개져 하나로 보임)
- 협력: `message arrow 'a' lies on message arrow 'b'`, `label '2 : find()' lies on message arrow 'a'`

액티비티에 객체, 신호, 한 갈래 끝(`object`, `send`, `accept`, `flow_final`) 상자가 있으면 `NOTE`로 개수가 나온다.
StarUML이 그 상자들의 좌표를 알려 주지 않아 검사에서 빠진 것이다. 그 주변은 그림으로 본다.

겹침이 있어도 종료 코드는 0이다.

결과물:

- `NNN_다이어그램이름.png`: 번호는 이번 실행에서 뽑힌 순서다. 100% 배율, 여백은 StarUML이 정한다.
- `captures.json`: `{"diagrams": [...]}` 꼴이다. 목록의 항목마다 `name`, `kind`, `guid`, `pathname`, `views`, `width`, `height`, `status`.
  `-Check`를 썼으면 `overlaps` 목록(`label`, `on`, `of`)이 더 들어간다. `on`은 시퀀스에서 `arrow` 또는
  `label`, 나머지에서 `box`, `line`, `label-box`, `label`이다. 시퀀스가 아니면 `boxes`
  (상자마다 `name`, `kind`, `left`, `top`, `width`, `height`, StarUML이 글자를 재서 정한 크기)도 들어간다.
  이름이 같은 다이어그램이 여럿이면 `kind`와 `guid`로 구분한다.

종류 이름: `UMLClassDiagram`, `UMLSequenceDiagram`, `UMLSequenceRoleDiagram`, `UMLCollaborationDiagram`,
`UMLCollaborationRoleDiagram`, `UMLUseCaseDiagram`, `UMLActivityDiagram`, `UMLStatechartDiagram`,
`UMLComponentDiagram`, `UMLDeploymentDiagram`, `UMLCompositeStructureDiagram`(11종 모두 실제로 뽑아 봤다).

**복합 구조 다이어그램은 다르게 뽑힌다.** StarUML이 이 종류의 그림을 COM으로 내주지 않아서(`DiagramView`가 빈 값),
드라이버가 다이어그램을 연 StarUML 창 전체를 찍는다. `status`가 `window`이고, PNG에는 메뉴, 도구 상자,
제목 줄의 파일 경로가 함께 찍힌다. 겹침 검사는 하지 않고 `NOTE`로 알린다. 사용자의 창에 붙었을 때는 창을 바꾸지
않으려고 뽑지 않는다(`not exported`). 남에게 보여 줄 그림이면 다이어그램 부분만 잘라 쓴다.

종료 코드: 0 정상, 1 예상 못 한 오류, 2 인자 오류, 3 StarUML 미등록, 4 StarUML 응답 없음,
5 StarUML이 다른 프로젝트를 연 채 켜져 있음, 6 고른 다이어그램이 하나도 없음(아무것도 뽑거나 검사하지 않음).

`-Guid`는 쉼표로 여럿을 줄 수 있다(`-Guid "g1,g2"`). 같은 `-OutDir`에 다시 뽑으면 이전 실행이 `captures.json`에
적어 둔 PNG만 지우고 새로 뽑는다. 그 폴더의 다른 파일은 건드리지 않는다. 그래도 결과 파일마다 폴더를 따로 쓰는
편이 헷갈리지 않는다.

## 검토 순서

1. `-Check`로 뽑아 `overlap(s)`가 0인지 본다. 숫자로 판정하므로 놓치지 않는다.
2. PNG를 열어 직접 본다. 숫자 검사가 다루지 않는 것(아래)을 여기서 잡는다.
3. 문제가 있으면 편집을 고쳐 새 파일로 다시 쓰고 1부터 반복한다. 클래스, 컴포넌트, 배치는 `rows`, 유스케이스는
   `columns`로 자리를 바꾼다. 액티비티와 상태는 자리를 직접 정할 수 없으니 `flows`(`transitions`)의 순서를 바꿔 본다.

`-Check`가 보는 것:

- 시퀀스 다이어그램(역할 기반 포함): 메시지 라벨(이름, 스테레오타입)이 화살표나 다른 라벨과 겹치는지.
- 그 밖의 다이어그램(복합 구조 빼고): 상자끼리 겹치는지(한 상자가 다른 상자 안에 완전히 들어간 것은 겹침으로 보지
  않는다), 선이 자기 양 끝이 아닌 상자를 지나가는지, 선의 라벨이 상자나 다른 라벨에 걸치는지. 시스템 경계와 구획은
  다른 상자를 담는 것이라 뺀다. 액티비티와 상태는 화살표끼리 25픽셀 넘게 포개지는지도 본다. 클래스가 아닌 그림은
  라벨이 선 위에 놓이는지도 본다.
- 협력 다이어그램: 메시지 화살이 상자나 다른 화살에 겹치는지, 메시지 라벨이 남의 화살에 걸치는지.
- 컴포넌트와 배치 다이어그램: 동그라미로 그린 인터페이스의 이름(동그라미 밑)을 선이 가로지르는지.

보지 않는 것:

- 선끼리 엇갈리는 것, 액티비티와 상태가 아닌 그림에서 선끼리 포개지는 것. 그림으로 본다.
- 복합 구조 다이어그램 전체.
- 액티비티의 객체, 신호, 한 갈래 끝 상자.
- 시퀀스의 묶음 상자(alt, opt 등)와 활성 막대, 객체 상자의 겹침. 묶음 상자는 StarUML이 좌표를 알려 주지
  않는다(`GetOwnedViewAt`이 빈 값을 돌려준다).
- 시퀀스에서 라벨이 다른 객체의 생명선을 가로지르는 것. 정상이라 세지 않는다.

## StarUML이 이미 켜져 있을 때

COM은 새 사본을 띄우지 않고 켜져 있는 창에 붙는다. 그래서 동작이 갈린다.

- **같은 프로젝트를 열어 둔 창**: 그 창에서 그대로 뽑는다. 창은 건드리지 않고 닫지도 않는다.
  저장 안 한 변경이 있으면 경고를 내고, 그림에는 그 변경이 반영된다(디스크의 파일과 다를 수 있다).
- **다른 프로젝트나 빈 상태의 창**: 아무것도 하지 않고 종료 코드 5로 끝난다. 그 창에서 프로젝트를 열면
  사용자의 작업이 바뀌기 때문이다. 사용자에게 StarUML을 닫아 달라고 한 뒤 다시 실행한다.
  사용자의 StarUML을 대신 끝내지 않는다.

쓰기 도구(`staruml5_edit.py`)는 StarUML과 무관하게 파일만 다루므로 StarUML이 켜져 있어도 동작한다. 다만
사용자가 그 파일을 열어 둔 채 저장하면 도구가 읽은 내용과 어긋나므로, 저장하고 닫은 뒤에 작업한다.

두 캡처를 동시에 실행하면 뒤에 시작한 쪽이 앞의 것이 끝날 때까지 기다린다(최대 10분).

## 함정

- **보이지 않는 창에서는 프로젝트 열기가 죽는다.** COM으로 띄운 StarUML은 창이 숨겨진 채 시작하는데,
  그 상태에서 `OpenProject`를 부르면 프로세스가 죽고 `The remote procedure call failed (0x800706BE)`가
  난다. 그래서 드라이버는 `Visible = true`로 만든 뒤 바로 최소화한다. 실행 중 작업 표시줄에 StarUML이
  잠깐 보이는 것은 정상이다.
- **`Exit()`를 부르면 멈춘다.** COM 객체를 쥔 채로 `app.Exit()`를 부르면 StarUML이
  "COM Server Warning ... Are you sure you want to close this application?" 창을 띄우고 기다린다.
  드라이버는 `Exit()`를 부르지 않고, 객체를 놓은 뒤 자기가 띄운 프로세스만 PID로 끝낸다.
- **실행을 중간에 끊으면 StarUML 사본이 남는다.** 다음 실행이 알아서 정리한다. 임시 폴더의 표시 파일
  (`staruml_capture_own_copy.txt`, PID와 시작 시각)로 자기 사본임을 확인하고 끝낸다. 끊겼으면 한 번 더 실행한다.
- **출력을 `Select-Object -First N`으로 자르지 않는다.** 파이프가 드라이버를 도중에 죽여서 위의
  "중간에 끊긴" 상태가 된다. 전체를 변수에 받은 뒤 자른다.
- **라벨의 위치와 상자의 크기는 파일만으로는 정확히 알 수 없다.** `.uml`에는 라벨이 선에서 어느 방향으로
  (`Alpha`) 얼마나(`Distance`) 떨어지는지만 있고, 폭은 StarUML이 그릴 때 글꼴(Tahoma 8pt)로 재서 정한다.
  상자도 그릴 때 최소 크기로 넓어진다. 그래서 `-Check`는 그린 뒤의 값을 StarUML에 물어서 판정한다.
- **다이어그램을 먼저 열어야 그림이 딱 맞게 잘린다.** 드라이버는 자기 사본에서는 다이어그램을 열고 닫으며,
  사용자의 창에 붙었을 때는 탭을 건드리지 않으려고 열지 않는다. 그때는 여백이 조금 다르다.
- **드라이버는 ASCII로만 쓴다.** Windows PowerShell 5.1은 BOM 없는 스크립트를 ANSI로 읽어서 한글이
  들어가면 깨진다. 한글 파일 이름과 다이어그램 이름을 다루는 데는 문제가 없다.
- **StarUML은 BMP, JPEG, 메타파일만 내보낸다.** 드라이버가 임시 폴더에 BMP로 받고 PNG로 바꿔 옮긴다.

## 문제 해결

- `StarUML 5.0 is not registered on this machine` (종료 코드 3): StarUML 5.0이 없다. 설치한다.
- `StarUML is already open with ...` (종료 코드 5): 위 "이미 켜져 있을 때" 참고.
- `StarUML stopped answering` (종료 코드 4): StarUML이 창을 띄우고 멈춘 것이다. `-TimeoutSec`(기본 180초)이
  지나면 드라이버가 자기 사본을 끝낸다. 파일이 StarUML에서 열리는지부터 확인한다.
- 끝낼 수 없는 StarUML(`Stop-Process`가 `Access is denied`)이 켜져 있던 적이 있다. COM은 그 창에 붙지
  않고 새 사본을 띄웠고 캡처는 정상이었다. 그 창은 사용자가 직접 닫아야 한다.
