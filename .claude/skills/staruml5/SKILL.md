---
name: staruml5
description: 구세대 StarUML 5.0의 프로젝트 파일(.uml)을 읽고 쓴다. 모델을 Markdown으로 읽고, 클래스와 속성과 연산과 관계를 만들고, 클래스 다이어그램과 시퀀스 다이어그램을 상자와 선의 배치까지 파일에 써 넣고, StarUML로 캡처해 겹침을 검사한다. "StarUML 클래스 다이어그램 만들어줘", "이 .uml 파일 읽어줘", "StarUML 시퀀스 다이어그램 그려줘", "uml 파일에 클래스 추가해줘", "StarUML 다이어그램 캡처해줘", "다이어그램 겹치는지 봐줘" 같은 요청에는 반드시 이 스킬을 쓴다. StarUML 2 이후의 .mdj 파일, PlantUML, Mermaid에는 쓰지 않는다.
---

# StarUML 5 Entrypoint

This is the project-skill entry point that makes `/staruml5` available right after cloning this
repository and starting Claude Code from the repo root. Its description is kept word for word the
same as the plugin skill's, so both trigger on the same requests.

Before acting, read `skills/staruml5/SKILL.md` and follow it. Everything (how to read a file, the
edit format, how to apply edits, how to render and check diagrams) is there. In this layout
`<스킬경로>` is `skills/staruml5`.
