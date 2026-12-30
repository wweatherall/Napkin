# Napkin in a browser

Begun 25 Dec 2026. The desktop app behaves as before; the page is `--play` in a web build.

## 1. The export

`viewport/export_presets.cfg` has a second preset, Web: Compatibility renderer, no threads (so the page needs no special
server headers), tests left out.

It exports with Godot 4.6.1's own `web_nothreads_release.zip`, and it loads in Chrome (25 Dec 2026, hidden, own empty profile):
no worker there, and the toolbar, grid and tools all work; a rectangle draws and waits as a draft.

| Part | Raw | Gzipped (-9) |
|---|---|---|
| `index.wasm` (Godot) | 37,685,705 bytes | 9,377,169 bytes |
| `index.pck` (Napkin) | 1,494,928 bytes | 1,424,442 bytes |
| `index.js` | 315,759 bytes | 78,373 bytes |

With the wood textures the page is 42.1 MB, 13.5 gzipped. FreeCAD's own wasm comes on top.

### Desktop-only calls, and what became of them

| On the desktop | In a page |
|---|---|
| Finds or starts a FreeCAD worker (`worker_process.gd` `pick_worker`) | skipped; the page starts a Web Worker |
| Wood textures and `preferences.gd` beside the program (`_beside_project`) | the page loads them into `/Resources` before Napkin starts |
| Signs (✓ ⌥ ●) from the system's fonts | `viewport/fonts/symbols.ttf`, a 10 KB cut of DejaVu Sans (`tools/make_symbols_font.py`) |
| The keyboard's own labels (`left_hand.gd`), the mismatch log's `lockf` child | skipped |
| Files, other programs, Finder | play-only takes out every command that uses them |
| The Mac's menu bar | none. Units has a button and Wood an arrow beside Paint. **Preferences, Delete Guides, Detach from array, Unhide selected / last have no way in.** Preferences has ⌘, but a browser may take it |

## 2. The link to the worker

`worker_client.gd` keeps everything about messages: JSON, checks, what waits while the link is down, reconnecting, and which
handler gets a reply. How lines travel moves behind `links/link.gd`:

    open(port)   poll() -> DOWN / OPENING / UP   put(line)   receive()   has_line()   next_line()   clear()

- `links/tcp_link.gd`: the socket code that was in `worker_client.gd`, moved. The desktop uses this.
- `links/js_link.gd` with `web/napkin_worker.js`: the page passes the same newline-ended JSON to and from a Web Worker with
  `postMessage`. It is chosen only in a web build.

`worker_process.gd` asked the socket directly while closing; it now asks the client (`poll_link`).

**Messages alone aren't enough.** A sync's reply only names its meshes (`meshes/<board>-<key>.bin`), and `materials.json` is a
file too: the window reads both from the disk it shares with the worker. A page shares none with its Web Worker. So the Web
Worker first posts each new file as `{path, bytes}`, then the reply; `js_link.gd` writes the file at the same path. The
readers (`board_view.gd`, `ghosts.gd`, `appearance.gd`, `step_deletion.gd`) and the replies stay as they are.

Checked: `test_worker_link.gd` (11 checks: both kinds of link through the same client, and lines cut mid-letter on the
socket), the fast test with the real FreeCAD on the desktop link, and the web link in Chrome: `probes/web-preview/bridge.mjs`
serves the page with a Web Worker that passes its lines to the real desktop FreeCAD worker. hello, open, a rectangle and a
Push/Pull went through; `materials.json` and the board's mesh crossed as bytes, and the box was confirmed and drawn from FreeCAD's
mesh. A painted board shows its wood. Not tried: FreeCAD itself in the browser, other browsers, a phone or tablet.

Still to do on the worker's side (not in this branch):

- `serve.py`'s loop waits on sockets. `Worker` itself takes any connection with `sendall`, so a page needs a small entry point
  that hands each posted line to `Worker.handle` and posts what `sendall` gets.
- Something to post the new files before each reply. `export.py` already knows which meshes it has written.
- `signal`, `subprocess` (the check of a save) and `select` must not be needed there.
- Check that the FreeCAD build has every module the worker imports. The planned list (Part, PartDesign, Sketcher,
  Materials, Draft) has no TechDraw or Mesh; that should only matter to exports, which are hidden.

## 3. Play-only: `--play`

