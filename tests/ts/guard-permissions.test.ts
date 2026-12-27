/** The configurable rules: order of decision, matching, the two files. Nothing is executed. */
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import {
  broad,
  loadRules,
  parseRules,
  pending,
  type Rules,
} from "../../extensions/guard/config.ts";
import { judge } from "../../extensions/guard/permissions.ts";
import { type Action, decide } from "../../extensions/guard/rules.ts";

const root = mkdtempSync(join(tmpdir(), "perm-"));
const home = join(root, "home");
const cwd = join(root, "project");
mkdirSync(join(cwd, "data", "raw"), { recursive: true });
mkdirSync(home, { recursive: true });
writeFileSync(join(cwd, "data", "raw", "a.csv"), "x");
if (process.platform !== "win32") symlinkSync(join(cwd, "data", "raw"), join(cwd, "alias"));
const context = { cwd, home };

type Lists = { allow?: string[]; ask?: string[]; deny?: string[] };
function rules(user: Lists, project: Lists = {}): Rules {
  const a = parseRules(JSON.stringify({ permissions: user }), "user");
  const b = parseRules(JSON.stringify({ permissions: project }), "project");
  return {
    rules: [...a.rules, ...b.rules],
    ignored: b.ignored,
    errors: [...a.errors, ...b.errors],
  };
}

function check(name: string, set: Rules, rows: [string, string | object, Action][]) {
  for (const [tool, value, expected] of rows) {
    const input = typeof value === "string" ? { command: value, path: value } : value;
    test(`${name}: ${tool} ${JSON.stringify(value)} -> ${expected}`, () => {
      const got = judge(tool, input as Record<string, unknown>, context, set);
      assert.equal(got.action, expected, got.reason);
    });
  }
}

check(
  "order",
  rules({
    allow: ["bash(rm -rf build*)", "bash(cat *)", "bash(git push*)"],
    ask: ["bash(git push*)"],
    deny: ["bash(rm -rf build/keep*)"],
  }),
  [
    ["bash", "rm -rf build", "allow"],
    ["bash", "rm -rf build/keep", "block"],
    ["bash", "git push --force", "confirm"],
    ["bash", "cat .env", "block"],
    ["bash", "rm -rf other", "confirm"],
    ["bash", "ls", "allow"],
  ],
);

check("deny sees through", rules({ deny: ["bash(dbt run* --target prod*)"] }), [
  ["bash", "dbt run --target prod", "block"],
  ["bash", "dbt run --target=prod", "block"],
  ["bash", "uv run dbt run --target prod", "block"],
  ["bash", "uv run --with x -p 3.12 dbt run --target prod", "block"],
  ["bash", "uvx dbt@1.9 run --target prod", "block"],
  ["bash", "npx -y dbt run --target prod", "block"],
  ["bash", "uv run python -m dbt run --target prod", "block"],
  ["bash", "cd a && env X=1 dbt run --target prod", "block"],
  ["bash", "bash -c 'dbt run --target prod'", "block"],
  ["bash", "/usr/bin/dbt run --target prod", "block"],
  ["powershell", "dbt run --target prod", "block"],
  ["bash", "dbt run --target dev", "allow"],
]);

check("git options", rules({ ask: ["bash(git push*)"] }), [
  ["bash", "git -C repo push origin main", "confirm"],
]);

check("uv and the built-in checks", rules({}), [
  ["bash", "uv run rm -rf x", "confirm"],
  ["bash", "uvx --from a rm -rf x", "confirm"],
  ["bash", "npx -c 'rm -rf x'", "confirm"],
  ["bash", "uv run --env-file .env python x.py", "block"],
  ["bash", "uv run pytest -q", "allow"],
]);

check(
  "allow is narrow",
  rules({ allow: ["bash(git *)", "bash(echo *)", "bash(uv run pytest*)", "bash(rm -rf tmp*)"] }),
  [
    ["bash", "git reset --hard", "allow"],
    ["bash", "rtk git reset --hard", "allow"],
    ["bash", "sudo git reset --hard", "confirm"],
    ["bash", "git reset --hard && rm -rf x", "confirm"],
    ["bash", "git reset --hard > log", "confirm"],
    ["bash", "git reset --hard $(rm -rf x)", "confirm"],
    ["bash", "git reset --hard; bash -c 'ls'", "confirm"],
    ["bash", "echo 'a\\' $'b\\'; rm -rf x; echo '", "confirm"],
    ["bash", "uv run rm -rf x", "confirm"],
    ["bash", "rm -rf tmp", "allow"],
    ["bash", "rm -rf tmp 'unclosed", "confirm"],
    ["bash", "env X=1 rm -rf tmp", "confirm"],
  ],
);

check("sudo named", rules({ allow: ["bash(sudo apt *)"] }), [
  ["bash", "sudo apt update", "allow"],
  ["bash", "sudo rm x", "confirm"],
]);
check("bare allow", rules({ allow: ["bash"] }), [
  ["bash", "rm -rf x", "allow"],
  ["bash", "sudo ls", "confirm"],
  ["powershell", "Remove-Item -Recurse x", "confirm"],
]);

