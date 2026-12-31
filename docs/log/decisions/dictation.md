# dictation decisions

Decisions in dictation that are in force, newest on top. Cite one by its ID, and find it with `wf doc:find <ID>`. Add one with `wf decision add dictation`.

| ID | Date | Decision | Why | Status |
| --- | --- | --- | --- | --- |
| D-DIC-007 | 2026-12-31 | Dictation uses only its own API key, never one Claude Code has. A new key that could not be checked is saved only on a yes. | Another key would bill the wrong account, and a bad paste can look like a lost connection. | active |
| D-DIC-005 | 2026-12-28 | The history keeps each dictation for 90 days. DICTATE_HISTORY_DAYS changes that, and 0 keeps all. | It holds everything that was dictated, so it should not be kept for ever. | active |
| D-DIC-004 | 2026-12-28 | Tidying does not read the files that a CLAUDE.md pulls in, such as AGENTS.md. | The owner's choice. It is how it worked already. | active |
| D-DIC-003 | 2026-12-28 | Cancel stops a recording, or else the newest dictation not being pasted yet. What was said stays in the history as not used. | A dictation takes 6 to 15 seconds to work off, and that is when a mistake is noticed. A wrong press loses nothing. | active |
| D-DIC-002 | 2026-12-28 | Dictated text may be passed as arguments to kdialog, notify-send, and ydotool. Look at this again if the computer gets a second account. | Only other accounts on the computer could read it there, and the owner is the only one who has an account. | active |
| D-DIC-001 | 2026-12-28 | Commands, the tray, and the service all read ~/.config/dictate/env themselves, and a bad value falls back to the default. | Only the services loaded it, so commands showed the wrong settings, and one bad number stopped the service. | active |