There is no Save command: the worker saves by itself after each change. `commands.gd` marks the ten commands that touch files
`"files": true`, and `Commands.start_play_only()` takes them out of the one list the menus, toolbar and keys read:
New Window, New, Open, Show in Finder, the five exports, Send feedback. With them go the Export and Feedback buttons, the
"Saved" label and "Open the file" in Preferences. It works on the desktop too (`-- --play`). The worker in the page may
still save into its own memory; nothing shows it.

## 4. The page

`tools/BUILD_THE_WEB_PAGE.sh [FreeCAD folder]` makes `dist/web`, a folder to copy to a website.
`viewport/page.html` is the page: a loading bar, then Napkin, with a small box saying how FreeCAD's own loading goes, so one can
draw before FreeCAD is there. Before Godot loads, `viewport/page.html` caps `window.devicePixelRatio` at 2 on coarse-pointer
(touch) screens above 2x (`matchMedia("(pointer: coarse)").matches && devicePixelRatio > 2`), so phones with 3x screens draw both
`/napkin/` and `/napkin/tutorial/` at 2 dots per point while Godot's `DisplayServer.screen_get_scale()`, `content_scale_factor`,
and pointer coordinates keep panels, text, and taps at the same CSS point size (desktop screens and touch screens at 2x or less
stay unchanged). `web/about.html` has the licences. The build also makes two one-line edits to Godot's `index.js`
(shared by `/napkin/tutorial/`): `new Response(response.body,` instead of `response.clone().body` (Godot's loader only reads the
`.wasm` response once, on both `instantiateStreaming` and its `arrayBuffer()` fallback, so cloning held a second copy in memory
until `Engine.unload()`), and `wbuf.slice(0,tot_sent)` instead of `wbuf.subarray(0,tot_sent)` in `GodotAudioWorklet` (so each
sound chunk copies only the chunk instead of the whole 16 KB ring buffer behind it). Both use `put`, which stops the build if a
Godot update changes either line.

The FreeCAD folder must hold `worker.js`, started as `freecad/worker.js`, and `SOURCE.txt`, a link to the FreeCAD source it was
built from. What it posts and receives is written at the top of `web/napkin_worker.js`. Without a FreeCAD folder, the build makes
a Godot-only page with plain `worker/*.py` and `worker/files.json` (no Node needed, useful for layout checks or `bridge.mjs`).
With a FreeCAD folder, the build also needs Node on `PATH` (it exits early with a clear message if Node is missing): after
patching `_theme` for Safari, `tools/BUILD_THE_WEB_PAGE.sh` runs `node web/lean/pack_freecad.cjs --compiled-only dist/web` to
compile FreeCAD/stdlib Python and every `worker/*.py` with the page's own FreeCAD Python and build `op_contracts.ready_made()`
(`/napkin/ready.marshal`). That writes two content-hashed eager packs — `freecad/pyc-<hash>.pack` (shared by `/napkin/` and
`/napkin/tutorial/`) and `worker/compiled-<hash>.pack` (sourceless worker `.pyc` + `ready.marshal`, copied into the tutorial's
`v-<ver>/worker/`) — removes loose `worker/*.py`, sets `worker/files.json` to `[]`, and stamps the pack names into
`freecad/start.js` (loaded with `?v=<wHash>-<fcHash>` so a rebuild never mixes stale compiled files with a newer build). Because
both packs load eagerly in `preRun` (no lazy files, no split programs), a visitor with an already-open page keeps working across
a publish, and a cached old `start.js` hitting a 404 on a replaced pack shows a reload message. The page's model is
`/tmp/napkin/Untitled.FCStd` and its outdir is under `/tmp/napkin/out`.

`viewport/touch.gd` (shared by Napkin and Pips, added by `main.gd` only when a touch screen is present) turns one finger into
the left button (scrolling panels/lists without drawing behind them), two into pinch-zoom and orbit, and three into slide, and
adds the Keys button and number pad clear of the lower-left history handle and status bar. Without a touch screen no touch node
is added.

