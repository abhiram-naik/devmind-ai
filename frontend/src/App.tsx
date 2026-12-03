import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { DiffViewer } from "./components/DiffViewer";
import { Icon } from "./components/Icons";
import { TestPanel } from "./components/TestPanel";
import { Timeline } from "./components/Timeline";
import type { Run, Sample, ServerConfig } from "./types";
import { useRun } from "./useRun";

type Mode = "demo" | "claude";
type Source = "sample" | "upload";

const REPO_URL = "https://github.com/abhiram-naik/devmind-ai";

export default function App() {
  const [config, setConfig] = useState<ServerConfig | null>(null);
  const [samples, setSamples] = useState<Sample[] | null>(null);
  const [sampleId, setSampleId] = useState("");
  const [mode, setMode] = useState<Mode>("demo");
  const [source, setSource] = useState<Source>("sample");
  const [task, setTask] = useState("");
  const [accessCode, setAccessCode] = useState("");
  const [upload, setUpload] = useState<File | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [preview, setPreview] = useState<{ path: string; content: string } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const { run, error: pollError } = useRun(runId);
  const workspaceRef = useRef<HTMLElement>(null);

  useEffect(() => {
    Promise.all([api.config(), api.samples()])
      .then(([c, s]) => {
        setConfig(c);
        setSamples(s);
        if (s.length) {
          setSampleId(s[0].id);
          setTask(s[0].task);
        }
      })
      .catch((e: Error) => {
        setSamples([]);
        setLoadError(e.message);
      });
  }, []);

  const sample = useMemo(() => samples?.find((s) => s.id === sampleId), [samples, sampleId]);
  const running = run?.status === "queued" || run?.status === "running";
  const liveReady = !!config?.live_enabled;

  function pickSample(s: Sample) {
    setSampleId(s.id);
    setTask(s.task);
    setPreview(null);
    setSource("sample");
  }

  async function openFile(path: string) {
    if (!sample) return;
    if (preview?.path === path) return setPreview(null);
    try {
      setPreview(await api.sampleFile(sample.id, path));
    } catch {
      setPreview(null);
    }
  }

  async function start() {
    setStartError(null);
    setStarting(true);
    try {
      const r =
        mode === "claude" && source === "upload" && upload
          ? await api.startUploadRun(upload, task, accessCode)
          : await api.startRun({
              sample_id: sampleId,
              mode,
              task: mode === "claude" ? task : undefined,
              access_code: accessCode || undefined,
            });
      setRunId(r.id);
      if (window.innerWidth < 960) {
        setTimeout(() => document.querySelector(".results")?.scrollIntoView({ behavior: "smooth" }), 100);
      }
    } catch (e) {
      setStartError((e as Error).message);
    } finally {
      setStarting(false);
    }
  }

  const scrollToWorkspace = () => workspaceRef.current?.scrollIntoView({ behavior: "smooth" });

  return (
    <>
      <header className="nav">
        <div className="container nav-inner">
          <a className="brand" href="#top">
            <span className="brand-mark">
              <Icon.Logo size={18} />
            </span>
            DevMind <span className="brand-ai">AI</span>
          </a>
          <nav className="nav-links">
            <a href="#how">How it works</a>
            <a href="#try">Try it</a>
            <a href="/api/docs" target="_blank" rel="noreferrer">
              <Icon.Book size={15} /> API
            </a>
            <a className="btn ghost sm" href={REPO_URL} target="_blank" rel="noreferrer">
              <Icon.Github size={15} /> GitHub
            </a>
          </nav>
        </div>
      </header>

      <section className="hero" id="top">
        <div className="container hero-inner">
          <span className="eyebrow">
            <span className="dot" /> Autonomous software-engineering agent
          </span>
          <h1>
            An AI engineer that fixes code
            <br />
            and <span className="grad">proves it with tests.</span>
          </h1>
          <p className="lead">
            Give DevMind a repository and a task. It plans, explores the code, reproduces the failure, edits files
            and re-runs the tests in a sandbox until they pass, and shows you every step.
          </p>
          <div className="hero-cta">
            <button className="btn primary lg" onClick={scrollToWorkspace}>
              <Icon.Play size={14} /> Run a live demo
            </button>
            <a className="btn ghost lg" href={REPO_URL} target="_blank" rel="noreferrer">
              <Icon.Github size={16} /> View source
            </a>
          </div>
          <div className="hero-stats">
            <div>
              <b>8</b>
              <span>agent tools</span>
            </div>
            <div>
              <b>Sandboxed</b>
              <span>CPU, memory &amp; time limits</span>
            </div>
            <div>
              <b>Claude</b>
              <span>tool use + adaptive thinking</span>
            </div>
            <div>
              <b>No key</b>
              <span>needed for demo mode</span>
            </div>
          </div>
        </div>
      </section>

      <section className="section" id="how">
        <div className="container">
          <h2 className="section-title">How it works</h2>
          <p className="section-sub">The same loop a human engineer follows, run by an LLM through safe tools.</p>
          <div className="how-grid">
            {HOW.map((h, i) => (
              <div className="how-card" key={h.title}>
                <div className="how-icon">{h.icon}</div>
                <div className="how-step">Step {i + 1}</div>
                <h3>{h.title}</h3>
                <p>{h.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section alt" id="try" ref={workspaceRef}>
        <div className="container">
          <h2 className="section-title">Try it</h2>
          <p className="section-sub">Pick a sample repository with failing tests and watch the agent work.</p>

          <div className="workspace">
            <aside className="card config">
              {loadError && (
                <div className="alert">
                  <Icon.Alert size={16} /> Could not reach the API: {loadError}
                </div>
              )}

              <div className="field">
                <label className="field-label">
                  <span className="num">1</span> Repository
                </label>
                <div className="samples">
                  {samples === null
                    ? [0, 1, 2].map((i) => <div key={i} className="skeleton sample-skel" />)
                    : samples.map((s) => (
                        <button
                          key={s.id}
                          className={`sample ${s.id === sampleId && source === "sample" ? "active" : ""}`}
                          onClick={() => pickSample(s)}
                          disabled={running}
                        >
                          <span className="sample-radio" />
                          <span className="sample-text">
                            <strong>{s.title}</strong>
                            <span>{s.description}</span>
                          </span>
                        </button>
                      ))}
                </div>
                {sample && source === "sample" && (
                  <div className="files">
                    {sample.files.map((f) => (
                      <button
                        key={f}
                        className={`chip ${preview?.path === f ? "active" : ""}`}
                        onClick={() => openFile(f)}
                      >
                        <Icon.File size={12} /> {f}
                      </button>
                    ))}
                  </div>
                )}
                {preview && (
                  <div className="code-preview">
                    <div className="code-preview-head mono">{preview.path}</div>
                    <pre>{preview.content}</pre>
                  </div>
                )}
              </div>

              <div className="field">
                <label className="field-label">
                  <span className="num">2</span> Agent brain
                </label>
                <div className="seg">
                  <button className={mode === "demo" ? "on" : ""} onClick={() => setMode("demo")} disabled={running}>
                    <b>Demo</b>
                    <small>scripted decisions, real tools</small>
                  </button>
                  <button
                    className={mode === "claude" ? "on" : ""}
                    onClick={() => setMode("claude")}
                    disabled={running || !liveReady}
                    title={liveReady ? "" : "This server has no ANTHROPIC_API_KEY configured"}
                  >
                    <b>
                      {!liveReady && <Icon.Lock size={12} />} Live · Claude
                    </b>
                    <small>{liveReady ? config?.model : "not enabled on this server"}</small>
                  </button>
                </div>
                <p className="hint">
                  {mode === "demo"
                    ? "Demo mode needs no API key. Decisions follow a pre-written script per sample, but every file read, edit and pytest run really happens in the sandbox."
                    : "Claude decides every step itself through tool use. Each run uses API credits."}
                </p>
                {mode === "claude" && config?.live_requires_code && (
                  <input
                    className="input"
                    type="password"
                    placeholder="Access code"
                    value={accessCode}
                    onChange={(e) => setAccessCode(e.target.value)}
                  />
                )}
                {mode === "claude" && config?.uploads_enabled && (
                  <div className="upload">
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={source === "upload"}
                        onChange={(e) => setSource(e.target.checked ? "upload" : "sample")}
                      />
                      Use my own repo (.zip, Python + pytest, max 2 MB)
                    </label>
                    {source === "upload" && (
                      <label className="dropzone">
                        <Icon.Upload size={16} />
                        {upload ? upload.name : "Choose a .zip file"}
                        <input
                          type="file"
                          accept=".zip"
                          onChange={(e) => setUpload(e.target.files?.[0] ?? null)}
                          hidden
                        />
                      </label>
                    )}
                  </div>
                )}
              </div>

              <div className="field">
                <label className="field-label" htmlFor="task">
                  <span className="num">3</span> Task
                </label>
                <textarea
                  id="task"
                  className="input"
                  rows={4}
                  value={task}
                  onChange={(e) => setTask(e.target.value)}
                  readOnly={mode === "demo"}
                  disabled={running}
                />
                {mode === "demo" && <p className="hint">In demo mode the task is fixed for each sample.</p>}
              </div>

              <button
                className="btn primary block lg"
                onClick={start}
                disabled={running || starting || !sampleId || (source === "upload" && !upload)}
              >
                {running ? (
                  <>
                    <span className="spinner light" /> Agent is working…
                  </>
                ) : starting ? (
                  "Starting…"
                ) : (
                  <>
                    <Icon.Play size={13} /> Run agent
                  </>
                )}
              </button>
              {startError && (
                <div className="alert">
                  <Icon.Alert size={16} /> {startError}
                </div>
              )}
            </aside>

            <div className="results">
              {pollError && (
                <div className="alert">
                  <Icon.Alert size={16} /> {pollError}
                </div>
              )}
              {!run && !pollError && <EmptyResults />}
              {run && <RunView run={run} running={running} />}
            </div>
          </div>
        </div>
      </section>

      <section className="section">
        <div className="container">
          <h2 className="section-title">Built for safety</h2>
          <p className="section-sub">The agent runs code it wrote itself, so every layer assumes that code is hostile.</p>
          <div className="safety-grid">
            {SAFETY.map(([title, text]) => (
              <div className="safety" key={title}>
                <Icon.Shield size={18} />
                <div>
                  <b>{title}</b>
                  <p>{text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="footer">
        <div className="container footer-inner">
          <span className="brand small">
            <span className="brand-mark">
              <Icon.Logo size={14} />
            </span>
            DevMind AI
          </span>
          <span className="muted">FastAPI · Claude API · React + TypeScript · Docker</span>
          <a href={REPO_URL} target="_blank" rel="noreferrer">
            Source on GitHub
          </a>
        </div>
      </footer>
    </>
  );
}

const HOW = [
  { icon: <Icon.Map size={20} />, title: "Plan", text: "Writes a short plan before touching any code." },
  { icon: <Icon.Search size={20} />, title: "Explore", text: "Lists, reads and searches files through path-checked tools." },
  { icon: <Icon.Beaker size={20} />, title: "Reproduce", text: "Runs pytest in a sandbox to see exactly what fails." },
  { icon: <Icon.Edit size={20} />, title: "Edit", text: "Makes small, exact edits. You see a live diff." },
  { icon: <Icon.Loop size={20} />, title: "Verify", text: "Re-runs the tests and iterates until they pass." },
];

const SAFETY: [string, string][] = [
  ["No shell access", "The only command the agent can run is the test suite. It can't choose a command."],
  ["Resource limits", "CPU time, memory, processes and file size are capped; runaway tests are killed."],
  ["No secrets", "Tests run with a clean environment: no API keys, no real proxy, a throwaway home folder."],
  ["Locked to the repo", "Absolute paths, '..' and symlinks are rejected; each run works on a temporary copy."],
];

function EmptyResults() {
  return (
    <div className="card empty-state">
      <div className="empty-art">
        <Icon.Bot size={28} />
      </div>
      <h3>Ready when you are</h3>
      <p>
        Choose a repository on the left and press <b>Run agent</b>. Its plan, every tool call, the test results
        before and after, and the final diff will appear here as it works.
      </p>
      <div className="empty-flow">
        {["Plan", "Explore", "Test", "Edit", "Verify"].map((s, i) => (
          <span key={s}>
            {s}
            {i < 4 && <Icon.Chevron size={12} />}
          </span>
        ))}
      </div>
    </div>
  );
}

function RunView({ run, running }: { run: Run; running: boolean }) {
  const elapsed = ((run.finished_at ?? Date.now() / 1000) - run.created_at).toFixed(1);
  const after = run.tests_after ?? run.tests_before;
  const done = run.status === "succeeded";
  return (
    <>
      {(run.summary || run.error) && (
        <div className={`banner ${done ? "ok" : "bad"}`}>
          <span className="banner-icon">{done ? <Icon.Check size={18} /> : <Icon.Alert size={18} />}</span>
          <div>
            <b>{run.error ? "Run failed" : done ? "Task complete: all tests pass" : "Task not finished"}</b>
            <p>{run.error || run.summary}</p>
          </div>
        </div>
      )}

      <div className="stats">
        <div className="stat">
          <span className="stat-label">Status</span>
          <span className={`status ${run.status}`}>
            {running && <span className="spinner tiny" />}
            {run.status}
          </span>
        </div>
        <div className="stat">
          <span className="stat-label">
            <Icon.Steps size={13} /> Steps
          </span>
          <b>{run.steps}</b>
        </div>
        <div className="stat">
          <span className="stat-label">
            <Icon.Clock size={13} /> Time
          </span>
          <b>{elapsed}s</b>
        </div>
        <div className="stat">
          <span className="stat-label">
            <Icon.Beaker size={13} /> Tests
          </span>
          <b>{after ? `${after.passed}/${after.passed + after.failed + after.errors}` : "—"}</b>
        </div>
        <div className="stat">
          <span className="stat-label">Brain</span>
          <b>{run.mode === "demo" ? "Demo" : "Claude"}</b>
        </div>
      </div>

      <div className="run-grid">
        <div className="card">
          <div className="card-head">
            <h3>Agent steps</h3>
            <span className="muted small">click a step for details</span>
          </div>
          <Timeline events={run.events} running={running} />
        </div>
        <div className="side-stack">
          <div className="card">
            <div className="card-head">
              <h3>Plan</h3>
            </div>
            {run.plan.length ? (
              <ol className="plan">
                {run.plan.map((p, i) => (
                  <li key={i} className={done ? "done" : ""}>
                    <span className="plan-dot">{done ? <Icon.Check size={11} /> : i + 1}</span>
                    {p}
                  </li>
                ))}
              </ol>
            ) : (
              <div className="skeleton-lines">
                <div className="skeleton" />
                <div className="skeleton" />
                <div className="skeleton short" />
              </div>
            )}
          </div>
          <div className="card">
            <div className="card-head">
              <h3>Tests</h3>
            </div>
            <TestPanel before={run.tests_before} after={run.tests_after} />
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-head">
          <h3>Changes</h3>
          {run.changed_files.length > 0 && (
            <span className="muted small">
              {run.changed_files.length} file{run.changed_files.length > 1 ? "s" : ""} changed
            </span>
          )}
        </div>
        <DiffViewer diff={run.diff} />
      </div>
    </>
  );
}
