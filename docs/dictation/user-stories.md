# dictation user stories

The dictation area's stories, `DIC-`, in the shape [writing-docs.md](../workflow/writing-docs.md#story-shape) gives. Step 1 writes them; each one's acceptance lines are its test.

The user is a developer who talks to Claude Code on a KDE Plasma desktop. "A dictation" is one recording and the text it becomes. "Claude's box" is where a prompt is typed, in the desktop app or a terminal.

The product was built before its stories, so these were written from the code on 2026-12-28. [Not met yet](#not-met-yet) lists any line the code does not meet.

## Speaking

### DIC-01. Dictate with one key

As a developer, I want one key to start and stop a dictation, so that I can speak a prompt without leaving my work.

Acceptance:

- Pressing the shortcut starts a recording, and pressing it again stops it and works on what I said.
- The finished text lands in the window I was in, ready to send. It is never sent for me. Risk: high (irreversible)
- A recording under 0.4 seconds is dropped, and I am told it was too short.
- A recording stops by itself after 3 minutes, a limit I can change, and what I said until then is used.
- When the service is not running, I am told so, with the command that starts it.
- When a recording cannot start, I am told why.

### DIC-02. Stop when I stop talking

As a developer, I want the recording to end after a pause, so that one key press is enough.

Acceptance:

- After I have spoken, a pause of 1.5 seconds ends the recording. I can change the length.
- Silence before I speak never ends it.
- A breath shorter than the pause does not end it.
- Steady background noise does not count as speech.
- I can switch this off and on, and the choice is still there after a restart.

### DIC-03. Cancel a dictation

As a developer, I want to throw a dictation away until it is pasted, so that a wrong start or a slip of the tongue costs nothing.

Acceptance:

- Cancel ends the recording, deletes its audio, and pastes nothing. Risk: high (privacy)
- Nothing from a recording I cancel goes to Anthropic or into the history. Risk: high (privacy)
- Cancel with nothing recording, and nothing being worked on, changes nothing.
- With nothing recording, cancel stops the newest dictation that is not being pasted yet, and closes its preview. Nothing more of it goes to Anthropic, and the others go on. Risk: high (privacy)
- What was said in it is in the history as not used, unless the history is off.

### DIC-04. Keep talking while the last one is worked on

As a developer, I want to start the next dictation at once, so that I never wait for the last one.

Acceptance:

- I can start a recording while an earlier dictation is still being worked on.
- Finished recordings are worked on in the order I spoke them.
- Each has its own notification, and a new recording says how many are still in progress.
- One that fails does not stop those behind it.

## Getting the words right

### DIC-05. Keep my voice on my computer

As a developer, I want my speech turned into text here, so that no recording of me is sent anywhere.

Acceptance:

- Speech becomes text on this computer, and audio is never sent out. Risk: high (privacy)
- The audio file is deleted once the dictation is done, also when it fails, unless I set it to be kept. Risk: high (privacy)
- I can choose a more accurate, slower speech model.

### DIC-06. Get the prompt I meant

As a developer, I want my speech tidied into clear writing, so that Claude gets what I meant and not how I said it.

Acceptance:

- Filler, false starts, and repeated words are gone, and "port 8080, no wait, 8081" keeps only 8081.
- A question I dictate comes back as a question, never as an answer.
- Every requirement, number, name, and limit I said is there, and nothing I did not say is added.
- It reads as my own message, in the first person, and asks politely.
- Spoken code is written as code: "dash dash dry run" becomes `--dry-run`.
- Words I mark as literal stay word for word.
- When I said only filler, nothing is pasted, and I am told there was nothing to paste.

### DIC-07. Choose how much is changed

As a developer, I want to choose between tidy, laid out, and untouched text, so that the result fits what I am writing.

Acceptance:

- Clean mode gives plain paragraphs, with a list only where I spoke one.
- Structure mode gives a short lead, numbered steps if I gave an order, points with a bold name, and my closing request.
- Structure mode keeps a short request with one idea as one short paragraph.
- Raw mode gives the words as heard, and sends none of them to Anthropic. Risk: high (privacy)
- I can set the default mode, step to the next with a key, or pick one for a single dictation. The default is still there after a restart.

### DIC-08. Teach it my project's names

As a developer, I want to list a project's unusual names, so that they are spelled right the first time.

Acceptance:

- Names in the project's `.claude/dictation.md` are used both to hear and to tidy the text.
- My personal glossary adds its names in every project.
- A change to a glossary counts from the next dictation.
- A name is used only where I said something that sounds like it.
- "Edit project glossary" opens the file, and makes one from the template when there is none.

### DIC-09. Follow the project I am in

As a developer, I want the project picked up from Claude Code, so that I never set it by hand.

Acceptance:

- The project is the one where I last opened a session or sent a prompt in Claude Code, for up to 24 hours.
- I can name another project for one dictation.
- With no project, dictation still works, with my personal glossary only.
- Tracking the project adds nothing to Claude's own context.
- `dictate context` shows all the project text that is sent with a dictation. Risk: high (privacy)

### DIC-10. Say it plainly, send it precisely

As a developer, I want my everyday words turned into the project's own terms, so that Claude knows which part I mean.

Acceptance:

- With technical wording on, "the little icon in the corner" becomes the name the project's lexicon gives it.
- It adds no cause, fix, file, or step I did not mention.
- Where my words could mean two things, they stay as I said them.
- With it off, the lexicon is not sent.
- I can switch it for good, or for one dictation. It has no effect in raw mode.
- With it on and no lexicon, the notification and the tray say there is none.

### DIC-11. Draft a project's lexicon

As a developer, I want a first lexicon drafted from the code, so that I only have to correct it.

Acceptance:

- One command, or one tray item, writes a draft in the project, says where it is, and asks me to review it.
- The contents of `.env` files, keys, databases, and files named for a secret, token, or credential are never sent. Risk: high (privacy)
- When I already have a lexicon, the draft goes beside it, and mine is not changed. Risk: high (irreversible)
- Replacing mine takes an option of its own, and keeps a backup. Risk: high (irreversible)
- A draft that was cut off, or a scan that failed, says so.

### DIC-12. Never lose what I said

As a developer, I want my words back even when something fails, so that I never have to say them twice.

Acceptance:

- With no API key, a refused key, no connection, a rate limit, or a refusal, I get the words as heard, with the reason.
- A result much longer than what I said comes with a warning that it may be an answer.
- A result that was cut off comes with a warning.
- Once my words are text, a later failure still leaves them in the history.
- When the key is missing or refused, the reason says how to set one.

## Getting it into Claude

### DIC-13. Review before it is pasted

As a developer, I want to see and edit the text first, so that nothing wrong reaches Claude.

Acceptance:

- With the preview on, I see the finished text, what was heard, and any warning, and I can edit the text.
- OK pastes my edited text, and Cancel pastes nothing.
- With the preview off, the text is pasted at once, and any warning shows as a notification.
- I can switch it for good, or for one dictation. It is on until I switch it off.
- With the preview on, text I have not seen is never pasted.

### DIC-14. Paste where I was dictating

As a developer, I want the text in the window I dictated for, so that I can move on while it is worked on.

Acceptance:

- The text goes to the window that was in front when the recording stopped. Risk: high (privacy)
- If I have moved to another window, it goes back to paste, then returns me to where I was.
- If that window is closed, the text is on the clipboard, and I am told so.
- I can choose to have it left on the clipboard whenever I have moved.
- Without the optional window tool, `kdotool`, it pastes into the window in front.

### DIC-15. Keep the layout when pasting

As a developer, I want lists and bold to survive the paste, so that a long prompt stays easy to read.

Acceptance:

- In the Claude desktop app, lists, numbering, bold, and code show as such.
- In a terminal, the same text arrives as Markdown, with its lines kept.
- The right paste key is used for an app and for a terminal, when `kdotool` is installed.
- When it cannot paste by itself, the text is on the clipboard, and I am told which keys to press.
- I can choose to have what was on my clipboard before put back.

### DIC-16. Paste the last one again

As a developer, I want to paste the last dictation again, so that one that landed in the wrong place is not lost.

Acceptance:

- One key pastes the last text I accepted into the window in front.
- It still works after the service restarts, while the history is on.
- A dictation I cancelled or discarded is never pasted by it. Risk: high (privacy)
- With nothing to paste, I am told so.

## Knowing what is happening

### DIC-17. Follow a dictation by its notification

As a developer, I want one notification that changes as the work goes on, so that I know where it is without looking for it.

Acceptance:

- One notification goes from recording to pasted, copied, or cancelled, and is replaced in place.
- It names the mode, whether I review first, and the project.
- Problems stay longer than good news, and a failure stays until I close it.
- I can have all of them, only results, only problems, or none.

### DIC-18. See and change it from the tray

As a developer, I want an icon that shows the state and holds the settings, so that I need no commands to remember.

Acceptance:

- The icon shows ready, recording, working, or not running, and the mode's letter.
- Its menu starts, stops, and cancels a dictation, and pastes the last one again. A middle click starts and stops.
- Mode, preview, auto-stop, and technical wording are in the menu, and match what I set with a command or a key.
- The menu opens the history, the glossary, and the lexicon, and restarts the service.
- Hiding the icon leaves dictation working, and the icon is back at the next login.
- The menu has an item to set my API key.
- When the key is missing, refused, or cannot be read, the menu and the tooltip say so, also after a restart.

### DIC-19. Know why nothing was heard

As a developer, I want to be told what is wrong with the sound, so that I fix the microphone and not my voice.

Acceptance:

- A recording of pure silence says no sound reaches the microphone, and where to look.
- Sound with no words in it says no speech was heard, which is not the same message.
- `dictate doctor --mic` records 2 seconds from the microphone dictation uses, and says silent, very quiet, or fine.

### DIC-20. Look back at what I dictated

As a developer, I want a history of what was heard and what was sent, so that I can recover a prompt and see what to add to the glossary.

Acceptance:

- Each finished dictation is kept with its time, project, mode, the words heard, the tidied text, and what I accepted.
- The history stays on this computer, and only my user can read it. Risk: high (privacy)
- I can switch it off, and then nothing is written. Risk: high (privacy)
- A dictation is deleted from it after 90 days, or the number of days I set, and never when I set 0. Risk: high (privacy)

## Setting it up

### DIC-21. Install and update in one step

As a developer, I want one installer I can run again, so that setting up and updating are the same.

Acceptance:

- One command installs or updates. Running it twice gives the same result, and keeps my settings, key, and shortcuts.
- Missing system packages are listed, and installed only on my yes.
- Claude Code's settings are backed up before the project tracking is added, and nothing else in them changes. Risk: high (irreversible)
- A shortcut that another program already uses is not taken, and I can choose each key.
- The tray, the project tracking, and the shortcuts can each be left out.
- `--dry-run` shows each step and changes nothing.
- It ends with the check in DIC-23.

### DIC-22. Keep my API key to dictation

As a developer, I want a key that only dictation uses, so that Claude Code stays on my own plan.

Acceptance:

- The installer asks for the key without showing it, and I can skip it. Risk: high (money, privacy)
- The key is in a file only my user can read. Risk: high (money, privacy)
- Claude Code never sees the key, so it is not billed for my sessions. Risk: high (money)
- A new key counts from the next dictation, with no restart.
- One command, or one item in the tray, asks for a new key without showing it. Risk: high (money, privacy)
- Anthropic is asked about the key before it is saved. A refused key is not saved, and the one I had stays. Risk: high (money)
- When the key cannot be checked, I am told why, and it is saved only on my yes.
- When the key is set in the settings file, I am told that this one counts, and nothing is saved.

### DIC-23. Check my setup

As a developer, I want one command that checks everything, so that I know what to fix, and how.

Acceptance:

- `dictate doctor` says OK or what is wrong for each program, service, key, and hook, with the command that fixes it.
- What is optional is marked as such, and does not count as a problem.
- It shows the settings the service is really using.
- It changes nothing, and never shows the key. Risk: high (privacy)
- It asks Anthropic whether it takes my key, which costs nothing, and says when it is refused or could not be checked.

### DIC-24. Remove it cleanly

As a developer, I want an uninstaller that takes away only what was installed, so that my computer is as it was.

Acceptance:

- It removes the services, the command, the Python environment, the project tracking, and the shortcuts the installer added. Risk: high (irreversible)
- Claude Code's settings are backed up first, and my other hooks stay. Risk: high (irreversible)
- It keeps my settings, key, and history, and says where they are.
- An option deletes those too, after asking. Risk: high (irreversible)
- Shortcuts I made myself are listed, not removed.

### DIC-25. Give a virtual machine its own microphone

As a developer who works in a virtual machine, I want it to have a microphone of its own, so that I can mute it without muting my calls.

Acceptance:

- The host shows a second microphone, fed by the processed sound of the first, with its own mute.
- It comes back by itself after the host's audio effects program starts late or restarts.
- The README's steps lead from a new virtual machine to a working microphone, and say how to tell when no sound gets in.

## Not met yet

None. How the lines that no test can prove were tried is in the [build order's chunk notes](../log/build-order/dictation.md#chunk-notes).
