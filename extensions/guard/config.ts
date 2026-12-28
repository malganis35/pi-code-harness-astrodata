/**
 * The user's and the project's rules: `harness.json` in Pi's agent folder and in `.pi/`.
 *
 * A project file can only tighten. A new `allow` rule counts once the user has seen it.
 */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { type Hook, parseHooks } from "../hooks/schema.ts";
import { decide } from "./rules.ts";

export type List = "allow" | "ask" | "deny";
export type Source = "user" | "project";
export interface Rule {
  list: List;
  source: Source;
  /** As written in the file. */
  text: string;
  /** Tool name, which may hold `*`. */
  tool: string;
  pattern?: string | undefined;
}
export interface Rules {
  rules: Rule[];
  /** `allow` entries of the project file, which have no effect. */
  ignored: string[];
  errors: string[];
  /** The `hooks` list of one file, run by the hooks extension. */
  hooks?: Hook[];
}

export const NO_RULES: Rules = { rules: [], ignored: [], errors: [] };
const LISTS: List[] = ["allow", "ask", "deny"];
/** Tools whose rules may name a command or a path. */
const WITH_PATTERN = new Set(["bash", "powershell", "read", "write", "edit", "grep"]);
/** Calls an `allow` should not silence without the user knowing. */
const PROBES = ["rm -rf x", "git reset --hard", "git push --force", "sudo rm -rf x"];

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

function parseRule(text: unknown): { tool: string; pattern?: string | undefined } {
  const found = typeof text === "string" ? /^([\w.*-]+)(?:\(([\s\S]+)\))?$/.exec(text) : null;
  if (!found) throw new Error(`not a rule: ${JSON.stringify(text)}`);
  const [, tool = "", pattern] = found;
  if (pattern !== undefined && !WITH_PATTERN.has(tool)) {
    throw new Error(`${tool} takes no pattern: ${String(text)}`);
  }
  return { tool, pattern };
}

function onlyKeys(value: Record<string, unknown>, allowed: string[]): void {
  const unknown = Object.keys(value).find((key) => !allowed.includes(key));
  if (unknown !== undefined) throw new Error(`unknown key "${unknown}"`);
}

export function parseRules(text: string, source: Source, file = "harness.json"): Rules {
  try {
    const data: unknown = JSON.parse(text.replace(/^\ufeff/, ""));
    if (!isObject(data)) throw new Error("not a JSON object");
    onlyKeys(data, ["permissions", "hooks"]);
    const hooks = parseHooks(data.hooks ?? []);
    const permissions = data.permissions ?? {};
    if (!isObject(permissions)) throw new Error("permissions: not an object");
    onlyKeys(permissions, LISTS);
    const found: Rules = { rules: [], ignored: [], errors: [], hooks };
    for (const list of LISTS) {
      const entries = permissions[list] ?? [];
      if (!Array.isArray(entries)) throw new Error(`${list}: not a list`);
      for (const entry of entries) {
        const rule = { list, source, text: String(entry), ...parseRule(entry) };
        if (source === "project" && list === "allow") found.ignored.push(rule.text);
        else found.rules.push(rule);
      }
    }
    return found;
  } catch (error) {
    const message = `${file}: ${error instanceof Error ? error.message : String(error)}`;
    return { rules: [], ignored: [], errors: [message] };
  }
}

export interface Where {
  agentDir: string;
  cwd: string;
  /** Whether the project file is read. */
  trusted: boolean;
}

export function ruleFiles({ agentDir, cwd }: Where): Record<Source, string> {
  return { user: join(agentDir, "harness.json"), project: join(cwd, ".pi", "harness.json") };
}

