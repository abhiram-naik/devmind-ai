import { useMemo } from "react";
import { displayPath, parseUnifiedDiff } from "../diff";
import { Icon } from "./Icons";

export function DiffViewer({ diff }: { diff: string }) {
  const files = useMemo(() => parseUnifiedDiff(diff), [diff]);
  if (!files.length) {
    return (
      <div className="empty-state compact">
        <Icon.Diff size={22} />
        <p>No code changes yet. Every edit the agent makes appears here as a diff.</p>
      </div>
    );
  }
  return (
    <div className="diff">
      {files.map((f) => {
        const total = f.added + f.removed || 1;
        return (
          <details className="diff-file" key={displayPath(f)} open>
            <summary className="diff-head">
              <Icon.Chevron size={14} className="tl-chev" />
              <Icon.File size={14} />
              <span className="mono">{displayPath(f)}</span>
              {f.oldPath === "/dev/null" && <span className="badge violet">new</span>}
              <span className="diff-stat">
                <span className="plus-t">+{f.added}</span>
                <span className="minus-t">−{f.removed}</span>
                <span className="diff-blocks" aria-hidden="true">
                  {Array.from({ length: 5 }, (_, i) => (
                    <i key={i} className={i < Math.round((f.added / total) * 5) ? "a" : "r"} />
                  ))}
                </span>
              </span>
            </summary>
            <div className="diff-scroll">
              <table className="diff-table">
                <tbody>
                  {f.lines.map((l, i) =>
                    l.kind === "hunk" ? (
                      <tr key={i} className="hunk">
                        <td colSpan={3}>{l.text}</td>
                      </tr>
                    ) : (
                      <tr key={i} className={l.kind}>
                        <td className="ln">{l.oldNo ?? ""}</td>
                        <td className="ln">{l.newNo ?? ""}</td>
                        <td className="code">
                          <span className="sign">{l.kind === "add" ? "+" : l.kind === "del" ? "−" : " "}</span>
                          {l.text}
                        </td>
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            </div>
          </details>
        );
      })}
    </div>
  );
}
