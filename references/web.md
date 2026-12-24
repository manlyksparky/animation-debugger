# Web: recording and causes

## Record

`scripts/record_web.mjs` needs Node 22+, Chrome, Chromium or Edge, and ffmpeg. It opens a fresh headless profile, performs real input and keeps each frame's true timestamp.

```
node scripts/record_web.mjs http://localhost:3000/page -o before.mp4 --size 1280x800 \
  --click "#open" --wait 800 --key Escape --wait 800
```

Steps run in order: `--click SEL`, `--hover SEL`, `--key KEY`, `--wait MS`, `--eval "JS"`. It prints when each step fired, on the same clock as the frame times. Use `--eval` for setup such as seeding `localStorage` or scrolling, and `--wait` for longer than the animation lasts.

- **Signed-in pages:** the profile is empty. Use a dev route, a component story or seeded test state. Otherwise ask the user for a recording.
- **Only changed frames are captured.** A still page produces none, so a gap in time means nothing was drawn.
- **`--rate 0.2`** slows CSS and Web Animations to give more frames of a short transition. It does not slow timers or JavaScript-driven motion (GSAP, springs, `requestAnimationFrame`). An unmount timer will therefore cut off a slowed exit that is fine at full speed. Confirm anything found in slow motion at normal speed.
- **One recording at a time:** parallel recordings, builds or tests starve Chrome of time and create stalls that aren't in the page.
- **Stalls:** headless Chrome on a fast machine can hide them. Look for the long task in the code, and record at normal speed.
- **Safari- or Firefox-only defects:** this recorder can't show them. Ask for a recording.

## Causes

### Flash
| Look for | Fix direction |
|---|---|
| Start state applied after first paint (`useEffect`, `onMounted`, `requestAnimationFrame`) | Render the start state in markup or CSS, use `useLayoutEffect`, or `@starting-style` |
| Exit animation ends, styles revert, then the element unmounts a frame later | Hold the end state (`animation-fill-mode: forwards`) until removal |
| Delayed animation shows its natural state during `animation-delay` | `animation-fill-mode: backwards` or `both` |
| Server markup differs from hydrated state (theme, saved open state) | Settle the state before first paint |
| Changed `key` or component type remounts the element | Keep identity stable |
| Image or font swaps in mid-transition | Decode or preload before starting |

### Jump
| Look for | Fix direction |
|---|---|
| Animates to a guessed or stale size, then switches to `auto` | Measure the real size, or animate `grid-template-rows: 0fr` to `1fr` |
| `display`, `position` or margin changes at the start or end, and siblings reflow | Keep the element's layout role constant, or animate the space it occupies |
| Two systems write `transform` on one element, and one overwrites the other | One owner per property; wrap in a second element or use individual `translate`/`scale` |
| Interrupted animation restarts from its first keyframe | Start from the current computed value; transitions do this, keyframes don't |
| Scrollbar appears or disappears | `scrollbar-gutter: stable` |
| `transform-origin` changes between states | Use one origin throughout |

### Ghost
| Look for | Fix direction |
|---|---|
| Outgoing and incoming elements both mounted and in view | Wait for exit, or stack them and crossfade deliberately |
| Shared element rendered in both places | Hide the source while its copy moves; check for unique `layoutId` or `view-transition-name` |
| View transition crossfades two different-looking snapshots | Set animation on `::view-transition-old` and `::view-transition-new` separately |
| Rapid triggers leave several exits running | Cancel or reuse the running one |

### Clip
| Look for | Fix direction |
|---|---|
| Ancestor with `overflow: hidden`, `clip-path` or `contain: paint` | Move clipping to an inner wrapper, or give the moving element room |
| `border-radius` clipping lost or late while a child is on its own layer | Clip on the element that moves, or `isolation: isolate` on the clipper |
| `transform`, `filter` or `opacity` creates a stacking context, so `z-index` stops working | Move the element out (portal, top layer), or raise the ancestor |

### Stall
| Look for | Fix direction |
|---|---|
| Long task during motion: rendering a heavy tree, parsing, synchronous storage | Do it before or after, split it, or move it to a worker |
| Animating `width`, `height`, `top` or `left` on a large tree | Animate `transform` or `opacity` |
| Layout read after write inside a loop (`getBoundingClientRect`, `offsetHeight`) | Batch reads, then writes |
| Next step waits on a fetch | Start motion independently of the data |
