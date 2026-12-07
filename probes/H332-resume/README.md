# H332 probe: a resumed Claude session got no prompt

`claude --resume SID --add-dir WT "<prompt>"` reads the prompt as a second folder for `--add-dir` (a list option), so the
session opens idle. Reproduce (prints PONG only when the prompt is first):

    claude -p --add-dir /tmp "reply with the word PONG"    # error: read as a value of --add-dir
    claude -p "reply with the word PONG" --add-dir /tmp    # PONG

`python3 probes/H332-resume/check.py` builds the resume command and checks the prompt precedes `--add-dir`.
