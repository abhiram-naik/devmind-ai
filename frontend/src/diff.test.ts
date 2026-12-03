import { describe, expect, it } from "vitest";
import { displayPath, parseUnifiedDiff } from "./diff";

const SAMPLE = `--- a/calc.py
+++ b/calc.py
@@ -14,2 +14,4 @@
 def average(values):
+    if not values:
+        raise ValueError("empty")
     return sum(values) / len(values)
@@ -20,1 +22,1 @@
-    return (new - old) / new * 100
+    return (new - old) / old * 100
--- /dev/null
+++ b/notes.txt
@@ -0,0 +1,1 @@
+hello
`;

describe("parseUnifiedDiff", () => {
  const files = parseUnifiedDiff(SAMPLE);

  it("splits files and counts changes", () => {
    expect(files).toHaveLength(2);
    expect(files[0].newPath).toBe("calc.py");
    expect([files[0].added, files[0].removed]).toEqual([3, 1]);
    expect(displayPath(files[1])).toBe("notes.txt");
    expect(files[1].oldPath).toBe("/dev/null");
  });

  it("numbers lines from hunk headers", () => {
    const lines = files[0].lines;
    expect(lines[0].kind).toBe("hunk");
    expect(lines[1]).toMatchObject({ kind: "ctx", oldNo: 14, newNo: 14 });
    expect(lines[2]).toMatchObject({ kind: "add", newNo: 15 });
    const del = lines.find((l) => l.kind === "del");
    expect(del).toMatchObject({ oldNo: 20 });
  });

  it("returns nothing for an empty diff", () => {
    expect(parseUnifiedDiff("")).toEqual([]);
  });
});
