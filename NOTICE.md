# 출처와 라이선스 고지

이 저장소는 GNU General Public License 버전 2 또는 그 이후 버전(GPL-2.0-or-later)으로 배포한다.
전문은 `LICENSE`에 있다.

## StarUML 5.0에서 온 것

`skills/staruml5/scripts/staruml5_metamodel.json`은 StarUML 5.0의 소스 코드
(Copyright (C) 2002-2005 Plastic Software, Inc., GPL 버전 2 또는 그 이후)에서 요소 종류, 속성, 참조의
정의를 기계적으로 뽑아낸 것이다. 뽑는 데 쓴 스크립트는 `tools/extract_metamodel.py`이고, 원본 소스는
SourceForge의 staruml 프로젝트(`staruml-src.zip`)에 있다. StarUML의 소스 코드 자체는 이 저장소에 없다.

나머지 도구(Python 스크립트, PowerShell 스크립트)는 StarUML의 코드를 가져다 쓰지 않고 새로 쓴 것이다.
파일 형식과 배치 규칙은 위 소스를 읽어서 알아냈고, 주석에 근거가 된 함수 이름을 적어 두었다.

이 저장소는 StarUML 프로젝트나 그 저작권자와 관계가 없다.

## FreeCAD에서 온 것

`tests/data/freecad/PythonClassModel.uml`은 FreeCAD 프로젝트의 저장소(`src/Doc/PythonClassModel.uml`)에
있는 파일을 그대로 가져온 것이다. 실제 StarUML이 저장한 파일로 읽기와 되쓰기를 시험하는 데만 쓴다.
원본과 바이트 단위로 같다. 이 파일은 FreeCAD의 라이선스(LGPL 2.1, FreeCAD 저장소의 LICENSE 기준)를
따르며, 전문은 `tests/data/freecad/LICENSE`에 있다. https://github.com/FreeCAD/FreeCAD

## 예시

`skills/staruml5/assets/samples/`의 도서 대출 예시는 이 저장소의 도구로 만든 가상의 예시다.
