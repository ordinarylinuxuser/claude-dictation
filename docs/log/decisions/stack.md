# stack decisions

Decisions in stack that are in force, newest on top. Cite one by its ID, and find it with `wf doc:find <ID>`. Add one with `wf decision add stack`.

| ID | Date | Decision | Why | Status |
| --- | --- | --- | --- | --- |
| D-ST-002 | 2026-12-28 | ruff and mypy check the Python, with no formatter. uv.lock pins every package by its hash, and the installer gives pip its part, requirements.lock. | Style and types were left to people, and each install could bring other packages to run beside the API key. A formatter would rewrite a third of the code. | active |
| D-ST-001 | 2026-12-28 | Dictation keeps the stack it was built with: Python, faster-whisper, PipeWire, Claude's API, and KDE's own dialogs and tray. | It works, its choices were measured in the README, and no story asks for more. No new library is added. | active |
