/**
 * Apply the configured rules on top of the built-in ones. First match wins: built-in block,
 * `deny`, `ask`, `allow`, built-in confirmation, allowed.
 */
import { resolve } from "node:path";
import { globToRegExp, type Rule, type Rules } from "./config.ts";
import { type Context, type Decision, decide, expand, inspect, places, type Ran } from "./rules.ts";

const SHELL_TOOLS = new Set(["bash", "powershell"]);
const READ_ONLY = new Set(["read", "grep", "find", "ls"]);
/** Programs whose argument is a script the rules cannot follow. */
const SCRIPT_RUNNERS = new Set([
  ...["bash", "sh", "zsh", "dash", "ksh", "pwsh", "powershell", "cmd"],
  ...["eval", "invoke-expression", "iex"],
]);

/** `data/raw/**` against resolved paths, links followed. `**` crosses folders, `*` does not. */
export function pathMatches(pattern: string, path: string, context: Context): boolean {
  const anywhere = pattern.startsWith("**/");
  const written = anywhere ? pattern.slice(3) : expand(pattern, context);
  const parts = (anywhere ? written : resolve(context.cwd, written))
    .replaceAll("\\", "/")
    .split("/");
  const wild = parts.findIndex((part) => /[*?]/.test(part));
  const fixed = (wild < 0 ? parts : parts.slice(0, wild)).join("/");
  const rest = wild < 0 ? [] : parts.slice(wild);
  // The part before the first wildcard may be a link.
  const heads = anywhere ? [fixed.toLowerCase()] : places(fixed || "/", context);
  const tail = places(path, context);
  return heads.some((head) => {
    const glob = anywhere ? written : [head.replace(/\/$/, ""), ...rest].join("/");
    // One pass: what a token is replaced with must not be read as a token again.
    const source = glob
      .toLowerCase()
      .replace(/[.+^${}()|[\]\\]/g, "\\$&")
      .replace(/\/\*\*$|\*\*\/|\*\*|\*|\?/g, (token) => {
        if (token === "/**") return "(?:/[\\s\\S]*)?";
        if (token === "**/") return "(?:[\\s\\S]*/)?";
        if (token === "**") return "[\\s\\S]*";
        return token === "*" ? "[^/]*" : "[^/]";
      });
    const exact = new RegExp(`^${anywhere ? "(?:[\\s\\S]*/)?" : ""}${source}$`);
    return tail.some((p) => exact.test(p));
  });
}

/** The spellings of a command that a `deny` or `ask` pattern is tried on. */
function forms(command: Ran): string[] {
  const all = [command.words, [command.name, ...command.args]];
  if (command.name === "git") {
    let i = 0;
    while (command.args[i]?.startsWith("-")) {
      i += /^(-C|-c|--git-dir|--work-tree|--namespace)$/.test(command.args[i] as string) ? 2 : 1;
    }
    all.push(["git", ...command.args.slice(i)]);
  }
  // `--target=prod` also reads as `--target prod`.
  const split = all.map((words) =>
    words.flatMap((w) => /^(--[\w-]+)=(.*)$/.exec(w)?.slice(1) ?? w),
  );
  return [...all, ...split].map((words) => words.join(" "));
}

/** Whether a `deny` or `ask` rule applies to this call. */
function restricts(
  rule: Rule,
  tool: string,
  input: Record<string, unknown>,
  commands: Ran[],
  context: Context,
): boolean {
  const { pattern } = rule;
  const named = globToRegExp(rule.tool);
  const covers = (name: string) =>
    named.test(name) || (rule.tool === "write" && name === "edit" && pattern !== undefined);

  if (pattern === undefined) return named.test(tool) || (rule.tool === "write" && tool === "edit");
  if (SHELL_TOOLS.has(rule.tool)) {
    // A `bash` rule also covers PowerShell.
    if (tool !== rule.tool && !(rule.tool === "bash" && tool === "powershell")) return false;
    const glob = globToRegExp(pattern);
    return commands.some((command) => forms(command).some((form) => glob.test(form)));
  }
  const reading = rule.tool === "read" || rule.tool === "grep";
  if (SHELL_TOOLS.has(tool)) {
    if (rule.tool === "grep") return false;
    return commands.some((command) =>
      (reading ? command.reads : command.writes).some(
        (path) => path !== "" && pathMatches(pattern, path, context),
      ),
    );
  }
  const searched = rule.tool === "read" && tool === "grep";
  const path = typeof input.path === "string" ? input.path : "";
  return (covers(tool) || searched) && path !== "" && pathMatches(pattern, path, context);
}

/** Whether the `allow` rules cover all of this call. */
function allowed(rules: Rule[], tool: string, line: string, commands: Ran[]): boolean {
  const mine = rules.filter((r) => r.list === "allow" && globToRegExp(r.tool).test(tool));
  if (!SHELL_TOOLS.has(tool)) return mine.some((r) => r.pattern === undefined);
  // Nothing hidden: no script for another shell, redirection, substitution or odd quoting.
  if (/\$'|<<|<\(/.test(line)) return false;
  const hidden = commands.some(
    (c) => c.depth > 0 || c.indirect || SCRIPT_RUNNERS.has(c.name) || c.redirected,
  );
  if (hidden) return false;
  const written = commands.filter((c) => !c.derived);
  return (
    written.length > 0 &&
    written.every((command) => {
      const whole = command.words.join(" ");
      const spellings = [whole, whole.replace(/^rtk /, "")];
      return mine.some((rule) => {
        const { pattern } = rule;
        // `sudo` is allowed only by a rule that names it.
        if (command.elevated && !/^(sudo|doas) /.test(pattern ?? "")) return false;
        if (pattern === undefined) return true;
        const glob = globToRegExp(pattern);
        return spellings.some((s) => glob.test(s));
      });
    })
  );
}

const named = (rule: Rule) => `${rule.list} rule \`${rule.text}\`, ${rule.source} file`;

export function judge(
  tool: string,
  input: Record<string, unknown>,
  context: Context,
  set: Rules,
): Decision {
  const builtin = decide(tool, input, context);
  if (builtin.action === "block") return builtin;

  const readOnly =
    READ_ONLY.has(tool) ||
    (tool.startsWith("mcp__") &&
      context.annotations?.readOnlyHint === true &&
      !context.annotations.destructiveHint);
  if (set.errors.length && !readOnly) {
    return { action: "block", reason: `invalid rules file, ${set.errors.join("; ")}` };
  }
  if (!set.rules.length) return builtin;

  const line = SHELL_TOOLS.has(tool) && typeof input.command === "string" ? input.command : "";
  const commands = line ? inspect(line, tool === "powershell", context) : [];
  for (const list of ["deny", "ask"] as const) {
    const rule = set.rules.find(
      (r) => r.list === list && restricts(r, tool, input, commands, context),
    );
    if (rule) return { action: list === "deny" ? "block" : "confirm", reason: named(rule) };
  }
  if (builtin.action === "confirm" && allowed(set.rules, tool, line, commands)) {
    return { action: "allow", reason: "" };
  }
  return builtin;
}
