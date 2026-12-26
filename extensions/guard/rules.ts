/**
 * Decides whether a tool call is allowed, needs confirmation, or is blocked.
 *
 * This is an accident filter, not a sandbox: it reads the text of a command. A script, a
 * variable or an encoded string gets past it. See docs/guard.md.
 */
import { realpathSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export type Action = "allow" | "confirm" | "block";
export interface Decision {
  action: Action;
  reason: string;
}
export interface Context {
  cwd: string;
  home: string;
  annotations?: { readOnlyHint?: boolean; destructiveHint?: boolean } | undefined;
}

const ALLOW: Decision = { action: "allow", reason: "" };
const block = (reason: string): Decision => ({ action: "block", reason });
const confirm = (reason: string): Decision => ({ action: "confirm", reason });

// ---- protected paths ----

const SECRET_NAMES = [
  /^\.env(\.(?!(example|sample|template|dist)$)[^/]*)?$/,
  /^(mcp-)?auth\.json$/,
  /^id_(rsa|dsa|ecdsa|ed25519)(_sk)?$/,
  /\.(pem|key|p12|pfx)$/,
];
/** Names a wildcard is tested against: `.e*` or `id_*` must not slip through. */
const GLOB_SAMPLES = [".env", ".env.local", "auth.json", "id_rsa", "id_ed25519"];

function expand(raw: string, context: Context): string {
  let path = raw.replace(/^@/, "");
  if (path.startsWith("file://")) {
    try {
      path = fileURLToPath(path);
    } catch {
      path = path.slice("file://".length);
    }
  }
  path = path.replace(/^(~|\$\{?HOME\}?|\$env:(USERPROFILE|HOME)|%USERPROFILE%)(?=$|[/\\])/i, "~");
  path = path.replaceAll("\\", "/");
  return path === "~" || path.startsWith("~/") ? join(context.home, path.slice(1)) : path;
}

/** The path as written and, when it exists, where its links really lead. Lower case, `/`. */
function places(raw: string, context: Context): string[] {
  const written = resolve(context.cwd, expand(raw, context));
  const all = [written];
  let existing = written;
  const rest: string[] = [];
  while (existing !== dirname(existing)) {
    try {
      all.push(join(realpathSync(existing), ...rest));
      break;
    } catch {
      rest.unshift(basename(existing));
      existing = dirname(existing);
    }
  }
  return all.map((p) => p.replaceAll("\\", "/").toLowerCase());
}

function inside(path: string, folder: string, context: Context): boolean {
  return places(folder, context).some((f) => path === f || path.startsWith(`${f}/`));
}

function globMatches(glob: string, name: string): boolean {
  const source = glob.replace(/[.+^${}()|\\]/g, "\\$&").replace(/\*/g, ".*");
  try {
    return new RegExp(`^${source.replace(/\?/g, ".")}$`).test(name);
  } catch {
    return false;
  }
}

function isSecret(raw: string, context: Context): boolean {
  return places(raw, context).some((path) => {
    const name = basename(path);
    if (name.endsWith(".pub")) return false;
    if (inside(path, join(context.home, ".ssh"), context)) {
      return path !== places(join(context.home, ".ssh"), context)[0];
    }
    // A wildcard counts only after two literal characters: `*` alone does not expand to dot files.
    if (/^[^*?[]{2,}.*[*?[]/.test(name)) return GLOB_SAMPLES.some((s) => globMatches(name, s));
    return SECRET_NAMES.some((pattern) => pattern.test(name));
  });
}

function isNoWrite(raw: string, context: Context): boolean {
  return (
    isSecret(raw, context) ||
    places(raw, context).some(
      (path) => /(^|\/)\.git(\/|$)/.test(path) || inside(path, join(context.home, ".ssh"), context),
    )
  );
}

// ---- shell commands ----

interface Command {
  words: string[];
  /** Targets of `>` and `>>`. */
  writes: string[];
  /** Targets of `<`. */
  reads: string[];
  /** Text of `$( )` and backticks, to be analysed too. */
  nested: string[];
  /** Here-document bodies: data, unless a shell reads them. */
  documents: string[];
}

const emptyCommand = (): Command => ({
  words: [],
  writes: [],
  reads: [],
  nested: [],
  documents: [],
});

/** Split a command line into simple commands, removing quotes and escapes. */
function parse(line: string, powershell: boolean): Command[] {
  const escapeChar = powershell ? "`" : "\\";
  const commands: Command[] = [];
  let current = emptyCommand();
  let pending: { end: string; owner: Command }[] = [];
  let word: string | undefined;
  let target: "words" | "writes" | "reads" = "words";
  let quote = "";

  const endWord = () => {
    if (word !== undefined) current[target].push(word);
    if (word !== undefined) target = "words";
    word = undefined;
  };
  const endCommand = () => {
    endWord();
    const { words, writes, reads, nested } = current;
    if (words.length || writes.length || reads.length || nested.length) commands.push(current);
    current = emptyCommand();
    target = "words";
  };
  /** Read `$( ... )` or `` ` ... ` `` starting at `from`; returns the index of its end. */
  const substitution = (from: number, close: ")" | "`"): number => {
    let depth = 1;
    let i = from;
    for (; i < line.length; i++) {
      if (close === ")" && line[i] === "(") depth++;
      if (line[i] === close && --depth === 0) break;
    }
    current.nested.push(line.slice(from, i));
    return i;
  };

  /** Consume the bodies announced by `<<` on the line that just ended at `from`. */
  const documents = (from: number): number => {
    let i = from;
    for (const { end, owner } of pending) {
      const body: string[] = [];
      while (i < line.length) {
        const eol = line.indexOf("\n", i + 1);
        const stop = eol < 0 ? line.length : eol;
        const row = line.slice(i + 1, stop);
        i = stop;
        if (row.trim() === end) break;
        body.push(row);
      }
      owner.documents.push(body.join("\n"));
    }
    pending = [];
    return i;
  };

  for (let i = 0; i < line.length; i++) {
    const c = line[i] as string;
    const next = line[i + 1];
    if (quote === "'") {
      if (c === "'") quote = "";
      else word += c;
    } else if (c === "<" && next === "<" && !quote && !powershell && line[i + 2] !== "<") {
      const found = /^<<-?[ \t]*(['"]?)([\w.-]+)\1/.exec(line.slice(i));
      if (found) {
        endWord();
        pending.push({ end: found[2] as string, owner: current });
        i += found[0].length - 1;
      } else i++;
    } else if (c === "$" && next === "'" && !quote) {
      // $'...' is a quoted string: drop the dollar.
    } else if (c === "$" && next === "(") {
      i = substitution(i + 2, ")");
      word ??= "";
    } else if (c === "`" && !powershell) {
      i = substitution(i + 1, "`");
      word ??= "";
    } else if (c === escapeChar && next !== undefined) {
      if (next !== "\n") word = (word ?? "") + next;
      i++;
    } else if (quote === '"') {
      if (c === '"') quote = "";
      else word += c;
    } else if (c === "'" || c === '"') {
      quote = c;
      word ??= "";
    } else if (c === " " || c === "\t") endWord();
    else if (c === ">" || c === "<") {
      if (word !== undefined && /^\d+$/.test(word)) word = undefined;
      endWord();
      if (next === ">") i++;
      if (line[i + 1] === "&") {
        i++;
        while (/[\d-]/.test(line[i + 1] ?? "")) i++;
      } else target = c === ">" ? "writes" : "reads";
    } else if (c === "\n" && pending.length) {
      endCommand();
      i = documents(i);
    } else if (";&|\n(){}".includes(c)) {
      if ((c === "{" || c === "}") && (word !== undefined || (next && !/[\s;]/.test(next)))) {
        word = (word ?? "") + c;
      } else endCommand();
    } else if (c === "#" && word === undefined) {
      while (i + 1 < line.length && line[i + 1] !== "\n") i++;
    } else word = (word ?? "") + c;
  }
  endCommand();
  return commands;
}

const KEYWORDS = new Set(["if", "then", "else", "elif", "do", "while", "until", "!", "&", "."]);
const WRAPPERS = new Set(["env", "command", "builtin", "exec", "nohup", "nice", "time", "xargs"]);
const SHELLS = new Set(["bash", "sh", "zsh", "dash", "ksh", "pwsh", "powershell", "cmd"]);
/** RTK sub-commands that run the command written after them. */
const RTK_RUNNERS = new Set(["proxy", "run", "err", "test", "summary"]);
/** Programs whose arguments are not files whose content they read. */
const NAMES_ONLY = new Set(["echo", "printf", "ls", "test", "[", "find", "write-output"]);
const PS_DELETE = new Set(["remove-item", "rm", "ri", "del", "erase", "rd", "rmdir"]);
const WRITERS = new Set([
  "tee",
  "touch",
  "mkdir",
  "rm",
  "mv",
  "truncate",
  "set-content",
  "add-content",
  "out-file",
  "new-item",
  "remove-item",
]);
const COPIERS = new Set(["cp", "ln", "install", "rsync", "copy-item", "move-item", "copy", "move"]);

function programName(word: string): string {
  return basename(word.replaceAll("\\", "/"))
    .toLowerCase()
    .replace(/\.exe$/, "");
}

/** Drop keywords, assignments and wrappers in front of the program that really runs. */
function unwrap(words: string[]): { name: string; args: string[]; elevated: boolean } {
  const rest = [...words];
  let elevated = false;
  for (;;) {
    const first = rest[0];
    if (first === undefined) return { name: "", args: [], elevated };
    const name = programName(first);
    if (KEYWORDS.has(name) || /^[A-Za-z_]\w*=/.test(first)) rest.shift();
    else if (name === "sudo" || name === "doas") {
      elevated = true;
      rest.shift();
    } else if (WRAPPERS.has(name) || name === "timeout") {
      rest.shift();
      // Options, their numeric values (`-n 5`) and assignments.
      while (/^(-|\d+$|[A-Za-z_]\w*=)/.test(rest[0] ?? "")) rest.shift();
      if (name === "timeout" && /^[\d.]+[smhd]$/.test(rest[0] ?? "")) rest.shift();
    } else if (name === "rtk") {
      // RTK is a prefix: `rtk git push` runs `git push`.
      rest.shift();
      while (rest[0]?.startsWith("-")) rest.shift();
      if (!RTK_RUNNERS.has(rest[0] ?? "")) continue;
      rest.shift();
      // Its options, including `run -c <line>` and `--command=<line>`.
      while (rest[0]?.startsWith("-") && !rest[0].startsWith("--command=")) rest.shift();
      const line = rest[0]?.replace(/^--command=/, "") ?? "";
      // A single quoted argument is a whole command line.
      if (rest.length === 1 && /\s/.test(line)) return { name: "eval", args: [line], elevated };
    } else return { name, args: rest.slice(1), elevated };
  }
}

/** Git sub-command and its arguments, after global options. */
function gitParts(args: string[]): { sub: string; rest: string[] } {
  let i = 0;
  while (args[i]?.startsWith("-")) i += args[i] === "-C" || args[i] === "-c" ? 2 : 1;
  return { sub: args[i] ?? "", rest: args.slice(i + 1) };
}

const hasFlag = (args: string[], letter: string, long: string): boolean =>
  args.some((a) => a === long || (/^-[A-Za-z]+$/.test(a) && a.includes(letter)));

/** Git commands that drop uncommitted work or an unmerged branch. */
function discards(sub: string, rest: string[]): string | undefined {
  const force = hasFlag(rest, "f", "--force");
  const separator = rest.indexOf("--");
  const paths = rest.includes(".") || (separator >= 0 && separator < rest.length - 1);
  if (sub === "checkout" && (force || paths)) return "git checkout discards changes";
  if (sub === "switch" && (force || rest.includes("--discard-changes"))) {
    return "git switch discards changes";
  }
  // `restore --staged` alone only unstages.
  const onlyIndex = hasFlag(rest, "S", "--staged") && !hasFlag(rest, "W", "--worktree");
  if (sub === "restore" && !onlyIndex) return "git restore discards changes";
  const deletes = hasFlag(rest, "d", "--delete");
  if (sub === "branch" && (hasFlag(rest, "D", "-D") || (deletes && force))) {
    return "git branch -D deletes an unmerged branch";
  }
  return undefined;
}

function dangerous(name: string, args: string[], powershell: boolean): string | undefined {
  if (powershell && PS_DELETE.has(name)) {
    // PowerShell accepts any unambiguous prefix of -Recurse and -Force.
    const flag = args.find((a) => /^-(r(e(c(u(r(se?)?)?)?)?)?|fo(r(ce?)?)?)(:.*)?$/i.test(a));
    const cmdFlag = args.find((a) => /^\/[sfq]$/i.test(a));
    if (flag || cmdFlag) return `deletion with ${flag ?? cmdFlag}`;
  }
  if (name === "rm" && !powershell) {
    const forced = args.some((a) => /^-[A-Za-z]*[rRf]/.test(a) || /^--(recursive|force)$/.test(a));
    if (forced) return "recursive or forced deletion (rm)";
  }
  if ((name === "rmdir" || name === "del") && args.some((a) => /^\/s$/i.test(a))) {
    return "recursive deletion";
  }
  if (name === "find" && args.includes("-delete")) return "find -delete";
  if (name === "find" && args.some((a, i) => a.startsWith("-exec") && args[i + 1] === "rm")) {
    return "find -exec rm";
  }
  if (name === "chmod" && args.some((a) => /^0?777$|^(a|ugo)[+=]rwx$/.test(a))) return "chmod 777";
  if (name === "start-process" && args.some((a) => a.toLowerCase() === "runas")) {
    return "elevation (RunAs)";
  }
  if (name === "git") {
    const { sub, rest } = gitParts(args);
    const forcedPush =
      hasFlag(rest, "f", "--force") ||
      rest.some((a) => a.startsWith("--force-with-lease") || a.startsWith("+"));
    if (sub === "push" && forcedPush) return "git push --force";
    if (sub === "reset" && rest.includes("--hard")) return "git reset --hard";
    if (sub === "clean" && hasFlag(rest, "f", "--force")) return "git clean -f";
    return discards(sub, rest);
  }
  if (name === "truncate") return "truncate empties or cuts a file";
  return undefined;
}

/** Arguments that may name a file the program reads. */
function readArguments(name: string, args: string[]): string[] {
  if (NAMES_ONLY.has(name)) return [];
  let list = args;
  if (name === "git") {
    const { sub, rest } = gitParts(args);
    if (sub === "check-ignore" || sub === "commit") return [];
    if (sub === "rm" && rest.includes("--cached")) return [];
    list = rest.map((a) => a.replace(/^[^:/\\]{2,}:/, ""));
  }
  // The first plain argument of these is a pattern or a filter, not a file.
  if (name === "grep" || name === "rg" || name === "jq") {
    const pattern = list.findIndex((a) => !a.startsWith("-"));
    list = list.filter((_, i) => i !== pattern);
  }
  // `--file=x`, `-d@x`, `@x`, `dd if=x`
  return list.map((a) => a.replace(/^(--?[\w-]+|if)=/, "").replace(/^(-[A-Za-z])?@/, ""));
}

function writeArguments(name: string, args: string[]): string[] {
  const plain = args.filter((a) => !a.startsWith("-"));
  if (COPIERS.has(name)) return plain.slice(-1);
  if (name === "dd") return args.filter((a) => a.startsWith("of=")).map((a) => a.slice(3));
  if (name === "curl" || name === "wget") {
    const flags = name === "curl" ? ["-o", "--output"] : ["-O", "--output-document"];
    return args.filter((_, i) => flags.includes(args[i - 1] ?? ""));
  }
  if (name === "sed" && args.some((a) => /^-[A-Za-z]*i/.test(a))) return plain.slice(1);
  return WRITERS.has(name) ? plain : [];
}

function analyse(line: string, powershell: boolean, context: Context, depth: number): Decision {
  let worst = ALLOW;
  const keep = (decision: Decision) => {
    if (decision.action === "block" || worst.action === "allow") worst = decision;
  };
  const commands = parse(line, powershell);
  // A shell with no script reads what is piped or redirected to it.
  const fed = commands.some((c) => {
    const { name, args } = unwrap(c.words);
    return SHELLS.has(name) && args.every((a) => a.startsWith("-"));
  });
  for (const command of commands) {
    const { name, args, elevated } = unwrap(command.words);
    if (elevated) keep(confirm("command run with sudo"));
    const reason = dangerous(name, args, powershell);
    if (reason) keep(confirm(reason));

    const secret = [...command.reads, ...readArguments(name, args)].find(
      (a) => a && !/\s/.test(a) && isSecret(a, context),
    );
    if (secret) keep(block(`access to a secret file: ${secret}`));
    const target = [...command.writes, ...writeArguments(name, args)].find((a) =>
      isNoWrite(a, context),
    );
    if (target) keep(block(`write to a protected path: ${target}`));

    if (depth < 4) {
      const inner = [...command.nested];
      if (fed) {
        inner.push(...command.documents);
        if (name === "echo" || name === "printf") inner.push(args.join(" "));
      }
      if (SHELLS.has(name)) {
        const at = args.findIndex((a) => /^(-[a-z]*c|-command|\/\/?c)$/i.test(a));
        if (at >= 0) inner.push(args.slice(at + 1).join(" "));
      }
      if (name === "eval" || name === "invoke-expression" || name === "iex") {
        inner.push(args.join(" "));
      }
      const ps = name === "pwsh" || name === "powershell" || powershell;
      for (const text of inner) keep(analyse(text, ps, context, depth + 1));
    }
  }
  return worst;
}

// ---- tools ----

const text = (value: unknown): string => (typeof value === "string" ? value : "");

export function decide(tool: string, input: Record<string, unknown>, context: Context): Decision {
  if (tool === "bash" || tool === "powershell") {
    return analyse(text(input.command), tool === "powershell", context, 0);
  }
  const path = text(input.path);
  if (tool === "read" && isSecret(path, context)) return block(`read of a secret file: ${path}`);
  if (tool === "grep") {
    const named = [path, text(input.glob)].find((p) => p && isSecret(p, context));
    if (named) return block(`search inside a secret file: ${named}`);
  }
  if ((tool === "write" || tool === "edit") && isNoWrite(path, context)) {
    return block(`write to a protected path: ${path}`);
  }
  if (tool.startsWith("mcp__")) {
    for (const [key, value] of Object.entries(input)) {
      if (/path|file|uri/i.test(key) && text(value) && isSecret(text(value), context)) {
        return block(`access to a secret file: ${text(value)}`);
      }
    }
    const hints = context.annotations;
    if (!hints?.readOnlyHint || hints.destructiveHint) {
      return confirm(`MCP tool that may write, send or delete: ${tool}`);
    }
  }
  return ALLOW;
}
