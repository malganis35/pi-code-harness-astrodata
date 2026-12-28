/**
 * Run the end-of-task checks of a uv project and sort what they return.
 */

export type Exec = (
  command: string,
  args: string[],
) => Promise<{ code: number; stdout: string; stderr: string; killed: boolean }>;

export type Report = { failures: string[]; missing: string[] };

/** What a project without a ruff configuration is held to: errors, not style advice. */
const ERRORS_ONLY = ["--select", "E4,E7,E9,F"];

/**
 * `ruff check`, limited to errors when no configuration says what the project wants. Ruff's own
 * defaults include style rules, and a model that follows one can break working code.
 */
export async function ruffCheck(
  exec: Exec,
  command: string,
  args: string[],
  target: string[] = [],
) {
  const result = await exec(command, [...args, ...target]);
  if (result.code !== 1) return result;
  const settings = await exec(command, [...args, "--show-settings", ...target]);
  // Ruff names the file its settings come from, in the project or in the user's own folder.
  if (settings.code !== 0 || /^Settings path:/m.test(settings.stdout)) return result;
  return exec(command, [...args, ...ERRORS_ONLY, ...target]);
}

const CHECKS = [
  { name: "ruff", args: ["run", "ruff", "check"] },
  { name: "mypy", args: ["run", "mypy"] },
  { name: "pytest", args: ["run", "pytest", "-q"] },
];
const MAX_OUTPUT = 4000;
const NO_TESTS = 5;

/** The end of an output is where mypy and pytest summarize. */
export function tail(text: string): string {
  const trimmed = text.trim();
  return trimmed.length <= MAX_OUTPUT ? trimmed : `[...]\n${trimmed.slice(-MAX_OUTPUT)}`;
}

export async function runChecks(exec: Exec): Promise<Report> {
  const report: Report = { failures: [], missing: [] };
  for (const { name, args } of CHECKS) {
    let result = await (name === "ruff" ? ruffCheck(exec, "uv", args) : exec("uv", args));
    // mypy has no default target: check the folder when the project names no files.
    if (name === "mypy" && result.stderr.includes("Missing target module")) {
      result = await exec("uv", [...args, "."]);
    }
    const output = `${result.stdout}\n${result.stderr}`;
    if (result.killed) {
      report.failures.push(`### ${name} did not finish\n${tail(output)}`);
    } else if (result.stderr.includes(`Failed to spawn: \`${name}\``)) {
      report.missing.push(name);
    } else if (result.code !== 0 && !(name === "pytest" && result.code === NO_TESTS)) {
      report.failures.push(`### ${name} (exit ${result.code})\n${tail(output)}`);
    }
  }
  return report;
}
