# T342: Leaving a model is one path with one guarantee (G09 (draft)

Leaving a model is one path with one guarantee (G09; from an outside review, 2026-12-11). Closing a window waits for the save and asks on failure (save_prompts.gd), but switch_model (New, Open, recent) calls reset_model_state -> document.reset, which clears ops at once and asks nothing. First a probe: switch models while an edit is still unsent or unconfirmed, and while the old model's save fails (read-only folder); does anything get lost or go unreported? Then make New, Open, Close and Quit share one leave-model step: flush what's unsent, wait for the worker's save, ask on failure as Close does. Also in serve.py the autosave waits for 0.25 s quiet across all windows (clock active), so activity in one window can put off another model's save: add a per-model longest-unsaved time (tunable) after which it saves anyway.

## What changes

## Examples

## Checks