To try a page: `node tools/TRY_THE_WEB_PAGE.mjs dist/web picture.png` (for a local compiled build, it also counts `.py` files
compiled in FreeCAD's Python on both pages and fails if any `.py` compiles or `ready_made()` is skipped; on a pretend phone it
also checks via `window.napkinLayout()` that on a pretend phone (touch screen narrower than the full toolbar, `ui.gd`
`TOOLBAR_PHONE` / `PHONE_TOOLS`), the bar shows Select, Rectangle, Circle, Push/Pull, Move and Rotate (with their variant
arrows), Undo, Redo and More in at most two rows at 390×844 and one row at 844×390, that More opens finger-sized buttons
for every other tool and action and shows the picked tool in the bar while active, that the bottom status bar stays at
most two lines with the full 150 px measurements box, and that rotation keeps the tool in hand). With the desktop
FreeCAD in the page's place: start `worker/replay.py` in `freecadcmd` with `SERVE_PORT` set, then `node probes/web-preview/bridge.mjs dist/web <port>`,
and give the tool `http://127.0.0.1:8974/`.

## 5. Keeping the website's page up to date

After each push of main on either the Mac or the Linux box, the merge tool runs `tools/PUBLISH_THE_WEB_PAGE.py --after-push`.
In the background it builds the page from the pushed main with the FreeCAD in `web/freecad/` (not in git), tries it (above),
checks that the site isn't already showing this commit or a newer one (rebuilding if `main` moved on while building), uploads it
as a file of the release `web-page`, starts the site's own build, and waits until the site shows this commit or a later one. If
any step before the upload fails, the page that's up stays. The next merge says how the last one went; the log is
`.git/napkin-web-page.log`.

To set up a computer once, run `tools/PUBLISH_THE_WEB_PAGE.py --set-up` in the main checkout: it fetches the pinned FreeCAD web
files from `freecad_repo` at `freecad_commit` in `web/publish.toml` (leaving matching existing files alone and stopping if any
differ), writes `web/freecad/SOURCE.txt` from `freecad_source`, extracts `web_nothreads_release.zip` for the installed Godot
version from Godot's export templates archive (deleting the big archive afterwards), and reports the install command if no
Chromium/Chrome browser is present. When something is missing during `--try` or publishing, the publisher points you to
`--set-up` and never downloads by itself after a push.

On since 25 Dec 2026; `publish = false` in `web/publish.toml` turns it off. A new FreeCAD: update `freecad_commit` and
`freecad_source` in `web/publish.toml`, replace the folder in `web/freecad/` (or remove the old files and run `--set-up`), and
run `tools/PUBLISH_THE_WEB_PAGE.py --try`. That FreeCAD has no TechDraw, STEP or IGES and can't start another process, so the
worker must not need them to draw or save; `web/freecad_start.js` hides a browser feature its loader trips over. The save check
never runs in the page: it belongs to serve.py's socket loop, which the page doesn't use.

William's five-panel door (51 actions) from nothing, 25 Dec 2026, same Mac with other work running: 5.4-6.7 s on desktop FreeCAD,
6.0 s in Chrome. FreeCAD is ready in the page about 2 s after it starts, when the files are already on the computer.
Safari's engine takes about 19 s for the door. Its compiler breaks Python on a type note inside a module-level `if`, so the build
turns the one in Python's library into a comment, and `worker/*.py` must not have one. FreeCAD starts in Chrome, Firefox and Safari's
engine (all on the Mac); phones and tablets aren't tried.

GitHub Pages: no file over 100 MB, about 1 GB for the site, and no threads (it can't send the headers they need).

## 6. Pips, a kitten game on top (spike, branch claude/project-thread-8wb81e, 27 Dec 2026)

`--pips` adds `viewport/pips/pips.gd`: kittens drop into a 3D yard as soon as a level opens and look for a way home; the
player builds with Napkin's own tools (`viewport/pips/levels.gd`, eight levels). The page passes `--pips` when its folder's
name has "tutorial" in it; Napkin's own page doesn't carry the game (`pips/` adds 5 MB). Twice a second the game feels each grid tile's top with rays (Napkin's boards, drafts
included, and the ground); each kitten plans on those heights (Dijkstra after the kitten-paths spike: step 1, scramble 2.5,
hop 2, fall 60) and plans again when they change. The ground is a Napkin board per block, so tools snap to the grass; those
boards draw on no render layer and an action that would change them is taken back. Each level start opens a fresh model file.
Without the flag nothing changes.

