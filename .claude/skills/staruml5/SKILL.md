---
name: staruml5
description: 구세대 StarUML 5.0의 프로젝트 파일(.uml, XPD 형식)을 읽고 고치고 다이어그램을 그려 넣는다. Use for reading, editing or drawing diagrams in a legacy StarUML 5.0 .uml file. "StarUML 클래스 다이어그램 만들어줘", "이 StarUML uml 파일 읽어줘", "StarUML 시퀀스 다이어그램 그려줘", "StarUML 유스케이스 다이어그램 만들어줘", "StarUML 액티비티 다이어그램 그려줘", "StarUML 상태 다이어그램 그려줘", "StarUML 컴포넌트 다이어그램이나 배치 다이어그램 만들어줘", "StarUML 협력 다이어그램 그려줘", "StarUML 파일에 클래스 추가해줘", "StarUML 다이어그램 캡처해줘", "StarUML 다이어그램 겹치는지 봐줘", "add a class to this StarUML .uml file", "draw a StarUML sequence diagram", "make a StarUML use case or activity diagram", "draw a StarUML state, component, deployment, composite structure or collaboration diagram", "read this StarUML 5 model" 같은 요청에는 반드시 이 스킬을 쓴다. StarUML 2 이후의 .mdj 파일, Eclipse UML2나 Papyrus의 .uml 파일, PlantUML, Mermaid에는 쓰지 않는다.
---

# StarUML 5 Entrypoint

This is the project-skill entry point that makes `/staruml5` available right after cloning this
repository and starting Claude Code from the repo root. Its description is kept word for word the
same as the plugin skill's, so both trigger on the same requests.

Before acting, read `skills/staruml5/SKILL.md` and follow it. Everything (how to read a file, the
edit format, how to apply edits, how to render and check diagrams) is there. In this layout
`<스킬경로>` is `skills/staruml5`.
