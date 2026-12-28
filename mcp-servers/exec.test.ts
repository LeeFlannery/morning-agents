import { expect, test } from "bun:test";
import { PATH, run } from "./exec";

test("a command that is not installed is reported, not thrown", async () => {
  expect(await run("no-such-command", ["--version"])).toEqual({
    ok: false,
    stdout: "",
    stderr: "no-such-command is not installed",
  });
});

test("the user's own PATH comes before the usual folders", () => {
  expect(PATH.startsWith(process.env.PATH!)).toBe(true);
  expect(PATH.endsWith("/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin")).toBe(true);
});

test("a failing command keeps its output", async () => {
  expect(await run("sh", ["-c", "echo out; echo err >&2; exit 3"])).toEqual({ ok: false, stdout: "out\n", stderr: "err\n" });
});
