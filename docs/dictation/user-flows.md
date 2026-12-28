# dictation user flows

How a person moves through the dictation area's stories, in the shape [writing-docs.md](../workflow/writing-docs.md#flows) gives. Written in Step 1, beside the stories.

## Speak a prompt

```mermaid
flowchart TD
  pressesKey[Presses the shortcut] --> canRecord{Can it record?}
  canRecord -->|no| saysWhy[Says why]
  canRecord -->|yes| recording[Recording]
  recording -->|cancels| throwsAway[Audio deleted, nothing pasted]
  recording -->|pauses, or presses again| heardSpeech{Words in it?}
  heardSpeech -->|no| saysSilent[Says silent, too short, or no speech]
  heardSpeech -->|yes| tidies[Tidies the words]
  tidies -->|cancels| notUsed[Nothing pasted, words kept in the history]
  tidies -->|cannot| wordsAsHeard[Words as heard, with the reason]
  tidies -->|only filler| nothingToPaste[Says there is nothing to paste]
  tidies -->|done| previewOn{Preview on?}
  wordsAsHeard --> previewOn
  previewOn -->|yes| reviews[Reads and edits]
  previewOn -->|no| pastes[Pastes into the window dictated for]
  reviews -->|OK| pastes
  reviews -->|Cancel, or cancels| notUsed
  pastes --> sendsIt[Reads it in Claude, and sends it]
```

Recording is DIC-01, DIC-02, and DIC-03, and what goes wrong with the sound is DIC-19. The words come from DIC-05, and tidying is DIC-06 and DIC-07. Falling back is DIC-12, the preview is DIC-13, and pasting is DIC-14 and DIC-15.

The next recording can start as soon as one stops, by DIC-04. Each step shows in the notification of DIC-17 and the tray of DIC-18.

## Get back a dictation

```mermaid
flowchart TD
  wrongPlace[It landed in the wrong place] --> pasteAgain[Presses paste again]
  pasteAgain --> frontWindow[The last accepted text, in the window in front]
  lostText[An older one is needed] --> opensHistory[Opens the history from the tray]
  opensHistory --> copiesText[Copies the text]
```

Paste again is DIC-16, and the history is DIC-20.

## Teach it a project

```mermaid
flowchart TD
  worksInProject[Sends a prompt in Claude Code] --> projectKnown[The project is known]
  projectKnown --> nameWrong{What came out wrong?}
  nameWrong -->|a name| editsGlossary[Adds it to the glossary]
  nameWrong -->|a plain word for a part| hasLexicon{Is there a lexicon?}
  hasLexicon -->|no| draftsLexicon[Has one drafted from the code]
  hasLexicon -->|yes| editsLexicon[Adds the word]
  draftsLexicon --> editsLexicon
  editsLexicon --> turnsOnTerms[Turns technical wording on]
  editsGlossary --> nextDictation[Counts from the next dictation]
  turnsOnTerms --> nextDictation
```

The project is DIC-09, the glossary DIC-08, technical wording DIC-10, and the draft DIC-11.

## Install, check, and remove

```mermaid
flowchart TD
  runsInstaller[Runs the installer] --> packagesThere{Packages there?}
  packagesThere -->|no| asksInstall[Lists them, and installs on a yes]
  packagesThere -->|yes| asksKey[Asks for the API key, or skips it]
  asksInstall --> asksKey
  asksKey --> addsParts[Adds the service, tray, tracking, and shortcuts]
  addsParts --> checksSetup[Checks the setup]
  checksSetup -->|a problem| showsFix[Names the command that fixes it]
  showsFix --> checksSetup
  checksSetup -->|all good| ready[Ready]
  ready -->|pulls an update| runsInstaller
  ready -->|runs the uninstaller| removed[Removed, with settings, key, and history kept]
```

Installing is DIC-21, the key DIC-22, the check DIC-23, and removing DIC-24. In a virtual machine, its microphone, DIC-25, comes first.