check("paths", rules({ deny: ["write(data/raw/**)", "read(**/*.parquet)"] }), [
  ["write", "data/raw/b.csv", "block"],
  ["edit", "data/raw/a.csv", "block"],
  ["write", "data/clean/b.csv", "allow"],
  ["write", "data/raw/../clean.csv", "allow"],
  ["bash", "echo x > data/raw/a.csv", "block"],
  ["bash", "rm -rf data/raw", "block"],
  ["bash", "cp x data/raw/a.csv", "block"],
  ["bash", "cat data/raw/a.csv", "allow"],
  ["read", "x/y.parquet", "block"],
  ["read", "/elsewhere/y.parquet", "block"],
  ["grep", { pattern: "a", path: "y.parquet" }, "block"],
  ["bash", "head y.parquet", "block"],
  ["read", "data/raw/a.csv", "allow"],
]);
if (process.platform !== "win32") {
  check("links", rules({ deny: ["write(data/raw/**)"] }), [["write", "alias/b.csv", "block"]]);
}

check("tools", rules({ allow: ["mcp__db__list_*"], deny: ["web_search"], ask: ["codemode"] }), [
  ["mcp__db__list_tables", {}, "allow"],
  ["mcp__db__drop", {}, "confirm"],
  ["web_search", {}, "block"],
  ["codemode", { code: "1" }, "confirm"],
]);

check("project", rules({}, { allow: ["bash(rm *)"], deny: ["bash(make deploy*)"] }), [
  ["bash", "rm -rf x", "confirm"],
  ["bash", "make deploy", "block"],
]);

check("redirect with >&", rules({ allow: ["bash(git *)"] }), [
  ["bash", "echo x >& ~/.zshrc", "block"],
  ["bash", "git reset --hard >& log", "confirm"],
  ["bash", "git reset --hard 2>&1", "allow"],
]);

test("the two files cannot be written by the agent", () => {
  for (const command of ["echo {} > .pi/harness.json", "cp x sub/.pi/harness.json"]) {
    assert.equal(decide("bash", { command }, context).action, "block");
  }
  assert.equal(decide("write", { path: ".pi/harness.json" }, context).action, "block");
  assert.equal(decide("write", { path: "~/.pi/agent/harness.json" }, context).action, "block");
  assert.equal(decide("write", { path: ".pi/settings.json" }, context).action, "allow");
});

test("a file that cannot be understood is an error, never silently empty", () => {
  for (const text of [
    "{",
    "[]",
    '{"permission":{}}',
    '{"permissions":{"denny":[]}}',
    '{"permissions":{"deny":"bash"}}',
    '{"permissions":{"deny":["bash(x"]}}',
    '{"permissions":{"deny":["web_search(x)"]}}',
    '{"hooks":{}}',
  ]) {
    assert.equal(parseRules(text, "user").errors.length, 1, text);
  }
  assert.deepEqual(parseRules('\ufeff{"hooks":[]}', "user").errors, []);
});

test("broad allow rules are named", () => {
  const set = rules({ allow: ["bash(git *)", "bash(git status*)", "mcp__db__*", "bash"] });
  assert.deepEqual(
    broad(set).map((w) => w.rule),
    ["bash(git *)", "mcp__db__*", "bash"],
  );
});

test("the files are read, a new allow waits for the user, a removed rule is told", () => {
  const agentDir = mkdtempSync(join(root, "agent-"));
  const work = mkdtempSync(join(root, "work-"));
  mkdirSync(join(work, ".pi"));
  const user = join(agentDir, "harness.json");
  const project = join(work, ".pi", "harness.json");
  writeFileSync(user, '{"permissions":{"allow":["bash(ls)"],"deny":["bash(x)"]}}');
  writeFileSync(project, '{"permissions":{"deny":["bash(y)"]}}');
  const load = (trusted: boolean) => loadRules({ agentDir, cwd: work, trusted });

  assert.equal(load(false).rules.length, 2);
  const first = pending(load(true), agentDir);
  assert.deepEqual(first.allow, ["bash(ls)"]);
  assert.deepEqual(first.removed, []);
  // Refused: the allow is left out, and asked again next time.
  assert.equal(
    first.settle(false).rules.some((r) => r.list === "allow"),
    false,
  );
  assert.deepEqual(pending(load(true), agentDir).allow, ["bash(ls)"]);
  assert.equal(pending(load(true), agentDir).settle(true).rules.length, 3);
  assert.deepEqual(pending(load(true), agentDir).allow, []);

  writeFileSync(user, '{"permissions":{"allow":["bash(ls)"]}}');
  assert.deepEqual(pending(load(true), agentDir).removed, ["deny bash(x) (user)"]);
  writeFileSync(user, "{");
  assert.equal(load(true).errors.length, 1);
  assert.match(load(true).errors[0] as string, /harness\.json/);
});

test("without any file nothing is stored", () => {
  const agentDir = mkdtempSync(join(root, "agent-"));
  const found = loadRules({ agentDir, cwd: agentDir, trusted: true });
  const state = pending(found, agentDir);
  state.settle(true);
  assert.deepEqual(found.rules, []);
  assert.throws(() => readFileSync(join(agentDir, "harness-accepted.json")));
});
