# DevMind AI: interview notes

Short answers to the questions you are most likely to get about this project. Read the code paths
mentioned so you can explain them in your own words.

## 30-second pitch

"DevMind is an AI software-engineering agent. You give it a repo and a task like 'the tests fail, fix it'.
It plans, reads and searches the code, runs the tests in a sandbox to reproduce the problem, edits files,
re-runs the tests and iterates until they pass. The backend is FastAPI with a tool-use loop around Claude; the
frontend is React + TypeScript and shows every step live, with a diff and before/after test results. Because
the agent runs code it wrote itself, most of the engineering went into safety: path-checked file tools, a
resource-limited test sandbox and strict tool schemas."

## How the agent loop works (`devmind/agent.py`)

1. Start the conversation with the task.
2. Ask the brain for a turn. A turn has optional text, optional reasoning summary and zero or more tool calls.
3. Append the assistant turn **unchanged** to the message history (the API needs thinking blocks passed back as
   they were).
4. Execute each tool call, and send **all** results back in **one** user message (one `tool_result` per
   `tool_use_id`). Splitting parallel results across messages is a known anti-pattern.
5. Repeat until the model calls `finish`, stops calling tools, or hits `max_steps`.

Success is not "the model said it's done": a run only counts as `succeeded` if the last test run actually passed.

## Why these tools?

- `edit_file` uses **exact, unique string replacement** instead of line numbers or whole-file rewrites. Line
  numbers go stale after the first edit; whole-file rewrites are slow and can silently drop code. If `old_str`
  isn't found or appears twice, the tool returns an error and the model re-reads the file.
- `read_file` returns line numbers for orientation, and the description says they aren't part of the file.
- `update_plan` makes the model commit to a plan first (and gives the UI something to show).
- `run_tests` takes **no arguments**: the agent can't run arbitrary shell commands.
- Every schema has `additionalProperties: false`, all fields required, and `strict: true`, so arguments are
  always valid JSON of the right shape.

## Why two "brains"?

The `Brain` protocol (`devmind/llm/base.py`) has one method: `next_turn(system, messages) -> Turn`. The Claude
brain and the demo brain both implement it, so the loop, tools, sandbox and UI don't know which one is running.
This gives:

- a live demo that works for recruiters without an API key (and costs nothing),
- deterministic end-to-end tests (`tests/test_demo_agent.py`),
- easy testing of the Claude adapter with a fake client (`tests/test_anthropic_brain.py`), with no network.

Be honest when asked: demo mode's *decisions* are scripted, but the *actions* are real; it reads real test
output and reports the real final result, and if an edit fails it says the run is incomplete.

## Claude API details (`devmind/llm/anthropic_brain.py`)

- Model `claude-opus-5-5` (configurable), `thinking: {"type": "adaptive", "display": "summarized"}` so the UI
  can show a reasoning summary, `output_config.effort = "high"`.
- Server-side refusal fallback (`fallbacks: "default"`) so a declined request is retried on a fallback model.
- Typed SDK errors are mapped to user-facing messages (auth, rate limit, API status, connection).
- `stop_reason == "refusal"` is handled explicitly; `max_tokens` without a tool call gets a "continue" nudge.
- I wrote the loop by hand (instead of an SDK helper or a hosted agent) because the tools must run against my
  own sandbox and every step has to be recorded for the UI.

## Safety: "your agent runs code an LLM wrote. How is that safe?"

Layered defences (`devmind/sandbox.py`, `devmind/workspace.py`):

| Threat | Defence |
|---|---|
| Read/write outside the repo (`../../etc/passwd`) | `Workspace.resolve`: no absolute paths, no `..`, no symlinks, final `is_relative_to` check |
| Zip-slip in uploads | every entry checked before writing; symlink entries skipped; size and file-count limits |
| Infinite loop / fork bomb / memory bomb | `RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_NPROC`, `RLIMIT_FSIZE`, wall-clock timeout, kill the whole process group |
| Stealing the API key | child env is rebuilt from scratch (no `ANTHROPIC_API_KEY`); tested in `test_child_does_not_see_secrets` |
| Network exfiltration | HTTP(S) proxy env points at a dead port (best effort; not a firewall) |
| Damaging the server | runs on a temp copy; Docker image runs as a non-root user |
| Prompt injection in repo files | system prompt says file content is untrusted data; the agent has no tool that reaches outside the workspace |
| Spending my API credits | live mode needs a key on the server and optionally an access code; concurrent-run cap |

What I'd add for real multi-tenant production: one container or microVM (gVisor, Firecracker) per run with
networking disabled, a read-only root filesystem, and seccomp; a job queue (Redis/Celery or a cloud queue)
instead of an in-process thread pool; Postgres for runs.

## Design trade-offs you can discuss

- **Polling vs. SSE/WebSockets**: polling with `?since=N` only sends new events, is simple, works behind any
  proxy and on Render's free tier. SSE would cut latency; it's listed as a next step.
- **Threads vs. async**: the agent does blocking work (subprocess, SDK calls), so a `ThreadPoolExecutor` with a
  size limit is simpler than async and gives natural back-pressure (HTTP 429 when busy).
- **In-memory run store**: fine for a demo, bounded to 100 runs. A restart loses history.
- **Context growth**: tool output is clipped (16k chars to the model, 6k to the UI). For long tasks I'd add
  context editing or compaction.
- **Diffs**: snapshot all text files at the start, `difflib.unified_diff` at the end; the frontend parses the
  unified diff into numbered lines (tested in `frontend/src/diff.test.ts`).

## Testing strategy

- Unit: path safety, zip-slip, edit uniqueness, diff output, sandbox timeout/memory/secret isolation.
- Agent: each sample solved end to end in demo mode, and the original sample files are never modified.
- Claude adapter: a fake client replays a realistic conversation (thinking block, parallel tool calls,
  refusal, step limit). The test checks request parameters and that parallel results go back in one message.
- API: FastAPI `TestClient` covers the run lifecycle, access code, uploads off, SPA static serving.
- CI: ruff + pytest on Python 3.11 to 3.13, frontend type-check + unit tests + build, Docker build plus a full
  agent run inside the container.

## Numbers to remember

- 8 tools, 3 sample repos, 25-step default limit, 20 s test timeout, 512 MB memory cap.
- 36 backend tests + 3 frontend tests.
- Demo run on the calculator sample: 9 agent steps, about 4 seconds, 3 failing tests to 7 passing.

## Questions to expect

- *How would you evaluate the agent?* A benchmark of repos with failing tests (like a mini SWE-bench): pass rate,
  steps, tokens and cost per solved task; track it in CI when prompts or models change.
- *What if the model edits the tests to make them pass?* The prompt forbids it, the UI shows the diff, and
  the demo tests assert no test file changes. A stricter version would reject edits under `tests/`.
- *How do you stop it looping forever?* A hard step limit (25 by default), a timeout on every test run, and
  a cap on concurrent runs. A run that never reaches a passing test run is marked failed.
