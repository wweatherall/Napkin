### H-new-1 — Worker feedback digest: 42 entries

Author: Claude (H269, from the template in tools/job.py) | Date: 2026-11-30 | Status: open | For: small

References: P93; G15 (workflow tools get no tests: use finds their bugs).

Today: workers answer two questions when they submit; the answers are in docs/worker-feedback.md. Turn the 42
entries listed below into recommendations, so the process improves for everyone with as little friction as possible.

Reading path: the listed entries in docs/worker-feedback.md (each is a `###` heading equal to its key), then only the
files a recommendation names. Don't read the other entries.

Touches: docs/worker-feedback.md

A small fix's own files are in scope without asking: name them under `Changed from the brief:` (P73).

Request:
1. Read the listed entries and group them by what they're about (briefs, tools, tests, the gate, the hopper, docs).
2. Check each point against main as it is now: already fixed, still true, or no longer applies. Say which, with
   the commit or file that shows it.
3. In your response, write each live one as a line `For the integrator: <what to change>; <who it helps>;
   <entries it comes from>`, most useful first.
4. A change that is a P22 small fix (nothing William would notice, ~30 lines, no protocol or saving) you may make
   on your branch and name in your response. Anything else stays a recommendation.
5. Don't mark entries read: the hopper does when this job merges.

Checks: none (G15).

Result line: how many entries you read, how many were already fixed, and how many recommendations you made.

Entries:
- entry: 2026-11-28 19:19 — H225 (gemini, 19759897-bd01-42ab-8b77-f310f8c47fbe, first submit)
- entry: 2026-11-28 19:26 — H226 (codex, 01a224e3-43a6-73b0-a11e-3469a8ec7994, first submit)
- entry: 2026-11-28 19:37 — H227 (codex, 01a224ea-99da-7b80-a214-79975869f66f, first submit)
- entry: 2026-11-28 20:46 — H227 (codex, ?, resubmit)
- entry: 2026-11-28 21:08 — H228 (codex, 01a2253b-f696-7381-839a-306957869eae, first submit)
- entry: 2026-11-29 10:41 — H229 (codex, 01a2281b-0c73-78a1-8667-6d9771857748, first submit)
- entry: 2026-11-29 10:50 — H230 (codex, 01a2282e-a699-7753-8f12-8d4c63d4c748, first submit)
- entry: 2026-11-29 11:06 — H231 (codex, 01a22837-942d-7743-a211-7a40cf36cc61, first submit)
- entry: 2026-11-29 11:20 — H233 (codex, 01a22846-2c6d-7580-8246-597232ccb77b, first submit)
- entry: 2026-11-29 11:33 — H232 (codex, 01a22852-8a24-7560-afd4-a0eda98bb637, first submit)
- entry: 2026-11-29 22:28 — H234 (codex, 01a22aa0-ec4f-7422-9e77-61cb5406e188, first submit)
- entry: 2026-11-29 22:44 — H235 (codex, 01a22ab6-5319-7dd0-b185-835fb4111f7d, first submit)
- entry: 2026-11-29 23:01 — H236 (codex, 01a22ac4-d7cc-71f2-80d0-74187f8406c0, first submit)
- entry: 2026-11-30 00:39 — H237 (codex, 01a22b24-74ed-7390-bcf3-86be3cb99f81, first submit)
- entry: 2026-11-30 06:51 — H238 (codex, 01a22c71-4b43-7ca3-ac9e-accaffee652b, first submit)
- entry: 2026-11-30 07:05 — H239 (codex, 01a22c82-4299-7923-8085-f6515787d163, first submit)
- entry: 2026-11-30 07:01 — H241 (codex, 01a22c83-8621-78c3-aa84-7488245461ab, first submit)
- entry: 2026-11-30 09:22 — H243 (gemini, c594e2b7-40bf-4de6-b041-4e59a203dffb, first submit)
- entry: 2026-11-30 08:11 — H240 (claude, 450db7df-6d9b-4f45-a8a7-fe04a3c104dd, resubmit)
- entry: 2026-11-30 08:14 — H242 (claude, 1d0ebcd1-82ee-4df4-a84d-5d8b790ec5f1, resubmit)
- entry: 2026-11-30 10:12 — H244 (gemini, 30709876-8972-48a3-84b0-70dfe6ae78a0, first submit)
- entry: 2026-11-30 14:19 — H245 (claude, 20e6cfea-bbbe-4d2f-bb35-35c0df137c84, resubmit)
- entry: 2026-11-30 15:06 — H246 (claude, 7cdcafe8-d5d1-400f-b64d-3f94113fc734, first submit)
- entry: 2026-11-30 15:00 — H247 (claude, e3673a7d-62f1-4ce4-b991-a644fb294974, first submit)
- entry: 2026-11-30 15:03 — H248 (claude, 14952716-3ea1-47c0-a2ed-961743850521, first submit)
- entry: 2026-11-30 15:51 — H249 (claude, ab697350-f0ef-497b-a701-eff3054752a0, first submit)
- entry: 2026-11-30 16:19 — H250 (claude, 1bd7b22e-c344-4322-8e88-40bb8378d5af, first submit)
- entry: 2026-11-30 17:02 — H251 (claude, 87c4adb9-ca44-4d69-931c-80f59a063cb2, first submit)
- entry: 2026-11-30 17:30 — H254 (claude, 2cfc2550-6db2-4d7f-8085-b3c42e97cc90, first submit)
- entry: 2026-11-30 17:45 — H252 (claude, 753918c2-f5ce-4059-903b-3c31d7272695, first submit)
- entry: 2026-11-30 17:54 — H253 (codex, 01a22ed9-c428-7dc0-a96f-14ae94b19a8f, first submit)
- entry: 2026-11-30 18:04 — H255 (codex, 01a22ee1-a9e5-76c1-9e7d-36dbc7be7ab7, first submit)
- entry: 2026-11-30 18:14 — H256 (codex, 01a22eea-7fe5-7e71-857c-8a6cbaa5c937, first submit)
- entry: 2026-11-30 18:24 — H257 (codex, 01a22ef4-015f-77b1-84a4-04c8c045466e, first submit)
- entry: 2026-11-30 18:29 — H258 (claude, be4003fb-6a9d-4051-a102-4fd1ad6462b8, first submit)
- entry: 2026-11-30 18:53 — H259 (codex, 01a22f14-47ff-7fe0-8638-9ae7460d9ddb, first submit)
- entry: 2026-11-30 19:48 — H260 (claude, 157233f0-d455-4315-a581-951abed73e5c, resubmit)
- entry: 2026-11-30 20:10 — H261 (claude, 95e7a307-6ee5-4aa3-9812-53dc2241ce36, resubmit)
- entry: 2026-11-30 20:24 — H262 (claude, 2414be48-2afa-4676-a814-a511f159ee73, first submit)
- entry: 2026-11-30 19:55 — H263 (claude, 1e3a45bb-2eb4-4c4c-ad1b-fbfd3d2983b5, first submit)
- entry: 2026-11-30 20:56 — H264 (claude, 0b2892df-4266-4302-805c-05d05074f0a2, first submit)
- entry: 2026-11-30 21:14 — H265 (claude, 51f6bb7a-bebc-4f54-a5ce-b55a4a2c99a8, first submit)
