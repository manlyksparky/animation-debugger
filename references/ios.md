# iOS: recording and causes

## Record

Needs Xcode and a booted simulator running the app. If a dedicated simulator tool is available, use it to build, launch and tap.

```bash
D=<simulator UDID>            # xcrun simctl list devices booted
xcrun simctl io $D recordVideo --codec=h264 --force before.mov 2>rec.log &
R=$!
for i in $(seq 50); do grep -q "Recording started" rec.log && break; sleep 0.2; done
# perform the interaction, then wait for it to settle
kill -INT $R; wait $R         # SIGINT lets simctl finish writing the file
```

- **Just booted:** wait until the Home Screen is visible and idle. A recording started right after boot can contain a handful of frames and no motion.
- **Frame timing is variable.** The simulator writes frames mostly when the screen changes, so read `gap_ms` rather than counting frames.
- **Coordinates:** `--crop` uses video pixels, which are points times the display scale.
- **Performing the interaction:** use a simulator tool, an XCUITest, or `xcrun simctl openurl`. `simctl` itself cannot tap. If nothing can drive the app, ask the user to perform it while you record.
- **Slow motion:** the Simulator's Debug menu has Slow Animations. It can change how timers and animations line up, so confirm findings at normal speed.
- **Stalls:** the simulator runs on the Mac's hardware and doesn't predict device performance. Ask for a device recording if a stall won't reproduce.

## Causes

### Flash
| Look for | Fix direction |
|---|---|
| Start state set in `onAppear`, after the first frame is drawn | Give `@State` its start value at declaration, or use a `transition` |
| `.id(...)` or an `if`/`else` branch changes view identity mid-animation | Keep one view and vary its modifiers |
| Placeholder shows between two images | Keep the old image until the new one has decoded |
| Core Animation: the layer's model value is never set, so it snaps back when the animation is removed | Set the layer's model value to the end state, then add the animation |

### Jump
| Look for | Fix direction |
|---|---|
| State changes outside `withAnimation`, or `.animation(_:value:)` watches another value | Animate the value that actually changes |
| Modifier order: `.animation` placed before the modifier it should affect | Put it after |
| Size comes from `GeometryReader` or a preference a pass later | Fix the size up front, or animate from the measured value |
| Safe area or keyboard inset changes during the transition | Decide which container ignores the safe area, and keep it constant |
| UIKit: constraints changed without `layoutIfNeeded()` inside the animation block | Lay out before, change constants, then call it inside the block |

### Ghost
| Look for | Fix direction |
|---|---|
| Default fade: old and new views overlap during insertion and removal | Choose an explicit `.transition`, or keep identity so the view moves |
| `matchedGeometryEffect` with both views present, or two sources for one id | One source at a time; match the frame before other modifiers |
| Removed view drops behind or in front of its neighbour | Set `.zIndex` explicitly on both |

### Clip
| Look for | Fix direction |
|---|---|
| `.clipped()`, `.clipShape` or `masksToBounds` on a parent the view moves across | Clip the inner content only |
| `ScrollView` cuts off shadows or scaled content | `.scrollClipDisabled()` (iOS 17+), or padding inside the scroll view |
| `.drawingGroup()` or `.compositingGroup()` bounds cut an overflow | Add padding inside the group, or remove it |

### Stall
| Look for | Fix direction |
|---|---|
| Main-actor work during motion: decoding, JSON, Core Data fetches | Move it off the main actor, or do it before the animation |
| Heavy `body` re-evaluated on every frame | Narrow the state each view observes |
| Large live blur or shadow redrawn while moving | Give the shadow an explicit path, or flatten the content |
