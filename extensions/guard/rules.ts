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
  /** Pi's agent folder, when it is not inside `~/.pi`. */
  agentDir?: string | undefined;
  /** The folder the harness is loaded from, unless the session was started to work on it. */
  harnessDir?: string | undefined;
  annotations?: { readOnlyHint?: boolean; destructiveHint?: boolean } | undefined;
}

const ALLOW: Decision = { action: "allow", reason: "" };
/** The most of a call that a confirmation shows. */
const SHOWN_HEAD = 1500;
const SHOWN_TAIL = 500;

/** The text of a confirmation: all of it, or its two ends with the cut named. */
export function shown(detail: string): string {
  const hidden = detail.length - SHOWN_HEAD - SHOWN_TAIL;
  if (hidden <= 0) return detail;
  const note = `[CUT: ${hidden} characters not shown]`;
  return `${detail.slice(0, SHOWN_HEAD)}\n\n${note}\n\n${detail.slice(-SHOWN_TAIL)}`;
}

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

export function expand(raw: string, context: Context): string {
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
export function places(raw: string, context: Context): string[] {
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
  // `.*` and `.?*` expand to every dot file. A trailing `/` is a sed or awk script, not a path.
  const dotGlob = !raw.endsWith("/") && /(^|[/\\])\.[^/\\]*[*?[][^/\\]*$/.test(raw);
  return places(raw, context).some((path) => {
    const name = basename(path);
    if (name.endsWith(".pub")) return false;
    if (inside(path, join(context.home, ".ssh"), context)) {
      return path !== places(join(context.home, ".ssh"), context)[0];
    }
    // A wildcard counts after a leading dot or two literal characters: `*` alone skips dot files.
    if ((dotGlob && /^\..*[*?[]/.test(name)) || /^[^*?[]{2,}.*[*?[]/.test(name))
      return GLOB_SAMPLES.some((s) => globMatches(name, s));
    return SECRET_NAMES.some((pattern) => pattern.test(name));
  });
}

/** Files and folders a shell runs when it starts, relative to the home folder. */
const STARTUP = [
  ".zshrc",
  ".zshenv",
  ".zprofile",
  ".zlogin",
  ".zlogout",
  ".bashrc",
  ".bash_profile",
  ".bash_login",
  ".bash_logout",
  ".profile",
  ".config/fish/config.fish",
  ".config/fish/conf.d",
  ".config/powershell",
  "Documents/PowerShell",
  "Documents/WindowsPowerShell",
];

/** Pi's own folders: settings, extensions, rules. Only the plan-mode drafts may be written. */
function isPiFolder(path: string, context: Context): boolean {
  const folders = [join(context.home, ".pi"), join(context.home, ".pi", "agent")];
  if (context.agentDir) folders.push(context.agentDir);
  if (!folders.some((folder) => inside(path, folder, context))) return false;
  return !folders.some((folder) => inside(path, join(folder, "pi-plan-mode", "drafts"), context));
}

function isStartup(path: string, context: Context): boolean {
  return STARTUP.some((name) => inside(path, join(context.home, name), context));
}

const isHarness = (path: string, context: Context): boolean =>
  context.harnessDir !== undefined && inside(path, context.harnessDir, context);

/** Why a write to `raw` is refused. */
function refusal(raw: string, context: Context): string {
  const harness = places(raw, context).some((path) => isHarness(path, context));
  if (!harness) return `write to a protected path: ${raw}`;
  return `write to the harness folder: ${raw}. To work on the harness, the user starts Pi with PI_HARNESS_DEV=1`;
}

function isNoWrite(raw: string, context: Context): boolean {
  return (
    isSecret(raw, context) ||
    /^\$profile(\.\w+)?$/i.test(raw) ||
    places(raw, context).some(
      (path) =>
        /(^|\/)\.git(\/|$)/.test(path) ||
        /(^|\/)\.pi\/harness\.json$/.test(path) ||
        inside(path, join(context.home, ".ssh"), context) ||
        isStartup(path, context) ||
        isPiFolder(path, context) ||
        isHarness(path, context),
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
  /** A quote is never closed: what follows may not be read as the shell would. */
  unclosed?: boolean;
  /** Added by the guard: run by another command of the line. */
  derived?: boolean;
}

/** A command the line would run, as the configured rules see it. */
export interface Ran {
  words: string[];
  name: string;
  args: string[];
  elevated: boolean;
  /** Files it may read and write, redirections included. */
  reads: string[];
  writes: string[];
  redirected: boolean;
  /** Has a substitution or an unclosed quote. */
  indirect: boolean;
  derived: boolean;
  /** 0 for the line itself, more inside a substitution or a nested shell. */
  depth: number;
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
      // `2>&1` copies a descriptor; `>& file` writes a file.
      if (line[i + 1] === "&" && /[\d-]/.test(line[i + 2] ?? "")) {
        i++;
        while (/[\d-]/.test(line[i + 1] ?? "")) i++;
      } else {
        if (line[i + 1] === "&") i++;
        target = c === ">" ? "writes" : "reads";
      }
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
  if (quote) current.unclosed = true;
  endCommand();
  return commands;
}

const KEYWORDS = new Set(["if", "then", "else", "elif", "do", "while", "until", "!", "&", "."]);
/** Programs that run the command written after them, with their options that take a value. */
const WRAPPERS = new Map<string, { short: string; long: string[] }>(
  Object.entries({
    env: { short: "uCS", long: ["--unset", "--chdir", "--split-string"] },
    command: { short: "", long: [] },
    builtin: { short: "", long: [] },
    exec: { short: "a", long: [] },
    nohup: { short: "", long: [] },
    setsid: { short: "", long: [] },
    nice: { short: "n", long: ["--adjustment"] },
    time: { short: "of", long: ["--output", "--format"] },
    timeout: { short: "sk", long: ["--signal", "--kill-after"] },
    stdbuf: { short: "ioe", long: ["--input", "--output", "--error"] },
    xargs: {
      short: "aEIdLnPs",
      long: ["--arg-file", "--delimiter", "--max-args", "--max-procs", "--max-chars"],
    },
    sudo: {
      short: "ugCDphrtUTR",
      long: ["--user", "--group", "--chdir", "--prompt", "--host", "--role", "--type"],
    },
    doas: { short: "uCa", long: [] },
  }),
);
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

/** Remove a wrapper's options. Returns the command line given to `env -S`, if any. */
function skipOptions(name: string, rest: string[]): string | undefined {
  const takes = WRAPPERS.get(name) ?? { short: "", long: [] };
  let line: string | undefined;
  // Options, their numeric values and assignments.
  while (/^(-|\d+$|[A-Za-z_]\w*=)/.test(rest[0] ?? "")) {
    const option = rest.shift() as string;
    let value: string | undefined;
    let split = false;
    if (option.startsWith("--")) {
      const equals = option.indexOf("=");
      const long = equals < 0 ? option : option.slice(0, equals);
      split = name === "env" && long === "--split-string";
      if (equals >= 0) value = option.slice(equals + 1);
      else if (takes.long.includes(long)) value = rest.shift();
    } else if (option.startsWith("-")) {
      // In `-0I {}` the last letter takes the next word; in `-n5` the value is attached.
      const at = [...option].findIndex((c, i) => i > 0 && takes.short.includes(c));
      if (at > 0) {
        split = name === "env" && option[at] === "S";
        value = option.slice(at + 1) || rest.shift();
      }
    }
    if (split) line = value;
  }
  return line;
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
    else if (WRAPPERS.has(name)) {
      rest.shift();
      elevated ||= name === "sudo" || name === "doas";
      const line = skipOptions(name, rest);
      if (line) return { name: "eval", args: [[line, ...rest].join(" ")], elevated };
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
  const valued = ["-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"];
  let i = 0;
  while (args[i]?.startsWith("-")) i += valued.includes(args[i] as string) ? 2 : 1;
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
    const removes =
      hasFlag(rest, "d", "--delete") ||
      rest.some((a) => a === "--mirror" || a === "--prune" || /^:./.test(a));
    if (sub === "push" && removes) return "git push deletes on the remote";
    if (sub === "reset" && rest.includes("--hard")) return "git reset --hard";
    if (sub === "clean" && hasFlag(rest, "f", "--force")) return "git clean -f";
    return discards(sub, rest);
  }
  if (name === "truncate") return "truncate empties or cuts a file";
  return undefined;
}

/** The arguments of `grep` or `rg` that are not the pattern searched for. */
function withoutPattern(args: string[]): string[] {
  const kept: string[] = [];
  let given = false;
  for (let i = 0; i < args.length; i++) {
    const a = args[i] as string;
    const short = /^-[A-Za-z]*?([ef])(.*)$/.exec(a);
    const long = /^--(regexp|file|exclude|exclude-dir)(=(.*))?$/.exec(a);
    const option = short?.[1] ?? long?.[1];
    if (option === undefined) {
      kept.push(a);
      continue;
    }
    // `-ePAT` and `--file=x` carry their value; `-e PAT` takes the next argument.
    const value = (short ? short[2] : long?.[3]) || args[++i] || "";
    if (option === "f" || option === "file") kept.push(value);
    if (!option.startsWith("exclude")) given = true;
  }
  if (given) return kept;
  const pattern = kept.findIndex((a) => !a.startsWith("-"));
  return kept.filter((_, i) => i !== pattern);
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
  if (name === "grep" || name === "rg") list = withoutPattern(list);
  // The first plain argument of these is a filter or a script, not a file.
  if (name === "jq" || name === "sed" || name === "awk") {
    const script = list.findIndex((a) => a !== "" && !a.startsWith("-"));
    list = list.filter((_, i) => i !== script);
  }
  // `--file=x`, `-d@x`, `@x`, `dd if=x`
  return list.map((a) => a.replace(/^(--?[\w-]+|if)=/, "").replace(/^(-[A-Za-z])?@/, ""));
}

function targetDirectory(args: string[]): string | undefined {
  for (const [i, a] of args.entries()) {
    const found = /^(?:--target-directory(?:=(.*))?|-[A-Za-z]*?t(.*))$/.exec(a);
    if (found) return found[1] || found[2] || args[i + 1];
  }
  return undefined;
}

/** The commands `find` runs on what it finds, with `{}` replaced by the names it looks for. */
function findRuns(args: string[]): string[][] {
  // A name that `find` is told to leave out is not one it runs on.
  const names = args.filter(
    (_, i) =>
      /^-(i?name|i?path|wholename)$/.test(args[i - 1] ?? "") &&
      !/^(!|-not)$/.test(args[i - 2] ?? ""),
  );
  const runs: string[][] = [];
  for (let i = 0; i < args.length; i++) {
    if (!/^-(exec|execdir|ok|okdir)$/.test(args[i] as string)) continue;
    const words: string[] = [];
    for (i++; i < args.length && args[i] !== ";" && args[i] !== "+"; i++) {
      const word = args[i] as string;
      if (word === "{}") words.push(...(names.length ? names : [word]));
      else words.push(word);
    }
    runs.push(words);
  }
  return runs;
}

const RUNNER_VALUES: Record<string, string[]> = {
  uv: [
    ...["--with", "--with-editable", "--with-requirements", "--python", "-p", "--project"],
    ...["--directory", "--env-file", "--extra", "--group", "--only-group", "--index", "--package"],
  ],
  uvx: ["--from", "--with", "--with-editable", "--with-requirements", "--python", "-p", "--index"],
  npx: ["--package", "-p"],
};

/** What `uv run`, `uvx`, `npx` or `python -m` runs: its words, or a line for a shell. */
function runnerRun(name: string, args: string[]): { words?: string[]; line?: string } {
  if (/^python[\d.]*$/.test(name)) {
    const at = args.indexOf("-m");
    return at >= 0 ? { words: args.slice(at + 1) } : {};
  }
  let rest = [...args];
  if (name === "uv") {
    const run = rest.indexOf("run");
    if (run < 0) return {};
    rest = rest.slice(run + 1);
  }
  const valued = RUNNER_VALUES[name];
  if (!valued) return {};
  while (rest[0]?.startsWith("-")) {
    const option = rest.shift() as string;
    if (name === "npx" && (option === "-c" || option === "--call")) return { line: rest[0] ?? "" };
    if (option === "-m" || option === "--module") break;
    if (valued.includes(option)) rest.shift();
  }
  const [program, ...others] = rest;
  if (program === undefined) return {};
  // `uvx dbt@1.9` runs `dbt`.
  return { words: [program.replace(/(?<=.)@[\w.^~*-]*$/, ""), ...others] };
}

function writeArguments(name: string, args: string[]): string[] {
  const plain = args.filter((a) => !a.startsWith("-"));
  if (COPIERS.has(name)) {
    // `-t DIR` names the target first. For rsync, `-t` keeps the times.
    const named = /^(cp|mv|ln|install)$/.test(name) ? targetDirectory(args) : undefined;
    return named ? [named] : plain.slice(-1);
  }
  if (name === "dd") return args.filter((a) => a.startsWith("of=")).map((a) => a.slice(3));
  if (name === "curl" || name === "wget") {
    const flags = name === "curl" ? ["-o", "--output"] : ["-O", "--output-document"];
    return args.filter((_, i) => flags.includes(args[i - 1] ?? ""));
  }
  const inPlace = args.some((a) => /^(-[A-Za-z]*i|--in-place(=|$))/.test(a));
  if (name === "sed" && inPlace) return plain.filter((a) => a !== "").slice(1);
  return WRITERS.has(name) ? plain : [];
}

/** Every command of a line, nested ones included. */
export function inspect(line: string, powershell: boolean, context: Context): Ran[] {
  const seen: Ran[] = [];
  analyse(line, powershell, context, 0, seen);
  return seen;
}

function analyse(
  line: string,
  powershell: boolean,
  context: Context,
  depth: number,
  seen?: Ran[],
): Decision {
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
  // `find -exec` adds its commands to the list while it is walked.
  for (const command of commands) {
    const { name, args, elevated } = unwrap(command.words);
    const runner = runnerRun(name, args);
    const added = name === "find" ? findRuns(args) : runner.words ? [runner.words] : [];
    for (const words of added) commands.push({ ...emptyCommand(), words, derived: true });
    if (elevated) keep(confirm("command run with sudo"));
    const reason = dangerous(name, args, powershell);
    if (reason) keep(confirm(reason));

    const reads = [...command.reads, ...readArguments(name, args)];
    const writes = [...command.writes, ...writeArguments(name, args)];
    seen?.push({
      words: command.words,
      name,
      args,
      elevated,
      reads,
      writes,
      redirected: command.reads.length + command.writes.length + command.documents.length > 0,
      indirect: command.nested.length > 0 || command.unclosed === true,
      derived: command.derived === true,
      depth,
    });
    const secret = reads.find((a) => a && !/\s/.test(a) && isSecret(a, context));
    if (secret) keep(block(`access to a secret file: ${secret}`));
    const target = writes.find((a) => isNoWrite(a, context));
    if (target) keep(block(refusal(target, context)));

    if (depth < 4) {
      const inner = [...command.nested];
      if (runner.line) inner.push(runner.line);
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
      for (const text of inner) keep(analyse(text, ps, context, depth + 1, seen));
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
    return block(refusal(path, context));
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
