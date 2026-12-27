/**
 * A skill waits in ~/.agents/skills-quarantine, which Pi does not load, until /skill-gate has had
 * SkillSpector scan it. An approved skill that changes is blocked. See docs/skill-gate.md.
 */
import {
  cpSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  renameSync,
  rmSync,
} from "node:fs";
import { homedir } from "node:os";
import { basename, join, resolve, sep } from "node:path";
import {
  type ExtensionAPI,
  type ExtensionCommandContext,
  getAgentDir,
} from "@earendil-works/pi-coding-agent";
import {
  fingerprint,
  readRegistry,
  skillDirs,
  status,
  type Verdict,
  verdict,
  writeRegistry,
} from "./gate.ts";

const SCAN_TIMEOUT = 300_000;
const NAME = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

function paths() {
  const agents = join(homedir(), ".agents");
  return {
    agents,
    quarantine: join(agents, "skills-quarantine"),
    active: join(agents, "skills"),
    roots: [join(agents, "skills"), join(getAgentDir(), "skills")],
    registry: join(agents, "skill-gate.json"),
  };
}

const within = (path: string, dir: string) => path === dir || path.startsWith(`${dir}${sep}`);
const expand = (path: string, cwd: string) =>
  resolve(cwd, path.replace(/^@/, "").replace(/^~(?=$|[/\\])/, homedir()));

/** Installed skills by what the gate thinks of them now. */
function audit() {
  const { roots, registry } = paths();
  const known = readRegistry(registry);
  const dirs = roots.flatMap(skillDirs);
  return {
    blocked: dirs.filter((dir) => status(dir, known) === "blocked"),
    unchecked: dirs.filter((dir) => status(dir, known) === "unchecked"),
  };
}

/** The command names a skill may be called by: its folder and its declared name. */
function names(dir: string): string[] {
  try {
    const text = readFileSync(join(dir, "SKILL.md"), "utf8");
    const declared = /^name:\s*["']?([^"'\r\n]+?)["']?\s*$/m.exec(text)?.[1];
    return declared ? [basename(dir), declared] : [basename(dir)];
  } catch {
    return [basename(dir)];
  }
}

