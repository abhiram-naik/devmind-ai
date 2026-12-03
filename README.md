# DevMind AI

**An autonomous software-engineering agent.** Give it a repository and a task ("the tests are failing, fix it"
or "implement this feature"), and it plans, explores the code, reproduces the problem, edits files, runs the
tests in a sandbox and iterates until they pass. A React UI shows every step live: the plan, each tool call and
its output, test results before and after, and a diff of the changes.

![CI](https://github.com/abhiram-naik/devmind-ai/actions/workflows/ci.yml/badge.svg)

**Live demo:** https://devmind-ai-7p75.onrender.com (free hosting: the first visit after a quiet period takes about a minute to wake up)

![DevMind AI landing page](docs/hero.png)

![An agent run: plan, step timeline, tests before and after](docs/run.png)

> The live demo runs in **demo mode** (no API key needed): the agent's decisions follow a pre-written script per
> sample repo, but every file read, edit and `pytest` run is real. With an `ANTHROPIC_API_KEY`, **live mode**
> lets Claude make every decision itself through tool use.

---

## Features

- **Agent loop with tool use**: `update_plan`, `list_files`, `read_file`, `search_code`, `edit_file`,
  `write_file`, `run_tests`, `finish`. Tool schemas are strict JSON Schema; bad calls come back to the model as
  errors it can correct instead of crashing the run.
- **Two interchangeable "brains"** behind one interface: Claude (Messages API, adaptive thinking, refusal
  fallback) and a deterministic demo brain. The tools, sandbox and UI are identical in both.
- **Sandboxed test runs**: fixed command only (`python -m pytest`), scrubbed environment (no API keys),
  CPU/memory/file-size/process limits via `setrlimit`, timeout with process-group kill, truncated output,
  non-root Docker user.
- **Safe workspace**: each run works on a temporary copy of the repo. All paths are checked: no absolute paths,
  no `..`, no symlinks. Zip uploads are checked for zip-slip, size and file count.
- **Live UI** (React + TypeScript): plan, step timeline with expandable outputs, reasoning summaries (live
  mode), before/after test panel, GitHub-style diff viewer.
- **Guard rails**: step limit, concurrent-run limit, optional access code so a public deployment can't spend
  your API credits, uploads off by default.
- **Tested**: 36 backend tests (workspace safety, sandbox limits, the agent loop with a fake Claude client,
  demo runs on every sample, API) + frontend unit tests, CI on Python 3.11 to 3.13, a type-checked UI build,
  and a Docker smoke test that runs a full agent task inside the container.

## Architecture

```
 React UI (Vite + TS)                         FastAPI (Python)
 ───────────────────                          ─────────────────────────────────────────────
 pick repo + task  ── POST /api/runs ──────▶  create Run, copy repo to temp Workspace
                                              thread pool ──▶ agent loop (devmind/agent.py)
 poll every 0.6 s  ── GET /api/runs/{id}       │   brain.next_turn(messages)      ◀── Claude API or DemoBrain
   ?since=N (only new events)                  │   for each tool call:
                                               │     execute_tool() ──▶ Workspace (path-checked file ops)
 plan / timeline /  ◀── JSON run state ───────  │                     └─▶ sandbox.run_tests() (subprocess + rlimits)
 tests / diff                                  │   append tool_results, repeat until finish / step limit
                                              diff = original snapshot vs. workspace (difflib)
```

| Path | What it does |
|---|---|
| `devmind/agent.py` | The loop: ask the brain for a turn, run tool calls, feed results back, stop on `finish` or the step limit |
| `devmind/tools.py` | Tool definitions (JSON Schema, `strict: true`) and the dispatcher |
| `devmind/workspace.py` | Temp copy of the repo, path safety, file ops, zip import, unified diff |
| `devmind/sandbox.py` | Runs pytest in a limited subprocess and parses the result |
| `devmind/llm/anthropic_brain.py` | Live mode: Claude via the Anthropic Python SDK |
| `devmind/llm/demo_brain.py` | Demo mode: scripted decisions that still react to real tool results |
| `devmind/samples/` | Three sample repos with failing tests (bug fixes + a test-driven feature) |
| `devmind/main.py` | REST API and static hosting of the built UI |
| `frontend/` | React + Vite + TypeScript UI |

## Run it locally

Requirements: Python 3.11+, Node 20+.

```bash
git clone https://github.com/abhiram-naik/devmind-ai.git
cd devmind-ai

# backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn devmind.main:app --reload                        # http://localhost:8000/api/docs

# frontend (second terminal)
cd frontend
npm install
npm run dev                                              # http://localhost:5173 (proxies /api to :8000)
```

Or build everything into one container:

```bash
docker build -t devmind-ai .
docker run -p 8000:8000 devmind-ai                      # UI + API on http://localhost:8000
```

### Live mode (Claude)

Live mode turns on when `ANTHROPIC_API_KEY` is set (get a key at https://platform.claude.com). The default
model is `claude-opus-5-5`; change it with `DEVMIND_MODEL`. All settings are listed in `.env.example`.

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export LIVE_ACCESS_CODE=choose-a-code   # optional, recommended on a public server
uvicorn devmind.main:app
```

## Tests

```bash
pytest                    # backend (36 tests)
ruff check .              # lint
cd frontend && npm test   # diff parser unit tests
npm run build             # type check + production build
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/config` | Which modes are available on this server |
| GET | `/api/samples` | Sample repositories and their tasks |
| GET | `/api/samples/{id}/files/{path}` | Read a sample file |
| POST | `/api/runs` | Start a run: `{"sample_id": "calculator", "mode": "demo"}` |
| POST | `/api/runs/upload` | Start a live run on an uploaded `.zip` (only if `ALLOW_UPLOADS=true`) |
| GET | `/api/runs/{id}?since=N` | Run state; `since` returns only events after N |

Interactive docs: `/api/docs`.

## Security notes

Running code an LLM wrote is risky, so the design assumes the code under test is hostile:

- the agent can't choose a shell command; the only executable action is the fixed pytest command
- the child process gets no secrets, a fake `HOME`, a dead HTTP proxy, and CPU/memory/process/file-size limits
- in Docker it runs as an unprivileged user
- uploads are disabled by default; live mode can require an access code

This is defence in depth for a portfolio demo, not a hard multi-tenant boundary. For production, each run
would get its own container or microVM (gVisor/Firecracker) with no network; see `INTERVIEW_NOTES.md`.

## Limitations and next steps

- Runs are kept in memory (they reset on restart); a database and a job queue would make them durable.
- Python + pytest repositories only; the sandbox could be extended with per-language runners.
- Next: GitHub URL import, opening a pull request with the diff, streaming with Server-Sent Events instead of
  polling, per-run containers.

## Tech stack

Python, FastAPI, Anthropic Python SDK (Claude tool use), pytest, React 19, TypeScript, Vite, Vitest, Docker,
GitHub Actions, Render.

## License

MIT
