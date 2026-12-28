/** The `hooks` list of `harness.json`: what it may hold. */

export type HookEvent = "session_start" | "after_edit" | "before_settle" | "needs_attention";
export interface Hook {
  event: HookEvent;
  /** Which changed files the hook is for, on the two file events. All files if absent. */
  match?: string | undefined;
  command: string[];
  /** Seconds. */
  timeout: number;
}

export const DEFAULT_TIMEOUT = 60;
const MAX_TIMEOUT = 3600;
const EVENTS: string[] = ["session_start", "after_edit", "before_settle", "needs_attention"];
const KEYS = ["event", "match", "command", "timeout"];
const FILE = "{file}";

function parseHook(value: unknown): Hook {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("a hook is not an object");
  }
  const unknown = Object.keys(value).find((key) => !KEYS.includes(key));
  if (unknown !== undefined) throw new Error(`hook: unknown key "${unknown}"`);
  const { event, match, command, timeout = DEFAULT_TIMEOUT } = value as Record<string, unknown>;
  if (typeof event !== "string" || !EVENTS.includes(event)) {
    throw new Error(`hook: unknown event ${JSON.stringify(event)}`);
  }
  if (
    !Array.isArray(command) ||
    !command.length ||
    !command.every((word) => typeof word === "string" && word !== "")
  ) {
    throw new Error(`${event} hook: "command" is a list of arguments, not a shell line`);
  }
  if (typeof timeout !== "number" || !(timeout > 0 && timeout <= MAX_TIMEOUT)) {
    throw new Error(`${event} hook: "timeout" is a number of seconds up to ${MAX_TIMEOUT}`);
  }
  if (match !== undefined) {
    if (typeof match !== "string" || !match) throw new Error(`${event} hook: "match" is a pattern`);
    if (event !== "after_edit" && event !== "before_settle") {
      throw new Error(`${event} hook: "match" has no meaning here`);
    }
  }
  // The file name is one whole argument, so that it can never become an option or a second word.
  const misplaced = (command as string[]).some(
    (word, i) => word.includes(FILE) && (word !== FILE || i === 0 || event !== "after_edit"),
  );
  if (misplaced) {
    throw new Error(`${event} hook: ${FILE} is one whole argument of an after_edit hook`);
  }
  return {
    event: event as HookEvent,
    match: match as string | undefined,
    command: command as string[],
    timeout,
  };
}

export function parseHooks(value: unknown): Hook[] {
  if (!Array.isArray(value)) throw new Error("hooks: not a list");
  return value.map(parseHook);
}
