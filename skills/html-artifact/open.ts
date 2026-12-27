/** Open an HTML file in the default browser: `node open.ts <file.html>`. */
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

/** The command that opens a file, by system. No shell: the path is one argument. */
export function opener(
  platform: string,
  env: Record<string, string | undefined>,
  file: string,
): [string, string[]] {
  if (platform === "win32") return ["rundll32", ["url.dll,FileProtocolHandler", file]];
  if (platform === "darwin") return ["open", [file]];
  return [env.WSL_DISTRO_NAME ? "wslview" : "xdg-open", [file]];
}

function main(path: string | undefined): number {
  const file = path ? resolve(path) : "";
  if (!/\.html?$/i.test(file) || !existsSync(file)) {
    console.error("usage: node open.ts <existing file.html>");
    return 2;
  }
  const [command, args] = opener(process.platform, process.env, file);
  const result = spawnSync(command, args, { stdio: "ignore", timeout: 30_000 });
  if (result.error || result.status !== 0) {
    console.error(`could not open it with ${command}: open ${file} by hand`);
    return 1;
  }
  console.log(`opened ${file}`);
  return 0;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  process.exitCode = main(process.argv[2]);
}
