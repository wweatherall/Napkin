# H832: the idle-window check on a busy Mac

The check (`viewport/tests/quick/feedback.gd` `_frame_rate`) failed once in a merge gate: 3 frames drawn, not 0
(2026-12-24 20:22, load 8 at the start). It counted every `frame_post_draw` in one 1.6 s window.

Godot 4.6.1 (14d19694e) `main.cpp`: in low-processor mode a frame is drawn only when `RenderingServer.has_changed()`
or the platform called `Main::force_redraw()`. `frame_pre_draw` fires just before `changes` is reset, so
`has_changed()` there says whether something in the window asked for the frame.

Tried on main, the section alone with the check printing what it drew: 1 run quiet, 6 at once (load 12), 6 at once
beside 16 busy loops (load 44): no frame drawn in any. Three whole lanes beside 12 busy loops timed out (load 88)
and were stopped. So the frames weren't plain CPU load: something passing (another window taking focus, a timer
landing late) asked for a redraw now and then.

Now: count only frames something in the window asked for, and wait it out: up to four 1.6 s tries, passing on the
first with none. A window that keeps itself awake draws in every try.

`plant.sh steady|once|none` (2026-12-24 20:50, load 45):

    plant: none
    QUICK 21 passed, 0 failed in 8.6 s
    idle check: passed
    plant: steady
    QUICK FAIL [feedback_pull] H803: an idle window draws nothing with the meter on, and says idle  [[231, 232, 232, 231], "145 fps · slowest 4 ms"]  [load_1m=27.98 test_slack=4.000]
    QUICK 20 passed, 1 failed in 13.6 s
    idle check: FAILED
    plant: once
    QUICK 21 passed, 0 failed in 11.8 s
    idle check: passed
