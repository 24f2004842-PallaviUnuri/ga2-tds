# GA6 chart agent

`moniter.py` watches GA6 for Question 2, opens the authenticated interactive chart,
captures it, samples visible SVG data marks/tooltips, and asks a local Ollama vision
model to produce the exact date-to-revenue mapping. It validates the report shape,
publishes `report.json`, `README.md`, and `extract.txt` in one commit to the configured
GitHub `origin`, builds a permalink to that commit, and submits it in the GA6 form.

## One-time manual setup

1. Ensure `git remote -v` shows the intended GitHub repo as `origin`, and make that
   GitHub repository **public**. The script checks that it is public before publishing.
2. Set up GitHub authentication for Git in this Windows account. Use the SSH key/alias
   expected by `origin`, or change `origin` to an HTTPS remote and sign in through
   Git Credential Manager. The script does not create, store, or ask for a GitHub key.
   Confirm Git can push to `origin` before relying on the unattended run.
3. Install Ollama and pull a vision model (for example `llava:7b`). A text-only model
   cannot read the chart.
4. Install dependencies: `pip install playwright requests` and
   `playwright install chromium`.
5. Run `python moniter.py`. Sign into GA6 once if needed. The browser profile persists
   under `browser_profile/` for later unattended runs.

After setup, the agent handles chart capture, value extraction, report files, Git commit
and push, creation of the commit-specific `report.json` permalink, and GA6 submission.

Environment settings:

- `GA6_OLLAMA_MODEL`: vision model; defaults to `llava:7b`.
- `GA6_OLLAMA_URL`: Ollama endpoint; defaults to localhost port 11434.
- `GA6_CHECK_INTERVAL`: refresh interval; defaults to 8 seconds (minimum 5).

The script refuses to publish if it cannot confirm the GitHub repo is public or if
the model returns invalid data or confidence below 0.95. Keep the computer awake and
connected, and make sure GA6 and Ollama remain available. Captures are stored locally
in `captured_questions/`; signed chart URLs and session details must never be copied
into the public files.
