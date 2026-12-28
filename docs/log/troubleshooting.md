# Troubleshooting

Issues we ran into, newest group first, so the next person or agent does not debug them again. Add an entry in the same change that fixes an issue that took real debugging, including one fixed by a workaround or left open.

Each entry has a short title, the date, and a status (Fixed, Workaround, Open, Harmless, or Avoid), then the symptom with the exact error text, the cause, and the fix.

## Dictation

### A glossary name is put in where nobody said it

2026-12-28. Fixed.

- **Symptom.** "Restart the main service and run the tests again" came back as "Could you restart `orbitd` and run `pytest` again?"
- **Cause.** The glossary said that `orbitd` is "the main daemon", and Haiku matched by meaning. A rule and an example in the prompt helped with `pytest`, not with `orbitd`. The names came from the example glossary, whose entries counted as real.
- **Fix.** `spellings` in `project.py` sends each name with how it sounds or is written, and not with what it is. The examples are inside a comment now, and comments are not read.