export function loadRules(where: Where): Rules & { where: Where } {
  const all: Rules = { rules: [], ignored: [], errors: [] };
  const files = ruleFiles(where);
  for (const source of ["user", "project"] as const) {
    const file = files[source];
    if ((source === "project" && !where.trusted) || !existsSync(file)) continue;
    let found: Rules;
    try {
      found = parseRules(readFileSync(file, "utf8"), source, file);
    } catch (error) {
      found = { rules: [], ignored: [], errors: [`${file}: cannot be read (${String(error)})`] };
    }
    all.rules.push(...found.rules);
    all.ignored.push(...found.ignored);
    all.errors.push(...found.errors);
  }
  return { ...all, where };
}

/** What one file held the last time the user saw it. */
interface Seen {
  allow: string[];
  restrict: string[];
}

function readStore(file: string): Record<string, Seen> {
  try {
    const data: unknown = JSON.parse(readFileSync(file, "utf8"));
    return isObject(data) ? (data as Record<string, Seen>) : {};
  } catch {
    return {};
  }
}

/** Compare the files with what the user saw before. */
export function pending(found: Rules & { where: Where }, agentDir: string) {
  const file = join(agentDir, "harness-accepted.json");
  const store = readStore(file);
  const files = ruleFiles(found.where);
  const allow: string[] = [];
  const removed: string[] = [];
  const next: Record<string, Seen> = { ...store };
  for (const source of ["user", "project"] as const) {
    const path = files[source];
    // A file that is not read, or not understood, keeps what was stored for it.
    if (source === "project" && !found.where.trusted) continue;
    if (found.errors.some((error) => error.startsWith(path))) continue;
    const mine = found.rules.filter((rule) => rule.source === source);
    const before = store[path];
    const now: Seen = {
      allow: mine.filter((r) => r.list === "allow").map((r) => r.text),
      restrict: mine.filter((r) => r.list !== "allow").map((r) => `${r.list} ${r.text}`),
    };
    allow.push(...now.allow.filter((text) => !before?.allow.includes(text)));
    const gone = (before?.restrict ?? []).filter((text) => !now.restrict.includes(text));
    removed.push(...gone.map((text) => `${text} (${source})`));
    if (before || now.allow.length || now.restrict.length) next[path] = now;
  }
  const without = (texts: string[]): Rules => ({
    rules: found.rules.filter((r) => r.list !== "allow" || !texts.includes(r.text)),
    ignored: found.ignored,
    errors: found.errors,
  });
  return {
    allow,
    removed,
    /** The rules that apply while the new `allow` entries wait. */
    waiting: without(allow),
    /** Store what the user has now seen, and give the rules that apply. */
    settle(accept: boolean): Rules {
      if (!accept) {
        for (const entry of Object.values(next)) {
          entry.allow = entry.allow.filter((text) => !allow.includes(text));
        }
      }
      if (Object.keys(next).length) writeFileSync(file, `${JSON.stringify(next, null, 2)}\n`);
      return without(accept ? [] : allow);
    },
  };
}

export function globToRegExp(glob: string): RegExp {
  const source = glob.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, "[\\s\\S]*");
  return new RegExp(`^${source}$`);
}

/** `allow` rules wide enough to lift a confirmation the user may not expect. */
export function broad(set: Rules): { rule: string; why: string }[] {
  const context = { cwd: "/", home: "/nowhere" };
  return set.rules
    .filter((rule) => rule.list === "allow")
    .flatMap((rule) => {
      if (rule.tool === "bash" || rule.tool === "powershell") {
        const hit = PROBES.filter((probe) => {
          if (probe.startsWith("sudo ") && !rule.pattern?.startsWith("sudo ")) return false;
          return rule.pattern === undefined || globToRegExp(rule.pattern).test(probe);
        }).filter((probe) => decide(rule.tool, { command: probe }, context).action === "confirm");
        return hit.length ? [{ rule: rule.text, why: `also allows: ${hit.join(", ")}` }] : [];
      }
      const many = rule.tool.startsWith("mcp") && /(__|^mcp_*)\*$/.test(rule.tool);
      return many ? [{ rule: rule.text, why: "also allows tools that write or delete" }] : [];
    });
}
