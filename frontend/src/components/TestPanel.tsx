import type { TestRun } from "../types";
import { Icon } from "./Icons";

function Box({ label, t }: { label: string; t: TestRun | null }) {
  if (!t) {
    return (
      <div className="tbox empty">
        <div className="tbox-label">{label}</div>
        <div className="tbox-big muted">—</div>
        <div className="tbox-sub">not run yet</div>
      </div>
    );
  }
  const failing = t.failed + t.errors;
  const total = t.passed + failing || 1;
  return (
    <div className={`tbox ${t.ok ? "ok" : "bad"}`}>
      <div className="tbox-label">{label}</div>
      <div className="tbox-big">
        {t.ok ? <Icon.Check size={20} /> : <Icon.X size={20} />}
        {t.timed_out ? "Timeout" : t.ok ? "Passing" : "Failing"}
      </div>
      <div className="tbar">
        <span className="tbar-pass" style={{ width: `${(t.passed / total) * 100}%` }} />
      </div>
      <div className="tbox-sub">
        {t.passed} passed · {failing} failing · {t.duration_s}s
      </div>
    </div>
  );
}

export function TestPanel({ before, after }: { before: TestRun | null; after: TestRun | null }) {
  const latest = after ?? before;
  return (
    <div>
      <div className="tests-row">
        <Box label="Before" t={before} />
        <Box label="After" t={after} />
      </div>
      {latest && (
        <details className="raw">
          <summary>
            <Icon.Chevron size={14} className="tl-chev" /> pytest output ({after ? "latest run" : "first run"})
          </summary>
          <pre>{latest.output}</pre>
        </details>
      )}
    </div>
  );
}
