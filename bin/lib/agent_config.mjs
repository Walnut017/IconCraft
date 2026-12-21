/**
 * Fault-tolerant, atomic, non-destructive multi-agent config & skill installer
 * for Codex, WorkBuddy/CodeBuddy, Claude Code, Antigravity, Cursor, and generic LLMs.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

export const ALL_AGENTS = [
  "codex",
  "workbuddy",
  "codebuddy",
  "claude-code",
  "antigravity",
  "cursor",
  "generic",
];

const FENCE_BEGIN = "<!-- ICONCRAFT:BEGIN -->";
const FENCE_END = "<!-- ICONCRAFT:END -->";

export function stripBom(text) {
  return text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
}

export function atomicWrite(filePath, content, { dryRun = false } = {}) {
  if (dryRun) return;
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const tmp = `${filePath}.iconcraft.tmp.${process.pid}.${Date.now()}`;
  fs.writeFileSync(tmp, content, { encoding: "utf8" });
  fs.renameSync(tmp, filePath);
}

function makeBackup(filePath, { dryRun = false } = {}) {
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const bak = `${filePath}.iconcraft.bak.${stamp}`;
  if (!dryRun && fs.existsSync(filePath)) {
    fs.copyFileSync(filePath, bak);
  }
  return bak;
}

export function buildMcpServerEntry({ pythonExe, appDir, homeDir, fullPower = true }) {
  return {
    command: pythonExe,
    args: fullPower ? ["-m", "iconcraft", "mcp"] : ["-S", "-m", "iconcraft", "mcp"],
    env: {
      PYTHONPATH: appDir,
      ICONCRAFT_HOME: homeDir,
      PYTHONUTF8: "1",
      PYTHONIOENCODING: "utf-8",
      PYTHONNOUSERSITE: "1",
    },
  };
}

export function mergeJsonMcp(filePath, serverEntry, { dryRun = false, backups = [] } = {}) {
  let existing = {};
  if (fs.existsSync(filePath)) {
    const raw = stripBom(fs.readFileSync(filePath, "utf8")).trim();
    if (raw) {
      try {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          existing = parsed;
        } else {
          backups.push(makeBackup(filePath, { dryRun }));
          existing = {};
        }
      } catch {
        backups.push(makeBackup(filePath, { dryRun }));
        existing = {};
      }
    }
  }
  if (!existing.mcpServers || typeof existing.mcpServers !== "object" || Array.isArray(existing.mcpServers)) {
    existing.mcpServers = {};
  }
  existing.mcpServers.iconcraft = serverEntry;
  atomicWrite(filePath, `${JSON.stringify(existing, null, 2)}\n`, { dryRun });
  return filePath;
}

export function removeJsonMcp(filePath, { dryRun = false } = {}) {
  if (!fs.existsSync(filePath)) return false;
  let parsed;
  try {
    parsed = JSON.parse(stripBom(fs.readFileSync(filePath, "utf8")));
  } catch {
    return false;
  }
  if (!parsed || typeof parsed !== "object" || !parsed.mcpServers || !("iconcraft" in parsed.mcpServers)) {
    return false;
  }
  delete parsed.mcpServers.iconcraft;
  atomicWrite(filePath, `${JSON.stringify(parsed, null, 2)}\n`, { dryRun });
  return true;
}

function stripCodexIconcraftTables(tomlText) {
  const lines = tomlText.replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let skip = false;
  for (const line of lines) {
    const m = line.match(/^\s*\[([^\]]+)\]\s*$/);
    if (m) {
      const hdr = m[1].trim();
      skip = hdr === "mcp_servers.iconcraft" || hdr.startsWith("mcp_servers.iconcraft.");
      if (skip) continue;
    }
    if (!skip) out.push(line);
  }
  return out.join("\n").replace(/\n{3,}/g, "\n\n").trimEnd();
}

export function mergeCodexToml(filePath, serverEntry, { dryRun = false } = {}) {
  const prev = fs.existsSync(filePath) ? stripBom(fs.readFileSync(filePath, "utf8")) : "";
  const cleaned = stripCodexIconcraftTables(prev);
  const envPairs = Object.entries(serverEntry.env || {})
    .map(([k, v]) => `${k} = ${JSON.stringify(String(v))}`)
    .join(", ");
  const block = [
    "[mcp_servers.iconcraft]",
    `command = ${JSON.stringify(serverEntry.command)}`,
    `args = [${serverEntry.args.map((a) => JSON.stringify(a)).join(", ")}]`,
    "startup_timeout_sec = 30",
    `env = { ${envPairs} }`,
  ].join("\n");
  const updated = cleaned ? `${cleaned}\n\n${block}\n` : `${block}\n`;
  atomicWrite(filePath, updated, { dryRun });
  return filePath;
}

export function removeCodexToml(filePath, { dryRun = false } = {}) {
  if (!fs.existsSync(filePath)) return false;
  const prev = stripBom(fs.readFileSync(filePath, "utf8"));
  if (!/^\s*\[mcp_servers\.iconcraft(\.|\])/m.test(prev)) return false;
  const cleaned = stripCodexIconcraftTables(prev);
  atomicWrite(filePath, cleaned ? `${cleaned}\n` : "", { dryRun });
  return true;
}

export function mergeFencedMarkdown(filePath, bodyContent, { dryRun = false } = {}) {
  const fenced = `${FENCE_BEGIN}\n${bodyContent.trim()}\n${FENCE_END}`;
  const prev = fs.existsSync(filePath) ? stripBom(fs.readFileSync(filePath, "utf8")).replace(/\r\n/g, "\n") : "";
  const pattern = new RegExp(`${FENCE_BEGIN}[\\s\\S]*?${FENCE_END}`, "m");
  let next;
  if (pattern.test(prev)) {
    next = prev.replace(pattern, fenced).trimEnd() + "\n";
  } else if (prev.trim()) {
    next = `${prev.trimEnd()}\n\n${fenced}\n`;
  } else {
    next = `${fenced}\n`;
  }
  atomicWrite(filePath, next, { dryRun });
  return filePath;
}

export function removeFencedMarkdown(filePath, { dryRun = false } = {}) {
  if (!fs.existsSync(filePath)) return false;
  const prev = stripBom(fs.readFileSync(filePath, "utf8")).replace(/\r\n/g, "\n");
  const pattern = new RegExp(`\\n*${FENCE_BEGIN}[\\s\\S]*?${FENCE_END}\\n*`, "m");
  if (!pattern.test(prev)) return false;
  const next = prev.replace(pattern, "\n\n").trim();
  atomicWrite(filePath, next ? `${next}\n` : "", { dryRun });
  return true;
}

function renderAgentsMdBlock(appDir, pythonExe) {
  return [
    "## IconCraft v4.0 — Offline Visual Design OS",
    "",
    "Route design, slides, posters, charts, diagrams, WeChat 2026 HTML, and editable PPTX tasks through **IconCraft v4.0** (100% offline, 21,393+ icons, 17 multi-style font packs, 10 WCAG AA themes, 14 archetypes, 8 art directions, 18 shapes, 9 textures, 7 vector charts, 8 diagram types + Mermaid, 18 components, 24 lint rules, ECMA-376 OOXML validator).",
    "",
    "- **3-Step Golden Workflow (MCP v4 `2025-06-18`)**: `iconcraft_plan` -> `iconcraft_compose` (bounded Auto-Heal <=2 rounds + monotonic rollback) -> `iconcraft_refine` (SHA-256 Edit Locality).",
    `- **CLI**: \`"${pythonExe}" -m iconcraft <doctor|plan|compose|refine|brand|search|catalog|lint|eval|review|mcp>\` (runtime root: \`${appDir}\`).`,
    "- **Hard Rules**: Zero external CDN/font/image URLs; never hand-code complex icon `<path>` elements; keep `content_digest` zero-loss; always pass strict lint (`IC001`–`IC206`, OOXML).",
  ].join("\n");
}

function renderPlaybook(targetLabel, appDir, pythonExe) {
  return [
    "---",
    "name: iconcraft",
    "description: Offline-first visual design system & orchestrator (21k+ icons, 17 multi-style font packs, 10 WCAG AA themes, 14 archetypes, 8 art directions, 18 shapes, 9 local textures/backdrops, 7 vector charts, 8 diagram types + Mermaid, 18 components, DOM-measured editable PPTX, WeChat 2026 adapter, DTCG Brand Kit, bounded Auto-Heal, and zero-loss MCP v4).",
    "---",
    "",
    `# IconCraft v4.0 — Agent Playbook (${targetLabel})`,
    "",
    "Use IconCraft's **100% offline, SHA-256 locked** design system instead of hand-coding raw SVG paths, arbitrary hex colors, or external CDN URLs.",
    "",
    "## 3-Step Golden Workflow (Lowest Token Cost)",
    "",
    "1. **Plan (`iconcraft_plan` / `iconcraft plan`)**: Convert Markdown/outline/spec into Canonical Document IR v4 with intent routing, anti-monotony archetype rhythm, cross-slide icon deduplication, and zero-loss pagination. Returns compact summary + `ir_handle` (`ResourceLink`).",
    "2. **Compose & Auto-Heal (`iconcraft_compose` / `iconcraft compose`)**: Export HTML / 2×-3× PNG / PDF / WeChat 2026 HTML / DOM-measured editable DrawingML PPTX, run all 24 lint rules + ECMA-376 validator, and run bounded Auto-Heal (<=2 rounds with monotonic rollback & `content_digest` lock).",
    "3. **Surgical Refine (`iconcraft_refine` / `iconcraft refine`)**: Patch a single `page_id` or `node_id` without touching sibling pages (SHA-256 Edit Locality).",
    "",
    "## Zero-Loss MCP v4 Rules (`2025-06-18`)",
    "",
    "- Default `detail='summary'` keeps every response `< 1,500 Tokens` via `ResourceLink` dual-channel handles (`bundle_handle`, `theme_handle`, `ir_handle`).",
    "- Pass `detail='index'` + `offset`/`limit` to browse vaults, or `detail='full'` / `resources/read(resource_uri)` when full CSS/SVG source bytes are needed.",
    `- Runtime CLI fallback: \`"${pythonExe}" -m iconcraft doctor\` (installed at \`${appDir}\`).`,
    "",
    "## Hard Rules",
    "",
    "- Never emit external URLs (`https://fonts.googleapis.com`, CDNs, remote `<img>` links).",
    "- Never hand-code complex icon `<path>` elements or uncalibrated hex colors; resolve via `iconcraft_bundle` / `iconcraft_theme`.",
    "- Always use `--pptx-mode editable` (default in `compose`) for DOM-measured editable PowerPoint slides.",
    "- Always pass strict lint (`IC001`–`IC012`, `IC101`–`IC106`, `IC201`–`IC206`, ECMA-376 OOXML) before finalizing.",
    "",
  ].join("\n");
}

function renderOpenAiYaml() {
  return [
    "interface:",
    '  display_name: "IconCraft v4.0"',
    '  short_description: "Offline design OS: 3-step plan/compose/refine, 21k+ icons, 17 fonts, DOM PPTX, WeChat 2026 & MCP v4"',
    '  default_prompt: "Use IconCraft\'s 3-step workflow (plan -> compose -> refine) to design, auto-heal, export, and lint an offline visual artifact."',
    "",
  ].join("\n");
}

function renderClaudePluginJson() {
  return `${JSON.stringify(
    {
      name: "iconcraft",
      version: "4.0.0",
      description:
        "Offline-first visual design system & orchestrator (21k+ icons, 17 fonts, 14 archetypes, 8 art directions, DTCG Brand Kit, DOM-measured editable PPTX, WeChat 2026, Auto-Heal & zero-loss MCP v4).",
      mcpServers: "./.mcp.json",
      skills: "./.claude/skills",
    },
    null,
    2,
  )}\n`;
}

export function detectInstalledAgents(userHome = os.homedir()) {
  const detected = new Set(["generic"]);
  if (fs.existsSync(path.join(userHome, ".codex")) || fs.existsSync(path.join(userHome, ".agents"))) {
    detected.add("codex");
  }
  if (fs.existsSync(path.join(userHome, ".workbuddy"))) {
    detected.add("workbuddy");
  }
  if (fs.existsSync(path.join(userHome, ".codebuddy"))) {
    detected.add("codebuddy");
  }
  if (fs.existsSync(path.join(userHome, ".claude")) || fs.existsSync(path.join(userHome, ".claude.json"))) {
    detected.add("claude-code");
  }
  if (
    fs.existsSync(path.join(userHome, ".gemini", "config")) ||
    fs.existsSync(path.join(userHome, ".gemini", "antigravity")) ||
    fs.existsSync(path.join(userHome, ".gemini", "antigravity-cli"))
  ) {
    detected.add("antigravity");
  }
  if (fs.existsSync(path.join(userHome, ".cursor"))) {
    detected.add("cursor");
  }
  // If only generic was detected, register Codex & WorkBuddy proactively so they work out of the box
  if (detected.size === 1) {
    detected.add("codex");
    detected.add("workbuddy");
    detected.add("claude-code");
    detected.add("antigravity");
  }
  return Array.from(detected);
}

export function parseAgentList(rawAgents, userHome = os.homedir()) {
  const s = String(rawAgents || "all").trim().toLowerCase();
  if (!s || s === "all") return [...ALL_AGENTS];
  if (s === "auto") return detectInstalledAgents(userHome);
  const parts = s.split(",").map((x) => x.trim()).filter(Boolean);
  const invalid = parts.filter((x) => !ALL_AGENTS.includes(x));
  if (invalid.length > 0) {
    throw new Error(`Unknown agent target(s): ${invalid.join(", ")}. Valid: ${ALL_AGENTS.join(", ")}, all, auto`);
  }
  return Array.from(new Set(parts));
}

function writeSkillDir(skillDir, targetLabel, appDir, pythonExe, { dryRun, withOpenAiYaml = false, written }) {
  const skillMd = path.join(skillDir, "SKILL.md");
  atomicWrite(skillMd, renderPlaybook(targetLabel, appDir, pythonExe), { dryRun });
  written.push(skillMd);
  if (withOpenAiYaml) {
    const oy = path.join(skillDir, "agents", "openai.yaml");
    atomicWrite(oy, renderOpenAiYaml(), { dryRun });
    written.push(oy);
  }
}

export function configureAgents({
  agents,
  scope = "user",
  projectDir = process.cwd(),
  userHome = os.homedir(),
  homeDir,
  appDir,
  pythonExe,
  fullPower = true,
  dryRun = false,
}) {
  const entry = buildMcpServerEntry({ pythonExe, appDir, homeDir, fullPower });
  const written = [];
  const backups = [];
  const scopes = scope === "both" ? ["user", "project"] : [scope];
  const mdBlock = renderAgentsMdBlock(appDir, pythonExe);
  const mark = (p) => {
    if (!written.includes(p)) written.push(p);
  };
  const writeSkillUnique = (dir, label, opts = {}) => {
    const list = [];
    writeSkillDir(dir, label, appDir, pythonExe, { dryRun, withOpenAiYaml: Boolean(opts.withOpenAiYaml), written: list });
    list.forEach(mark);
  };

  for (const sc of scopes) {
    const base = sc === "user" ? path.resolve(userHome) : path.resolve(projectDir);

    if (agents.includes("codex")) {
      const tomlP = path.join(base, ".codex", "config.toml");
      mergeCodexToml(tomlP, entry, { dryRun });
      mark(tomlP);
      writeSkillUnique(path.join(base, ".agents", "skills", "iconcraft"), "Codex / Antigravity / Generic", { withOpenAiYaml: true });
      const agMd = sc === "user" ? path.join(base, ".codex", "AGENTS.md") : path.join(base, "AGENTS.md");
      mergeFencedMarkdown(agMd, mdBlock, { dryRun });
      mark(agMd);
    }

    if (agents.includes("workbuddy")) {
      const wMcp = path.join(base, ".workbuddy", "mcp.json");
      mergeJsonMcp(wMcp, entry, { dryRun, backups });
      mark(wMcp);
      writeSkillUnique(path.join(base, ".workbuddy", "skills", "iconcraft"), "WorkBuddy");
      // Dual-register CodeBuddy engine paths so WorkBuddy/CodeBuddy variants both find IconCraft
      const cMcp = path.join(base, ".codebuddy", "mcp.json");
      mergeJsonMcp(cMcp, entry, { dryRun, backups });
      mark(cMcp);
      writeSkillUnique(path.join(base, ".codebuddy", "skills", "iconcraft"), "WorkBuddy / CodeBuddy");
    }

    if (agents.includes("codebuddy")) {
      const cMcp = path.join(base, ".codebuddy", "mcp.json");
      mergeJsonMcp(cMcp, entry, { dryRun, backups });
      mark(cMcp);
      writeSkillUnique(path.join(base, ".codebuddy", "skills", "iconcraft"), "CodeBuddy");
    }

    if (agents.includes("claude-code")) {
      const mcpP = sc === "user" ? path.join(base, ".claude.json") : path.join(base, ".mcp.json");
      mergeJsonMcp(mcpP, entry, { dryRun, backups });
      mark(mcpP);
      writeSkillUnique(path.join(base, ".claude", "skills", "iconcraft"), "Claude Code");
      if (sc === "project") {
        const pl = path.join(base, ".claude-plugin", "plugin.json");
        atomicWrite(pl, renderClaudePluginJson(), { dryRun });
        mark(pl);
        const cm = path.join(base, "CLAUDE.md");
        mergeFencedMarkdown(cm, mdBlock, { dryRun });
        mark(cm);
      }
    }

    if (agents.includes("antigravity")) {
      if (sc === "user") {
        const primaryMcp = path.join(base, ".gemini", "config", "mcp_config.json");
        mergeJsonMcp(primaryMcp, entry, { dryRun, backups });
        mark(primaryMcp);
        writeSkillUnique(path.join(base, ".gemini", "config", "skills", "iconcraft"), "Antigravity");
        writeSkillUnique(path.join(base, ".agents", "skills", "iconcraft"), "Codex / Antigravity / Generic");
        // Sync alternate Antigravity desktop/CLI paths whenever their parent directory exists
        for (const altSub of ["antigravity", "antigravity-cli"]) {
          const altRoot = path.join(base, ".gemini", altSub);
          if (fs.existsSync(altRoot)) {
            const altMcp = path.join(altRoot, "mcp_config.json");
            mergeJsonMcp(altMcp, entry, { dryRun, backups });
            mark(altMcp);
            writeSkillUnique(path.join(altRoot, "skills", "iconcraft"), "Antigravity");
          }
        }
      } else {
        const projMcp = path.join(base, ".agents", "mcp_config.json");
        mergeJsonMcp(projMcp, entry, { dryRun, backups });
        mark(projMcp);
        writeSkillUnique(path.join(base, ".agents", "skills", "iconcraft"), "Codex / Antigravity / Generic");
      }
    }

    if (agents.includes("cursor")) {
      const curMcp = path.join(base, ".cursor", "mcp.json");
      mergeJsonMcp(curMcp, entry, { dryRun, backups });
      mark(curMcp);
      writeSkillUnique(path.join(base, ".cursor", "skills", "iconcraft"), "Cursor");
    }

    if (agents.includes("generic")) {
      if (sc === "user") {
        const tpl = path.join(homeDir, "mcp-config.json");
        mergeJsonMcp(tpl, entry, { dryRun, backups });
        mark(tpl);
        writeSkillUnique(path.join(base, ".agents", "skills", "iconcraft"), "Codex / Antigravity / Generic");
      } else {
        const projMcp = path.join(base, ".mcp.json");
        mergeJsonMcp(projMcp, entry, { dryRun, backups });
        mark(projMcp);
        writeSkillUnique(path.join(base, ".agents", "skills", "iconcraft"), "Codex / Antigravity / Generic");
        const agMd = path.join(base, "AGENTS.md");
        mergeFencedMarkdown(agMd, mdBlock, { dryRun });
        mark(agMd);
      }
    }
  }

  return { files: written, backups, serverEntry: entry };
}

export function verifyAgentConfigs(files) {
  const checks = [];
  let allOk = true;
  for (const fp of files) {
    let ok = fs.existsSync(fp);
    let reason = ok ? "ok" : "missing";
    if (ok && fp.endsWith(".json")) {
      try {
        const data = JSON.parse(stripBom(fs.readFileSync(fp, "utf8")));
        if (fp.endsWith("mcp.json") || fp.endsWith("mcp_config.json") || fp.endsWith(".claude.json")) {
          ok = Boolean(data?.mcpServers?.iconcraft?.command);
          reason = ok ? "ok" : "missing mcpServers.iconcraft";
        }
      } catch (err) {
        ok = false;
        reason = `invalid json: ${err.message}`;
      }
    } else if (ok && fp.endsWith(".toml")) {
      const txt = fs.readFileSync(fp, "utf8");
      ok = /^\s*\[mcp_servers\.iconcraft\]/m.test(txt);
      reason = ok ? "ok" : "missing [mcp_servers.iconcraft]";
    } else if (ok && fp.endsWith("SKILL.md")) {
      const txt = fs.readFileSync(fp, "utf8");
      ok = txt.includes("name: iconcraft");
      reason = ok ? "ok" : "missing frontmatter";
    }
    if (!ok) allOk = false;
    checks.push({ file: fp, ok, reason });
  }
  return { ok: allOk, checks };
}

export function removeAgentConfigs({
  agents = ALL_AGENTS,
  scope = "user",
  projectDir = process.cwd(),
  userHome = os.homedir(),
  homeDir,
  dryRun = false,
}) {
  const removed = [];
  const scopes = scope === "both" ? ["user", "project"] : [scope];
  const rmDir = (dir) => {
    if (fs.existsSync(dir)) {
      if (!dryRun) fs.rmSync(dir, { recursive: true, force: true });
      removed.push(dir);
    }
  };

  for (const sc of scopes) {
    const base = sc === "user" ? path.resolve(userHome) : path.resolve(projectDir);

    if (agents.includes("codex")) {
      const tomlP = path.join(base, ".codex", "config.toml");
      if (removeCodexToml(tomlP, { dryRun })) removed.push(tomlP);
      rmDir(path.join(base, ".agents", "skills", "iconcraft"));
      const agMd = sc === "user" ? path.join(base, ".codex", "AGENTS.md") : path.join(base, "AGENTS.md");
      if (removeFencedMarkdown(agMd, { dryRun })) removed.push(agMd);
    }
    if (agents.includes("workbuddy")) {
      for (const nm of [".workbuddy", ".codebuddy"]) {
        const mp = path.join(base, nm, "mcp.json");
        if (removeJsonMcp(mp, { dryRun })) removed.push(mp);
        rmDir(path.join(base, nm, "skills", "iconcraft"));
      }
    }
    if (agents.includes("codebuddy")) {
      const mp = path.join(base, ".codebuddy", "mcp.json");
      if (removeJsonMcp(mp, { dryRun })) removed.push(mp);
      rmDir(path.join(base, ".codebuddy", "skills", "iconcraft"));
    }
    if (agents.includes("claude-code")) {
      const mp = sc === "user" ? path.join(base, ".claude.json") : path.join(base, ".mcp.json");
      if (removeJsonMcp(mp, { dryRun })) removed.push(mp);
      rmDir(path.join(base, ".claude", "skills", "iconcraft"));
      if (sc === "project") {
        const pl = path.join(base, ".claude-plugin", "plugin.json");
        if (fs.existsSync(pl)) {
          if (!dryRun) fs.rmSync(pl, { force: true });
          removed.push(pl);
        }
        const cm = path.join(base, "CLAUDE.md");
        if (removeFencedMarkdown(cm, { dryRun })) removed.push(cm);
      }
    }
    if (agents.includes("antigravity")) {
      if (sc === "user") {
        const pm = path.join(base, ".gemini", "config", "mcp_config.json");
        if (removeJsonMcp(pm, { dryRun })) removed.push(pm);
        rmDir(path.join(base, ".gemini", "config", "skills", "iconcraft"));
        rmDir(path.join(base, ".agents", "skills", "iconcraft"));
        for (const altSub of ["antigravity", "antigravity-cli"]) {
          const altRoot = path.join(base, ".gemini", altSub);
          if (fs.existsSync(altRoot)) {
            const am = path.join(altRoot, "mcp_config.json");
            if (removeJsonMcp(am, { dryRun })) removed.push(am);
            rmDir(path.join(altRoot, "skills", "iconcraft"));
          }
        }
      } else {
        const pm = path.join(base, ".agents", "mcp_config.json");
        if (removeJsonMcp(pm, { dryRun })) removed.push(pm);
        rmDir(path.join(base, ".agents", "skills", "iconcraft"));
      }
    }
    if (agents.includes("cursor")) {
      const cm = path.join(base, ".cursor", "mcp.json");
      if (removeJsonMcp(cm, { dryRun })) removed.push(cm);
      rmDir(path.join(base, ".cursor", "skills", "iconcraft"));
    }
    if (agents.includes("generic")) {
      if (sc === "user") {
        const tpl = path.join(homeDir, "mcp-config.json");
        if (removeJsonMcp(tpl, { dryRun })) removed.push(tpl);
        rmDir(path.join(base, ".agents", "skills", "iconcraft"));
      } else {
        const pm = path.join(base, ".mcp.json");
        if (removeJsonMcp(pm, { dryRun })) removed.push(pm);
        rmDir(path.join(base, ".agents", "skills", "iconcraft"));
        const agMd = path.join(base, "AGENTS.md");
        if (removeFencedMarkdown(agMd, { dryRun })) removed.push(agMd);
      }
    }
  }
  return Array.from(new Set(removed));
}
