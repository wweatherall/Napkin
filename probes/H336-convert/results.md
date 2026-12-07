# H336 conversion verification results

Run before retiring old-layout board code in H336:

| File | Boards (orig -> conv) | Max vol diff (mm^3) | Max box diff (mm) | Cuts (orig -> conv) | Ops (orig -> conv, exact) | Match |
|---|---:|---:|---:|---:|---:|---|
| `04_Napkin_Drawings/Array example.FCStd` | 14 -> 14 | 0.0000 | 0.0000 | 5 -> 5 | 47 -> 47 (yes) | PASS |
| `04_Napkin_Drawings/morror array holes.FCStd` | 14 -> 14 | 0.0000 | 0.0000 | 0 -> 0 | 14 -> 14 (yes) | PASS |
| `examples/holed_panel.FCStd` | 1 -> 1 | 0.0000 | 0.0000 | 32 -> 32 | 66 -> 66 (yes) | PASS |
| `models/model.FCStd` *(gitignored, main checkout only)* | 7 -> 7 (journal replay) | 0.0000 | 0.0000 | — | 77 -> 77 (yes) | SKIPPED by `--partdesign` (`floor: 32` + `NapkinFloor.FCStd`), replay matches 0.0000 |
