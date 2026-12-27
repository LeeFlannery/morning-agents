import { expect, test } from "bun:test";
import { parseDoctor } from "./doctor";

test("a warning keeps the names brew prints after a blank line", () => {
  const { healthy, warnings } = parseDoctor(`Please note that these warnings are just used to help the Homebrew maintainers.

Warning: Some installed formulae are deprecated or disabled.
You should find replacements for the following formulae:

  openssl@3.0

Warning: You have unlinked kegs in your Cellar.

Run \`brew link\` on these:
  openssl@4
`);
  expect(healthy).toBe(false);
  expect(warnings).toHaveLength(2);
  expect(warnings[0]).toStartWith("Warning: Some installed formulae");
  expect(warnings[0]).toEndWith("openssl@3.0");
  expect(warnings[1]).toEndWith("openssl@4");
});

test("a healthy system has no warnings", () => {
  expect(parseDoctor("Your system is ready to brew.\n")).toEqual({ healthy: true, warnings: [] });
});

test("empty output is not healthy", () => {
  expect(parseDoctor("")).toEqual({ healthy: false, warnings: [] });
});