The kittens (`viewport/pips/kittens/`, branch pips-kittens) are William's own model, coats and clips, made in his Chibi Kitten
folder; `Credits.txt` goes with them and the meows are Walter Santi's recordings. Kittens keep dropping without a run
limit or bottom level strip (on touch screens only the `Keys` number-pad button stays): slowly at first (every 6 s, capped at
6 in the yard at once so waiting kittens never pile up, and the hatch waits instead of dropping onto a kitten below), and once the first reaches the bowl they drop faster (every 1.2 s while
the way stays open). Above the dish a billboarding `0/4` count fills to `4/4` as kittens arrive; at `4/4` they eat and the
Level done banner offers Next level. A kitten walks while its way has a gap, trots once it's whole and gallops near the bowl
(4 tiles for the first, then 3 tiles earlier per arrival up to 13 tiles, as long as no climb or hop remains); it bounds up
60-130 mm, catches the top of 130-200 mm and scrambles up, and at anything taller sits, looks at the player and meows. Whenever
nothing holds a kitten up (a deleted, moved or refused board in any state) it falls at once and lands if there is ground below;
a drawn solid that overlaps a kitten pops it into the air with a meow onto the top (leaving kittens under a board well above
their head where they are). Tile sensing ignores 1–2 sample corner slivers over a solid middle and centres each tile's standing
spot on its top, while path planning avoids deep irreversible hops below the bowl's height so wide overlapping stairs stay
climbable. At a gap with no way over it waits, then leaps short of the far side, and its meow drops
(Doppler) as it falls away. Napkin keeps sound off, so Pips is started with `--audio-driver`:
the page does it, and `./Play Pips.command` does on a Mac. Kittens are solid: a
head ball and a rump ball each (`_balls`, `_crowd`). They go round, queue, shoulder sitting ones along, wait for room to land,
and in a jam the one with the weaker claim backs off (`_claim`, `_give_way`). Round the bowl they shuffle up for whoever comes.
The suite in parts, to run side by side: `PIPS_MOVES_ONLY=1` (moves, progressive gallop, 0/4..4/4, 5-minute yard cap, edge cases,
and H913's five regressions plus three 8-kitten runs of the 185453 stairs; `=h913` runs H913 alone),
`=crowds` (crowds and replays), `=snaps` (snapping to landforms), `=no` (the levels)
with `PIPS_TOOLS_ONLY=1` or `PIPS_SOLVED_ONLY=1`; `PIPS_SOLVE=8,8,8` repeats levels, `PIPS_TRACE=1` says who is slow and why.
When replaying `PLAYED` cases, check the replay logs for unintended state transitions (not just pass/fail) to catch subtle animation regressions.

Test: in a fresh worktree, import Pips's models and sounds once first (`bash -c '. tools/find_programs.sh; "$GD" --headless --path viewport --import'`). `probes/pips/freecad_web_in_node.cjs <port>` runs the slim FreeCAD web build's `worker.js` in Node as a TCP worker (folder
beside it: `fc/` = the FreeCAD build, `worker/` = Napkin's worker files plus `files.json`; start a fresh one per test run, as its
files outlive the run), then `Godot --path viewport -- --pips --pipstest --port=<port> --shots=<dir>` plays the levels.
`tools/BUILD_THE_WEB_PAGE.sh` also makes `dist/web/tutorial/` (`tools/MAKE_THE_TUTORIAL_FOLDER.py`): its own page and pack (preset Tutorial), with
the engine and FreeCAD of the page above it. It's tried and published with Napkin's page after each push of main (William, 2026-12-28).

## 7. Pips in less memory (branch claude/pips-memory-w4zcp1, 28 Dec 2026)

`web/lean/` makes another folder for `napkin/tutorial/` that uses less memory. `dist/web`, the `/napkin/` page and the desktop app
stay as they are. How to build, measure and leave a part out: `web/lean/README.md`. Not published.

The browser tab's own process on a made-up phone (390 x 844 at 3x, headless Chromium, no graphics chip), most it ever had, MB:

| | whole tab | without an empty tab (90) |
|---|---|---|
| before | 511 | 421 |
| FreeCAD's files packed, FreeCAD started after the game, smaller buffers | 480 | 390 |
| and a Godot built for this page | 417 | 327 |
| and both programs split | 360 | 270 |

While playing it was 496 and is 324. `phone_touch_test.mjs` (section 6) said 569 before and says 437 now: Playwright, which it runs on,
keeps copies of downloads in the tab. Memory on the graphics chip is in neither: 171 before, 57 now. The level stands after about 7.4 s, 6.4 before.

- A browser keeps every byte of a WebAssembly program, and notes on each function, as long as it runs. `wasmcold` keeps the functions
  the recorded runs used (6,553 of Godot's 49,794, 9,205 of FreeCAD's 52,791), drops those only starting up needed, and puts
  the rest in pieces fetched when one is called. Nothing is removed. A game that never leaves what was recorded fetches none.
- Godot without what Napkin never uses. Two fixes in `godot-4.6.1.patch`: a script that's only referred to isn't read in full, and a
  1 KB sound chunk sent to the browser no longer carries a 16 KB copy.
- FreeCAD's Python is compiled when the page is built, in one pack. What the worker works out by reading its own source at each start
  (`op_contracts.ready_made()`) is made then too; without `NAPKIN_READY_MADE` the worker does as it always did.
- A phone draws at 2x (now in `viewport/page.html` for every page) with edges smoothed twice (3x and four times before). Coats are stored lossy at 0.9. The floor's grid is
  1 mm above the grass, too close for the depth buffer to be sure of: at 3x it hid, at 2x (before this branch too) its lines show.

What it costs: after rarely used code or a wood's picture is asked for, the page needs its connection (it says so if that's gone), and
from the same build: a page left open over a new publish may ask for a piece that isn't there any more. The folder is 97 MB and brings its own
engines. After changing Godot or FreeCAD, record the used functions again.

