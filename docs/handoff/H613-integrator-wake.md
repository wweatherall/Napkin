### H613 — Route Hopper wake-ups to the actual integrator and detect missed delivery (T385)

Author: cedar | Date: 2026-12-16 | Status: open | For: large
Kind: bug
Origin: William found eight jobs waiting on an idle desk. The Codex holder never received a wake.
Item: T385
Completes: T385
References: P74, P97, H463, H196, T385

Today (2026-12-16): Cedar held the lock with holder_agent codex backed by an app server. The waiter PID was dead and the seen file still listed H590. The fallback timestamp advanced at 11:18. live_integrators() saw only the non-holder Claude terminal Spruce. With an old Codex holder and only a simulated Spruce terminal, wake_open_integrator chose Spruce, returned True and wrote the wake stamp.
Reading path: tools/job.py hopper_wait, hopper_wake_conditions, _integrator_pause_wait, live_integrators, wake_open_integrator. Check tools/integrator.py session identity, tools/INTEGRATOR_TICK.py and 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py.
Touches: tools/job.py, tools/integrator.py, tools/INTEGRATOR_TICK.py, 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py, (not tools/test_integrate.py or tools/test_integrator.py: G15 disposable probes only)

Request:
- Reproduce with an injected clock, finder and typer. If a holder is known, never send its alert to a different session or credit the wrong session with delivery. Preserve correct Terminal delivery. Investigate the one-shot waiter lifetime and detect a dead waiter. Use a supported way to wake the actual Codex conversation if available. A shared daemon PID is insufficient to identify a conversation. Distinguish attempted dispatch from acknowledgement.
- If delivery cannot be verified, show a pending wake and its reason on the Hopper and tick, with bounded retries until acknowledged or resolved. Preserve per-holder deduplication, normal pause batching, immediate stale handling, quiet periods, holds and one integrator. Keep the change small. No scheduled model calls, new permissions or startup prose.
- Use disposable fixtures only. Do not send live prompts, stop the live Hopper or alter the real lock. Report client limitations, evidence for actual delivery and any necessary restart for the integrator.

What can fail:
- An unrelated window swallows the alert. Check: disposable G15 probe with Cedar plus Spruce only, correct terminal, no terminal, dead waiter and a handover.
- Repeated polls flood the session or suppress new work. Check: simulated acknowledgement, unchanged desk, new work, restart and active lock.

Checks: Demonstrate the original false success and corrected outcome. Show pending work stays recoverable when the client cannot wake.
