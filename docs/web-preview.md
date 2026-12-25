# Napkin in a browser: preparation

A proposal on the branch `web-preview` (25 Dec 2026). Nothing here is on main, and the desktop app behaves as before.

## 1. The export

`viewport/export_presets.cfg` has a second preset, Web: Compatibility renderer, no threads (so the page needs no special
server headers), tests left out.

| Part | Raw | Gzipped | How known |
|---|---|---|---|
| Napkin's own package (`index.pck`) | 1,494,928 bytes | 1,424,442 bytes | built and measured |
| Godot's web player (`index.wasm`) | not measured | under about 9.5 MB | Godot's `web_nothreads_release.zip` is 9,569,914 bytes, and holds the wasm and its scripts |

Not done: exporting the page, loading it in a browser, measuring the wasm. They need Godot's web template.
FreeCAD's own wasm comes on top.

### Desktop-only calls, read from the code (not yet seen in a browser)

Must change before a preview works:

- `worker_process.gd` `pick_worker`: looks for a free port, asks port 7878, then starts `freecadcmd` through `/bin/sh`.
  In a page it can only fail, and says "couldn't find FreeCAD's command-line program". Skip it, `watch_worker` and
  `shutdown_worker` on the web. This is the one that matters most: `hello` can also hold the window for up to 3 s.
- `model_files.gd` `_beside_project`, `main.gd` `_ready`: find files beside the program. A page has none: the wood textures
  and `preferences.gd`'s descriptions must go in the package or be fetched.
- `model_files.gd` `_last_model` uses the Documents folder. The page should pass a fixed `--model=` and `--out=`. Put them
  under `/tmp`: what is under `user://` is kept in the browser's storage between visits.

Missing, but harmless:

- `menus.gd`: the menu bar is the Mac's own and is skipped where there is none. So what only it lists has no way in:
  Units, New, Open, Show in Finder, Delete Guides, Detach from array, Unhide selected / last. The toolbar, right-click menu and keys work.
- The browser may keep some ⌘ keys for itself (⌘N, ⌘W, ⌘⇧N).

Never reached once section 3's list is hidden: `OS.create_process`, `execute_with_pipe`, `shell_open`, `shell_show_in_file_manager`
and `file_dialog_show` in `menus.gd`, `render_export.gd`, `feedback.gd`, `main.gd` (`new_window`, `_run_drawing_script`)
and `live_preferences.gd` ("Open the file").
Two need their own guard: `mismatch_log.gd` starts `lockf` and waits for it; `save_prompts.gd` asks on closing.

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
socket), and the fast test with the real FreeCAD. `js_link.gd` and `napkin_worker.js` have not run in a browser.

Still to do on the worker's side (not in this branch):

- `serve.py`'s loop waits on sockets. `Worker` itself takes any connection with `sendall`, so a page needs a small entry point
  that hands each posted line to `Worker.handle` and posts what `sendall` gets.
- Something to post the new files before each reply. `export.py` already knows which meshes it has written.
- `signal`, `subprocess` (the check of a save) and `select` must not be needed there.
- Check that the FreeCAD build has every module the worker imports. The planned list (Part, PartDesign, Sketcher,
  Materials, Draft) has no TechDraw or Mesh; that should only matter to exports, which are hidden.

## 3. What a play-only flag must hide

There is no Save command: the worker saves by itself after each change. So the flag hides these, and the worker is not
asked to keep anything.

| What | Ways in |
|---|---|
| Saving | "Saved" / "Saving…" / "Couldn't save" in the status bar (`ui.gd` `update_saved`); the questions on closing and about FreeCAD's saves (`save_prompts.gd`); the worker's own autosave and save check |
| Opening | New… ⌘N, Open… ⌘O, New Window ⌘⇧N, Show in Finder |
| Every export | The toolbar's Export button and its arrow (with the paper sizes), File > Export, and D: Drawing and cut list, Plans in FreeCAD, 3D print, Render, 3D model for a browser |
| Other files | Send feedback ⌘⇧F, its toolbar button, and the same key over an open menu (`ui.gd` `_wire_popup_feedback`) |
| Kept settings | "Open the file" in Preferences. Preferences and your own edge profiles still work, but last only as long as the browser keeps them |

One place does most of it: every command is an entry in `commands.gd`, read by the menus, the keys and the toolbar. Mark
those entries `"files": true` and have `listed`, `for_key` and `menus.run` leave them out when the flag is on. The Export
and Feedback buttons and the "Saved" label are made in `ui.gd` and need their own line each.
