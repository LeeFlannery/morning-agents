import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { version } from "../package.json";
import { run } from "../exec";
import { parseDoctor } from "./doctor";

const server = new McpServer({
  name: "homebrew-mcp",
  version,
});

// ─── list_outdated ────────────────────────────────────────────────────────────

server.tool(
  "list_outdated",
  "List all outdated Homebrew formulae and casks",
  {},
  async () => {
    const { stdout, stderr } = await run("brew", ["outdated", "--json=v2"]);

    if (!stdout.trim()) {
      return {
        content: [{
          type: "text",
          text: JSON.stringify({ error: "brew not available or no output", stderr }),
        }],
      };
    }

    let parsed: { formulae?: any[]; casks?: any[] };
    try {
      parsed = JSON.parse(stdout);
    } catch {
      return {
        content: [{
          type: "text",
          text: JSON.stringify({ error: "Failed to parse brew output", raw: stdout }),
        }],
      };
    }

    const formulae = (parsed.formulae ?? []).map((f: any) => ({
      name: f.name,
      current: f.installed_versions?.[0] ?? "unknown",
      latest: f.current_version,
      pinned: f.pinned ?? false,
    }));

    const casks = (parsed.casks ?? []).map((c: any) => ({
      name: c.name,
      current: c.installed_versions?.[0] ?? "unknown",
      latest: c.current_version,
    }));

    return {
      content: [{
        type: "text",
        text: JSON.stringify({ formulae, casks }),
      }],
    };
  }
);

// ─── get_package_info ─────────────────────────────────────────────────────────

server.tool(
  "get_package_info",
  "Get details about a specific Homebrew package",
  { name: z.string().describe("Package name (formula or cask)") },
  async ({ name }) => {
    const { stdout, stderr } = await run("brew", ["info", "--json=v2", name]);

    if (!stdout.trim()) {
      return {
        content: [{
          type: "text",
          text: JSON.stringify({ error: `Package '${name}' not found or brew unavailable`, stderr }),
        }],
      };
    }

    let parsed: { formulae?: any[]; casks?: any[] };
    try {
      parsed = JSON.parse(stdout);
    } catch {
      return {
        content: [{
          type: "text",
          text: JSON.stringify({ error: "Failed to parse brew info output", raw: stdout }),
        }],
      };
    }

    const item = parsed.formulae?.[0] ?? parsed.casks?.[0];
    if (!item) {
      return {
        content: [{
          type: "text",
          text: JSON.stringify({ error: `No info found for '${name}'` }),
        }],
      };
    }

    const info = {
      name: item.name ?? item.token,
      version: item.versions?.stable ?? item.version ?? "unknown",
      desc: item.desc ?? "",
      homepage: item.homepage ?? "",
      dependencies: item.dependencies ?? [],
      installed_on: item.installed?.[0]?.installed_on_request
        ? item.installed[0].built_as_bottle
          ? "bottle"
          : "source"
        : null,
    };

    return {
      content: [{ type: "text", text: JSON.stringify(info) }],
    };
  }
);

// ─── get_doctor_status ────────────────────────────────────────────────────────

server.tool(
  "get_doctor_status",
  "Run brew doctor and return health warnings",
  {},
  async () => {
    const { stdout, stderr } = await run("brew", ["doctor"]);
    return {
      content: [{
        type: "text",
        text: JSON.stringify(parseDoctor(`${stdout}\n${stderr}`)),
      }],
    };
  }
);

// ─── Start server ─────────────────────────────────────────────────────────────

const transport = new StdioServerTransport();
await server.connect(transport);