A quarter (142 MB) can't be had this way: an empty Godot project alone peaks at 286 MB in the same tab. Of what's left, stopping FreeCAD saves 55 MB
while it's stopped; the kittens cost next to nothing in the tab. Not tried on an iPhone, whose browser counts differently.

## 8. Measuring start time and memory (`tools/MEASURE_THE_START.mjs`)

One command measures `/napkin/`, `/napkin/tutorial/` and `dist/Napkin.app` together, starting with an empty tab as the floor:

    node tools/MEASURE_THE_START.mjs --save=before.json
    node tools/MEASURE_THE_START.mjs --against=before.json --save=after.json
    node tools/MEASURE_THE_START.mjs --compare before.json after.json
    node tools/MEASURE_THE_START.mjs --phone --save=phone.json

- **Shared browser helper (`web/lean/tab.mjs`, `web/lean/measure.mjs`):** `TRY_THE_WEB_PAGE.mjs`, `web/lean/measure.mjs`,
  `web/lean/record_used.mjs` and `MEASURE_THE_START.mjs` all share `tab.mjs` to find Chrome/Chromium on macOS and Linux
  (including `@sparticuz/chromium` on the cloud box) and drive it over the bare DevTools protocol with `Network` recording off
  so the measurement itself doesn't hold copies of downloads. Stopping mid-run closes only the browser, app, FreeCAD worker and
  temp folders it started.
- **How memory is counted:** on macOS, `proc_pid_rusage` (`ri_phys_footprint` once settled and kernel-tracked
  `ri_lifetime_max_phys_footprint` for peak, matching Activity Monitor without double-counting shared frameworks); on Linux,
  `VmRSS` and `VmHWM`. Web pages show the page's tab renderer (excluding Chrome's internal `--top-chrome-webui` renderer),
  the GPU process and the whole browser tree separately; the desktop app shows its window and FreeCAD worker separately.
- **Computer busyness:** reports load average and idle CPU before and after the run, and warns when the computer was busy.

### Baseline (2026-12-28)

Measured 2026-12-28 on William's Mac: **Apple M1 (`Macmini9,1`), 16 GB RAM, 8 cores, macOS 15.8.3, Google Chrome 159.0.8154.113**
(commit `5de39385`, desktop browser `1280×800 @ 1x`, 3 runs per target, median and min–max spread, computer `moderate`: 1m load 5.18/8, CPU 39% before / 37% after; memory = macOS physical footprint & lifetime max):

| Target | Usable (s) | FreeCAD (s) | Peak (MB) | Settled (MB) |
|---|---:|---:|---:|---:|
| empty tab (tab) | – | – | 15 (15–17) | 15 (15–17) |
| empty tab (GPU) | – | – | 43 (43–46) | 42 (42–45) |
| empty tab (all) | – | – | 157 (154–159) | 156 (153–158) |
| `/napkin/` (tab) | 2.45 (2.44–2.46) | 2.69 (2.61–2.69) | 443 (438–448) | 370 (366–371) |
| `/napkin/` (GPU) | – | – | 196 (196–200) | 169 (168–169) |
| `/napkin/` (all) | – | – | 754 (743–757) | 641 (640–641) |
| `/napkin/tutorial/` (tab) | 2.65 (2.63–2.65) | 2.73 (2.72–2.73) | 512 (512–519) | 405 (405–407) |
| `/napkin/tutorial/` (GPU) | – | – | 225 (224–225) | 210 (209–211) |
| `/napkin/tutorial/` (all) | – | – | 859 (859–865) | 729 (724–730) |
| desktop app (window) | 2.20 (2.20–2.47) | – | 226 (223–227) | 212 (209–212) |
| desktop app (FreeCAD) | – | 2.31 (2.31–3.00) | 61 (58–63) | 59 (56–61) |
| desktop app (both) | 2.20 (2.20–2.47) | 2.31 (2.31–3.00) | 286 (283–288) | 271 (268–271) |

