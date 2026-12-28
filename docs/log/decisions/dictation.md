# dictation decisions

Decisions in dictation that are in force, newest on top. Cite one by its ID, and find it with `wf doc:find <ID>`. Add one with `wf decision add dictation`.

| ID | Date | Decision | Why | Status |
| --- | --- | --- | --- | --- |
| D-DIC-002 | 2026-12-28 | Dictated text may be passed as arguments to kdialog, notify-send, and ydotool. Look at this again if the computer gets a second account. | Only other accounts on the computer could read it there, and the owner is the only one who has an account. | active |
| D-DIC-001 | 2026-12-28 | Commands, the tray, and the service all read ~/.config/dictate/env themselves, and a bad value falls back to the default. | Only the services loaded it, so commands showed the wrong settings, and one bad number stopped the service. | active |
