# <img src="docs/icon.svg" width="36" alt=""> Animation debugger

Finds the exact frames where a UI animation breaks, fixes the cause in code, and re-records to prove it.

## Why does the card blink before it opens?

![Two versions of a card opening, side by side. Before the fix, the finished card appears for one frame, disappears, then animates in. After the fix, it only animates in.](docs/demo.gif)

| Before | After |
|---|---|
| At frame 8 the finished card shows for a single frame, then vanishes and animates in. | The card is hidden from its first frame, so the only thing you see is the animation. |

Frame 8 is held here so you can see it. Easing and duration are the same on both sides. To step through it yourself, download the repo and open `docs/index.html` in a browser.

### Try asking

```text
Use animation-debugger. The card blinks when I open it. Find the bad frame and fix the cause without changing the easing.
```

It handles flashes, jumps, ghosts, clips and stalls on web and iOS. Give it a recording, or let it record the interaction itself. With a video and no source code, it stops at a diagnosis.

---

## Install for your agent

Install globally, or leave out `-g` for the current project:

```bash
npx skills add manlyksparky/animation-debugger -g
```

Needs Python 3 and ffmpeg 5.1+. Recording web pages also needs Node 22+ and Chrome, Chromium or Edge. Recording iOS needs a Mac with Xcode.

## Explore the source

- [Read the skill →](SKILL.md)
- [Broken animations to try it on →](fixtures/defects.html)
- [Test prompts →](evals.md)

## License

[MIT](LICENSE)