export default function skillGate(pi: ExtensionAPI) {
  async function scan(dir: string): Promise<Verdict> {
    const scanner = process.env.PI_SKILLSPECTOR || "skillspector";
    const out = mkdtempSync(join(paths().agents, "report-"));
    const report = join(out, "report.json");
    const args = ["scan", dir, "--no-llm", "--format", "json", "--output", report];
    // A script stands in for the scanner in tests, also on Windows.
    const [command, all] = /\.[cm]?js$/.test(scanner)
      ? [process.execPath, [scanner, ...args]]
      : [scanner, args];
    try {
      const result = await pi.exec(command, all, { timeout: SCAN_TIMEOUT });
      const text = existsSync(report) ? readFileSync(report, "utf8") : undefined;
      return verdict(result.killed ? -1 : result.code, text);
    } finally {
      rmSync(out, { recursive: true, force: true });
    }
  }

  /** Scan a copy, so that what is approved is what was scanned. */
  async function gate(name: string, ctx: ExtensionCommandContext): Promise<void> {
    const { agents, quarantine, active, roots, registry: file } = paths();
    const say = (text: string, level: "info" | "warning" | "error" = "info") =>
      ctx.ui.notify(`skill-gate: ${text}`, level);
    if (!NAME.test(name)) return say(`not a skill name: ${name}`, "error");

    const waiting = join(quarantine, name);
    const fromQuarantine = existsSync(waiting);
    const source = fromQuarantine
      ? waiting
      : roots.flatMap(skillDirs).find((dir) => basename(dir) === name);
    if (!source) return say(`no skill "${name}" in ${quarantine} or installed`, "error");
    if (!existsSync(join(source, "SKILL.md"))) return say(`${name} has no SKILL.md`, "error");

    const registry = readRegistry(file);
    if (!registry) return say(`${file} cannot be read: repair or delete it`, "error");
    const target = fromQuarantine ? join(active, name) : source;
    if (fromQuarantine && existsSync(target) && !registry[target]) {
      return say(
        `${target} exists and was never scanned: run /skill-gate on it or move it`,
        "error",
      );
    }

    mkdirSync(agents, { recursive: true });
    const staging = mkdtempSync(join(agents, "staging-"));
    const copy = join(staging, name);
    const date = new Date().toISOString().slice(0, 10);
    try {
      let hash: string;
      try {
        fingerprint(source);
        cpSync(source, copy, { recursive: true });
        hash = fingerprint(copy);
      } catch (error) {
        return say(`${name} blocked: ${(error as Error).message}`, "error");
      }

      const result = await scan(copy);
      const found = result.findings.length ? `\nFound:\n- ${result.findings.join("\n- ")}` : "";
      const accepted =
        result.action === "activate" ||
        (result.action === "confirm" &&
          ctx.hasUI &&
          (await ctx.ui.confirm(
            `Activate the skill "${name}"?`,
            `Score ${result.score}.${found}`,
          )));
      if (!accepted) {
        // An installed skill stays where it is and is blocked there.
        if (!fromQuarantine)
          writeRegistry(file, { ...registry, [source]: { blocked: true, date } });
        const why = result.action === "block" ? result.reason : "not confirmed";
        return say(`${name} blocked: ${why}${found}`, "error");
      }

      if (fromQuarantine) {
        rmSync(target, { recursive: true, force: true });
        mkdirSync(active, { recursive: true });
        renameSync(copy, target);
        rmSync(source, { recursive: true, force: true });
      } else if (fingerprint(source) !== hash) {
        return say(`${name} changed during the scan: run the command again`, "error");
      }
      const { score } = result as Extract<Verdict, { score: number }>;
      writeRegistry(file, { ...registry, [target]: { hash, score, date } });
      say(`${name} approved (score ${score}). Run /reload to use it.${found}`);
    } finally {
      rmSync(staging, { recursive: true, force: true });
    }
  }

  pi.registerCommand("skill-gate", {
    description: "Scan a skill and activate it, or list the skills that wait",
    handler: async (args, ctx) => {
      const name = args.trim();
      if (name) return gate(name, ctx);
      const { quarantine } = paths();
      const { blocked, unchecked } = audit();
      const lists = [
        ["waiting", skillDirs(quarantine)],
        ["blocked", blocked],
        ["not checked", unchecked],
      ] as const;
      const text = lists
        .map(
          ([label, dirs]) => `${label}: ${dirs.map((dir) => basename(dir)).join(", ") || "none"}`,
        )
        .join("\n");
      ctx.ui.notify(`skill-gate\n${text}\nRun /skill-gate <name> to scan one.`, "info");
    },
  });

  pi.on("session_start", async (_event, ctx) => {
    const { blocked, unchecked } = audit();
    const list = (dirs: string[]) => dirs.map((dir) => basename(dir)).join(", ");
    if (blocked.length) {
      ctx.ui.notify(`skill-gate: blocked (refused or modified): ${list(blocked)}`, "error");
    }
    if (unchecked.length) {
      ctx.ui.notify(`skill-gate: not checked: ${list(unchecked)}`, "warning");
    }
  });

  pi.on("before_agent_start", async (event) => {
    const { blocked } = audit();
    const skills = event.systemPromptOptions.skills;
    for (let i = skills.length - 1; i >= 0; i--) {
      const base = resolve(skills[i]?.baseDir ?? "");
      if (blocked.some((dir) => within(base, dir))) skills.splice(i, 1);
    }
  });

  pi.on("input", async (event, ctx) => {
    const called = /^\/skill:(\S+)/.exec(event.text)?.[1];
    if (!called || !audit().blocked.some((dir) => names(dir).includes(called))) return;
    ctx.ui.notify(`skill-gate: ${called} is blocked. /skill-gate ${called} scans it`, "error");
    return { action: "handled" as const };
  });

  pi.on("tool_call", async (event, ctx) => {
    const input = event.input as { path?: unknown; command?: unknown };
    const { roots, registry } = paths();
    const path = typeof input.path === "string" ? expand(input.path, ctx.cwd) : undefined;
    const writes = event.toolName === "write" || event.toolName === "edit";
    if (path && writes && (path === registry || roots.some((root) => within(path, root)))) {
      const reason =
        "skill-gate: skills are written to ~/.agents/skills-quarantine, then /skill-gate";
      return { block: true, reason };
    }
    const command = typeof input.command === "string" ? input.command : "";
    const hit = audit().blocked.find((dir) => (path && within(path, dir)) || command.includes(dir));
    if (hit) {
      return { block: true, reason: `skill-gate: ${basename(hit)} is blocked. Tell the user.` };
    }
  });
}
