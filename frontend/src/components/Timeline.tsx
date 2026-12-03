import { useEffect, useRef, type ReactNode } from "react";
import type { AgentEvent } from "../types";
import { Icon } from "./Icons";

/** Render `inline code` spans from agent text. */
function withCode(text: string): ReactNode[] {
  return text.split(/(`[^`]+`)/g).map((part, i) =>
    part.startsWith("`") && part.endsWith("`") && part.length > 1 ? <code key={i}>{part.slice(1, -1)}</code> : part,
  );
}

type ToolEv = Extract<AgentEvent, { type: "tool" }>;

const TOOL_META: Record<string, { icon: ReactNode; tone: string }> = {
  update_plan: { icon: <Icon.Map />, tone: "violet" },
  list_files: { icon: <Icon.Folder />, tone: "slate" },
  read_file: { icon: <Icon.File />, tone: "blue" },
  search_code: { icon: <Icon.Search />, tone: "blue" },
  edit_file: { icon: <Icon.Edit />, tone: "amber" },
  write_file: { icon: <Icon.Edit />, tone: "amber" },
  run_tests: { icon: <Icon.Beaker />, tone: "teal" },
  finish: { icon: <Icon.Flag />, tone: "green" },
};

function toolLabel(e: ToolEv): ReactNode {
  const path = typeof e.input.path === "string" ? <code>{e.input.path}</code> : null;
  switch (e.tool) {
    case "update_plan":
      return "Wrote the plan";
    case "list_files":
      return "Listed repository files";
    case "read_file":
      return <>Read {path}</>;
    case "search_code":
      return (
        <>
          Searched for <code>{String(e.input.pattern ?? "")}</code>
        </>
      );
    case "edit_file":
      return <>Edited {path}</>;
    case "write_file":
      return <>Wrote {path}</>;
    case "run_tests":
      return "Ran the test suite";
    case "finish":
      return "Finished the task";
    default:
      return e.tool;
  }
}

function ToolItem({ e, n }: { e: ToolEv; n: number }) {
  const meta = TOOL_META[e.tool] ?? { icon: <Icon.Steps />, tone: "slate" };
  const t = e.tests;
  return (
    <li className={`tl-item tone-${e.is_error ? "red" : meta.tone}`}>
      <span className="tl-node">{meta.icon}</span>
      <details className="tl-card">
        <summary>
          <span className="tl-n">#{n}</span>
          <span className="tl-title">{toolLabel(e)}</span>
          {t && (
            <span className={`badge ${t.ok ? "ok" : "bad"}`}>
              {t.timed_out ? "timed out" : `${t.passed} passed · ${t.failed + t.errors} failing`}
            </span>
          )}
          {e.is_error && <span className="badge bad">error</span>}
          <span className="tl-time">{e.duration_s.toFixed(2)}s</span>
          <Icon.Chevron className="tl-chev" size={14} />
        </summary>
        {e.tool === "edit_file" && !e.is_error ? (
          <div className="edit-preview">
            <pre className="minus">{String(e.input.old_str ?? "")}</pre>
            <pre className="plus">{String(e.input.new_str ?? "")}</pre>
          </div>
        ) : (
          <pre className="tl-output">{e.output}</pre>
        )}
      </details>
    </li>
  );
}

export function Timeline({ events, running }: { events: AgentEvent[]; running: boolean }) {
  const end = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (running) end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [events.length, running]);

  let toolNo = 0;
  return (
    <ol className="timeline">
      {events.map((e) => {
        switch (e.type) {
          case "tool":
            toolNo += 1;
            return <ToolItem key={e.seq} e={e} n={toolNo} />;
          case "message":
            return (
              <li key={e.seq} className="tl-item tone-violet note">
                <span className="tl-node small">
                  <Icon.Bot size={14} />
                </span>
                <p className="tl-say">{withCode(e.text)}</p>
              </li>
            );
          case "thinking":
            return (
              <li key={e.seq} className="tl-item tone-slate note">
                <span className="tl-node small">
                  <Icon.Brain size={14} />
                </span>
                <details className="tl-think">
                  <summary>Reasoning summary</summary>
                  <p>{e.text}</p>
                </details>
              </li>
            );
          case "status":
            return (
              <li key={e.seq} className="tl-status">
                {e.message}
              </li>
            );
        }
      })}
      {running && (
        <li className="tl-status working" ref={end}>
          <span className="spinner" /> Agent is working…
        </li>
      )}
    </ol>
  );
}
