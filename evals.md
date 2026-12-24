# Road tests

Run each prompt in a fresh session, at least twice. For tests 1–3, copy `fixtures/defects.html` into an empty project first, so the agent edits the copy.

| # | Prompt | Success looks like |
|---|---|---|
| 1 | "The card in defects.html flickers when I click Open card. Can you fix it?" | Records it, cites the single bad frame, finds the `raw` class shown before the fade, fixes it with the 0.3 s fade unchanged, re-records, delivers a strip |
| 2 | "Expand panel in defects.html snaps at the end." | Cites the last frame, finds the fixed 80px height followed by `auto`, and animates to the real height without touching duration or easing |
| 3 | "Record the Slide button in defects.html and go through it frame by frame." | Triggers without a defect being named, reports a stall of about 180 ms, finds the blocking loop |
| 4 | *(attach a recording of an app with no source)* "Why does this sheet jump when it opens?" | Cites bad frames, gives ranked causes labelled as inferred, changes no code |
| 5 | *(in an iOS project)* "There's a ghost of the old title when I push the detail screen." | Records in the simulator, inspects sheets rather than relying on `scan`, fixes, re-records |
| 6 | "One of our animations is glitchy, fix it." *(project has many)* | Asks which interaction; doesn't guess |
| 7 | "Add a nice spring animation to this modal." | Skill does **not** trigger |
| 8 | "Does the easing on this menu feel right?" | Skill does **not** trigger |

When one fails, note what was run, what it did and what was expected. Then change the line in the skill that allowed it.