Tutorial level 1 stands in 2.95 (2.94–2.95) s. A second 3-run pass immediately afterward agreed within spread on 32 of 33 metrics
(all memory figures within 0–4 MB; all start times within 0.02 s).

Pretend phone (`--phone`, `390×844 @ 3x`, touch, same Mac & build, 3 runs; 1m load 6.34/8, busy):

| Target | Usable (s) | FreeCAD (s) | Peak (MB) | Settled (MB) |
|---|---:|---:|---:|---:|
| empty tab (tab / GPU / all) | – | – | 15 / 42 / 153 | 15 / 41 / 152 |
| `/napkin/` (tab) | 2.54 (2.46–2.55) | 2.71 (2.69–2.73) | 440 (437–440) | 372 (372–413) |
| `/napkin/` (GPU) | – | – | 354 (350–356) | 316 (314–322) |
| `/napkin/` (all) | – | – | 901 (900–903) | 790 (787–837) |
| `/napkin/tutorial/` (tab) | 2.80 (2.68–2.81) | 2.89 (2.77–3.06) | 467 (459–502) | 411 (411–412) |
| `/napkin/tutorial/` (GPU) | – | – | 328 (327–328) | 327 (325–328) |
| `/napkin/tutorial/` (all) | – | – | 916 (909–949) | 847 (845–855) |

Tutorial level 1 stands in 3.07 (2.94–3.22) s on the pretend phone.

With the two `index.js` swaps in `tools/BUILD_THE_WEB_PAGE.sh` (H907, same Mac, desktop browser `1280×800 @ 1x`, 3 runs):
`/napkin/` tab peak dropped **439 (431–439) → 402 (402–404) MB (-37 MB)** and `/napkin/tutorial/` tab peak dropped
**516 (514–517) → 465 (460–465) MB (-50 MB)**; settled memory, GPU memory and start times stayed within 0–4 MB and ±0.01 s.

With the 2x phone cap in `viewport/page.html` (H908, same Mac, pretend phone `390×844 @ 3x`, touch, 3 runs):
`/napkin/` GPU memory dropped **348 (347–349) → 215 (213–216) MB peak (-133 MB, -38%)** and **320 → 188 MB settled (-132 MB, -41%)**;
`/napkin/tutorial/` GPU memory dropped **326 (325–327) → 211 (211–214) MB peak (-115 MB, -35%)** and **325 → 207 MB settled (-118 MB, -36%)**,
with tutorial tab settled memory also dropping **419 → 397 MB (-22 MB)**. Total browser settled memory fell by **141 MB** on `/napkin/`
and **137 MB** on `/napkin/tutorial/`.

With precompiled Python packs and `ready_made()` on the ordinary web pages (H910, same Mac, desktop browser `1280×800 @ 1x`, 5 runs):
inside FreeCAD's Web Worker, boot time dropped **1,710 → 496 ms (-1,214 ms, -71%)** on `/napkin/` (482 ms on `/napkin/tutorial/`),
with **0 `.py` files compiled** (down from 158+ post-site modules; 0 ms compile, 0 ms contract scan). On this multi-core M1 Mac,
Godot's own `startGame()` now finishes after FreeCAD is already ready, so whole-page start improved **2.44 → 2.36 s** usable /
**2.52 → 2.45 s** FreeCAD on `/napkin/` and **2.65 → 2.56 s** usable / **2.74 → 2.64 s** FreeCAD / **2.96 → 2.87 s** level 1 on
`/napkin/tutorial/`, while `/napkin/` tab memory also fell **404 → 397 MB** peak and **362 → 353 MB** settled (**-13 MB** browser total).
`web/lean/pack_freecad.cjs` shares the same compilation helper and now also keeps FreeCAD parent material cards inherited by
`worker/materials.py` (`Appearance/Wood.FCMat`, `WOOD_PARENT`).
