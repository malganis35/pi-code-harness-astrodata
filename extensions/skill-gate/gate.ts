/**
 * The decisions of skill-gate: what a scan report means, what a skill folder contains, and what
 * was approved. Anything that cannot be read or checked counts as blocked.
 */
import { createHash } from "node:crypto";
import {
  existsSync,
  lstatSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  renameSync,
  writeFileSync,
} from "node:fs";
import { dirname, join, relative } from "node:path";

/** Scores up to ACTIVATE pass, up to CONFIRM need the user, above are blocked. */
export const ACTIVATE = 20;
export const CONFIRM = 50;

export type Verdict =
  | { action: "activate" | "confirm"; score: number; findings: string[] }
  | { action: "block"; reason: string; findings: string[] };

type Report = {
  risk_assessment?: { score?: unknown };
  analysis_completeness?: { is_complete?: unknown; total_components?: unknown };
  execution_successful?: unknown;
  issues?: unknown;
};

function describe(issues: unknown): string[] {
  if (!Array.isArray(issues)) return [];
  return issues.map((issue: Record<string, unknown>) =>
    [issue.id, issue.severity, issue.pattern].filter(Boolean).join(" "),
  );
}

export function verdict(code: number, text: string | undefined): Verdict {
  const block = (reason: string, findings: string[] = []): Verdict => ({
    action: "block",
    reason,
    findings,
  });
  let report: Report;
  try {
    report = JSON.parse(text ?? "") as Report;
  } catch {
    return block(`the scanner gave no readable report (exit ${code})`);
  }
  const findings = describe(report?.issues);
  const score = report?.risk_assessment?.score;
  const completeness = report?.analysis_completeness;
  if (typeof score !== "number" || !(score >= 0 && score <= 100)) {
    return block("the report has no score", findings);
  }
  if (score > CONFIRM) return block(`score ${score} of 100`, findings);
  if (code !== 0)
    return block(`the scanner failed or found a critical risk (exit ${code})`, findings);
  if (report.execution_successful !== true || completeness?.is_complete !== true) {
    return block("the scan is incomplete", findings);
  }
  if (!(Number(completeness.total_components) >= 1)) return block("nothing was scanned", findings);
  return { action: score <= ACTIVATE ? "activate" : "confirm", score, findings };
}

/** A digest of every file of a skill. Throws on a link: its target is outside what was scanned. */
export function fingerprint(dir: string): string {
  const hash = createHash("sha256");
  const walk = (current: string) => {
    for (const name of readdirSync(current).sort()) {
      const path = join(current, name);
      const stat = lstatSync(path);
      if (stat.isSymbolicLink()) throw new Error(`${relative(dir, path)} is a link`);
      if (stat.isDirectory()) walk(path);
      else {
        const content = readFileSync(path);
        const entry = [relative(dir, path).replaceAll("\\", "/"), content.length];
        hash.update(JSON.stringify(entry)).update(content);
      }
    }
  };
  if (lstatSync(dir).isSymbolicLink()) throw new Error("the folder is a link");
  walk(dir);
  return hash.digest("hex");
}

/** The folders that hold a SKILL.md under a skills folder. */
export function skillDirs(root: string): string[] {
  if (!existsSync(root)) return [];
  return readdirSync(root, { withFileTypes: true }).flatMap((entry) => {
    const path = join(root, entry.name);
    if (entry.name === "node_modules" || !(entry.isDirectory() || entry.isSymbolicLink()))
      return [];
    if (existsSync(join(path, "SKILL.md"))) return [path];
    return entry.isDirectory() ? skillDirs(path) : [];
  });
}

export type Entry = { hash?: string; score?: number; blocked?: boolean; date: string };
/** By skill folder. `undefined` when the file exists and cannot be read. */
export type Registry = Record<string, Entry> | undefined;

export function readRegistry(file: string): Registry {
  if (!existsSync(file)) return {};
  try {
    const data = JSON.parse(readFileSync(file, "utf8")) as unknown;
    return data && typeof data === "object" ? (data as Record<string, Entry>) : undefined;
  } catch {
    return undefined;
  }
}

export function writeRegistry(file: string, registry: Record<string, Entry>): void {
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(`${file}.tmp`, `${JSON.stringify(registry, null, 2)}\n`);
  renameSync(`${file}.tmp`, file);
}

export type Status = "approved" | "unchecked" | "blocked";

export function status(dir: string, registry: Registry): Status {
  if (!registry) return "blocked";
  const entry = registry[dir];
  if (!entry) return "unchecked";
  try {
    return !entry.blocked && entry.hash === fingerprint(dir) ? "approved" : "blocked";
  } catch {
    return "blocked";
  }
}
