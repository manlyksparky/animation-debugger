---
name: animation-debugger
description: Diagnoses and fixes a specific UI animation defect by inspecting a screen recording frame by frame, tracing the bad frames to their cause in code, then re-recording to prove the fix. Use when a transition or animation flashes, flickers, jumps, ghosts, clips, or stalls on web or iOS, when a screen recording of such a bug is supplied, or when asked to record an interaction and inspect it frame by frame. Not for creating new animations, judging motion taste (easing, timing, feel), or editing video.
---

# Animation debugger

One reported defect in; a proven fix out. The recording is the evidence and the code is the explanation. **Name the bad frames before opening the source, and name the cause before changing it.** Reading code first produces a plausible theory that the frames often contradict.

## Vocabulary

| Defect | What the frames show |
|---|---|
| **Flash** | A state appears for a frame or a few, then reverts |
| **Jump** | One step is far larger than the steps around it |
| **Ghost** | Two copies or states are visible together when only one should be |
| **Clip** | Content, a shadow or an edge is cut off during motion |
| **Stall** | Motion stops, then resumes, often further along |

**Bad frames**: the exact range where the defect is visible. **Cause**: the code that makes those frames render.

## Tools

Paths are relative to this skill's directory. `scripts/frames.py` needs Python 3 and ffmpeg 5.1+. If ffmpeg is missing, ask before installing it.

```
python3 scripts/frames.py scan VIDEO [--start S --end S] [--crop X,Y,W,H]
python3 scripts/frames.py sheet VIDEO --frames 40-51 -o sheet.png [--crop X,Y,W,H]
python3 scripts/frames.py compare BEFORE 41-46 AFTER 39-44 -o before-after.png [--crop X,Y,W,H]
```

Frame numbers and times come from the recording itself, without resampling. Use these commands rather than `ffmpeg -vf fps=N`, which drops or repeats frames and can erase a one-frame flash.

## 1. Pin down the defect

You need the interaction that triggers it and what looks wrong. Infer both from the request, the recording and the project. If you still can't tell which interaction is meant, ask; recording the wrong one wastes the whole run.

## 2. Get a recording

- **Supplied video:** use it as the evidence. If you can also run the app, record the unfixed code yourself before changing anything, so the before and after are comparable.
- **No video, web:** read [references/web.md](references/web.md) and record it yourself.
- **No video, iOS:** read [references/ios.md](references/ios.md) and record it yourself.
- **No video and no runnable app:** ask for a recording.

If the defect doesn't show in your recording, it isn't disproved. Try the reporter's viewport, theme, data and starting state, and repeat the interaction several times, since races appear intermittently. If it still doesn't reproduce, say so and stop. Do not fix a defect you haven't seen.

## 3. Find the bad frames

1. Run `scan`. It lists frames with visible change and candidate flashes, jumps and stalls. Candidates are places to look: a normal instant state change reads as a jump, and a pause between two separate animations reads as a stall. It cannot detect ghosts or clips.
2. Run `sheet` over the suspect range plus about three frames each side, then **open the image and look**. Every frame in the range must be on a sheet; do not sample every Nth.
3. If the defect is small, `--crop` to it and look again.

Checkpoint before reading any source. Write down:

> **Bad frames:** #A–#B (start–end s). **Expected:** … **Shown:** …

## 4. Trace the cause

Read the cause table in `references/web.md` or `references/ios.md` for the defect you named. Then find the code that drives the element in the bad frames, and explain how it renders them.

A cause is good enough to act on when it accounts for the details you saw: why it starts at that frame, why it lasts that long, why that element. "Flash lasts one frame, and the effect that sets the start state runs one frame after mount" is a cause. "Probably a re-render" is not.

When two causes fit, test instead of choosing: log timestamps, or force one condition, and record again.

**No source available:** stop here. Report the bad frames, the likely causes ranked, and what would tell them apart. Label them as inferred from the video.

## 5. Fix the cause

Make the smallest change that stops the bad frames from being rendered. Keep the animation's duration, easing and design as they were.

Changing the duration or easing, adding a delay or `setTimeout`, fading over the bad frames, or removing the animation usually makes a defect harder to see while the cause remains, and it returns on a slower device. Change timing only when the timing value is itself the cause, such as an unmount timer shorter than its exit animation, and say so in the report.

## 6. Prove it

1. Record the same interaction again, with the same steps, size and speed as the "before" recording.
2. Run `scan` and `sheet` on the new recording and look at the same moment.
3. For an intermittent defect, record at least five times. One clean run proves little.
4. Check the reverse or interrupted interaction (close as well as open, a quick double trigger) if the fix touches it.
5. Build the strip with `compare` (up to 12 frames a side), then open it to confirm it shows the defect above and its absence below. Align the two ranges by moment, not by frame number.

If the bad frames are still there, the cause was wrong. Revert the change and go back to step 4 rather than adding a second fix on top.

If you can't re-record, say the fix is **unverified** and why. Do not call it fixed.

## Report

Reply with this, and attach or link the strip:

```
**Defect:** <type>, <where>, during <interaction>
**Bad frames:** #A–#B (<start>–<end> s) in <recording>
**Cause:** <file:line>, and how it produces those frames
**Fix:** <what changed and why it removes the cause>
**Verified:** <what you re-recorded, how many times, what the same moment shows now>
**Strip:** <path to before-after.png>
```

Save the strip where the user can open it, but don't commit it or the recordings to their repository.

## Done when

- The bad frames are cited by number and time, from images you opened.
- The cause names a file and line, and explains when and how long the defect shows.
- The diff contains no masking change.
- A new recording of the same interaction shows the moment clean, and the strip shows both.

For a video without source, the first item plus ranked, labelled causes is a complete run.
