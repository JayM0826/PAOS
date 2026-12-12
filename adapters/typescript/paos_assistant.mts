import { spawnSync } from "node:child_process";
import { isAbsolute, resolve } from "node:path";
import { parseArgs } from "node:util";

const prompts = new Set([
  "show the temperature",
  "what is the temperature",
  "read the temperature",
  "查询温度",
  "读取温度",
  "现在多少度",
]);

const options = {
  "bin-dir": { type: "string" },
  socket: { type: "string" },
  grant: { type: "string" },
  run: { type: "string" },
  invocation: { type: "string" },
  key: { type: "string" },
  help: { type: "boolean", short: "h" },
} as const;

const usage =
  "Usage: node paos_assistant.mts --bin-dir DIR --socket PATH --grant ID " +
  "--run ID --invocation ID --key KEY PROMPT";

function invalid(message: string): 2 {
  process.stderr.write(`${message}\n${usage}\n`);
  return 2;
}

function unavailable(message: string, retryable: boolean): 1 {
  process.stderr.write(JSON.stringify({ code: "UNAVAILABLE", message, retryable }) + "\n");
  return 1;
}

function main(args: string[]): number {
  const parsed = parseArgs({ args, options, allowPositionals: true });
  const { "bin-dir": binDir, socket, grant, run, invocation, key, help } = parsed.values;
  if (help) {
    process.stdout.write(usage + "\n");
    return 0;
  }
  const [prompt] = parsed.positionals;
  if (parsed.positionals.length !== 1 || prompt === undefined ||
      !binDir || !socket || !grant || !run || !invocation || !key) {
    return invalid("Supply all six options and one prompt.");
  }
  if (!isAbsolute(socket)) {
    return invalid("--socket must be an absolute path.");
  }
  if ([...prompt].length > 160) {
    return invalid("The offline prompt may contain at most 160 characters.");
  }
  const normalized = prompt.toLowerCase().trim().replace(/\s+/gu, " ").replace(/[.?!。？！]+$/u, "");
  if (!prompts.has(normalized)) {
    return invalid("The offline pilot supports a temperature read.");
  }

  const child = spawnSync(
    resolve(binDir, "paos-locald"),
    ["call", socket, grant, run, invocation, key],
    { stdio: ["ignore", "inherit", "inherit"], timeout: 10_000, killSignal: "SIGKILL" },
  );
  const error = child.error as NodeJS.ErrnoException | undefined;
  if (error?.code === "ETIMEDOUT" || child.signal) {
    return unavailable("The local client was interrupted. Retry with the same invocation ID and key.", true);
  }
  if (error || child.status === null) {
    return unavailable("Could not start the trusted PAOS local client.", false);
  }
  return child.status;
}

try {
  process.exitCode = main(process.argv.slice(2));
} catch (error) {
  if (error instanceof TypeError && "code" in error && String(error.code).startsWith("ERR_PARSE_ARGS_")) {
    process.exitCode = invalid(error.message);
  } else {
    throw error;
  }
}
