#!/usr/bin/env node
/**
 * IconCraft v4.0 — Fault-Tolerant, Zero-Dependency NPX Installer & Full-Power MCP Launcher
 *
 * Usage:
 *   npx -y github:Walnut017/IconCraft [install] [options]
 *   npx -y github:Walnut017/IconCraft doctor [--home <dir>] [--json]
 *   npx -y github:Walnut017/IconCraft mcp
 *   npx -y github:Walnut017/IconCraft uninstall [--agents all] [--scope user|project|both] [--purge]
 */
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  ALL_AGENTS,
  atomicWrite,
  configureAgents,
  parseAgentList,
  removeAgentConfigs,
  verifyAgentConfigs,
} from "./lib/agent_config.mjs";
import {
  IS_WIN,
  discoverPython,
  ensureManagedVenv,
  ensureRenderDeps,
  probeRuntimeCapabilities,
  resolveIconCraftHome,
  venvPythonPath,
} from "./lib/python_env.mjs";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PKG_ROOT = path.resolve(__dirname, "..");
const VERSION = "4.0.0";

const SYNC_ITEMS = [
  "iconcraft",
  "design_system",
  "data",
  "requirements-render.txt",
  "SKILL.md",
  "AGENTS.md",
  "CLAUDE.md",
  "package.json",
  "bin",
];

function parseArgs(argv) {
  const opts = {
    command: "install",
    agents: "all",
    scope: "user",
    dir: process.cwd(),
    home: null,
    python: null,
    link: false,
    coreOnly: false,
    offline: false,
    installBrowser: false,
    noBrowserDownload: false,
    mirror: null,
    skipVerify: false,
    dryRun: false,
    json: false,
    purge: false,
    help: false,
    version: false,
  };

  let i = 0;
  if (argv.length > 0 && !argv[0].startsWith("-")) {
    opts.command = argv[0].toLowerCase();
    i = 1;
  }

  for (; i < argv.length; i++) {
    const a = argv[i];
    const nextVal = () => {
      if (i + 1 >= argv.length) throw new Error(`Missing value for flag ${a}`);
      return argv[++i];
    };
    if (a === "--help" || a === "-h") opts.help = true;
    else if (a === "--version" || a === "-v") opts.version = true;
    else if (a === "--agents") opts.agents = nextVal();
    else if (a.startsWith("--agents=")) opts.agents = a.slice("--agents=".length);
    else if (a === "--scope") opts.scope = nextVal().toLowerCase();
    else if (a.startsWith("--scope=")) opts.scope = a.slice("--scope=".length).toLowerCase();
    else if (a === "--dir") opts.dir = nextVal();
    else if (a.startsWith("--dir=")) opts.dir = a.slice("--dir=".length);
    else if (a === "--home") opts.home = nextVal();
    else if (a.startsWith("--home=")) opts.home = a.slice("--home=".length);
    else if (a === "--python") opts.python = nextVal();
    else if (a.startsWith("--python=")) opts.python = a.slice("--python=".length);
    else if (a === "--mirror") opts.mirror = nextVal();
    else if (a.startsWith("--mirror=")) opts.mirror = a.slice("--mirror=".length);
    else if (a === "--link") opts.link = true;
    else if (a === "--core-only") opts.coreOnly = true;
    else if (a === "--offline") opts.offline = true;
    else if (a === "--install-browser") opts.installBrowser = true;
    else if (a === "--no-browser-download") opts.noBrowserDownload = true;
    else if (a === "--skip-verify") opts.skipVerify = true;
    else if (a === "--dry-run") opts.dryRun = true;
    else if (a === "--json") opts.json = true;
    else if (a === "--purge") opts.purge = true;
    else throw new Error(`Unknown flag: ${a}`);
  }

  if (!["user", "project", "both"].includes(opts.scope)) {
    throw new Error(`Invalid --scope "${opts.scope}". Use user, project, or both.`);
  }
  return opts;
}

function printHelp() {
  const text = `IconCraft v${VERSION} — Fault-Tolerant Offline Design OS Installer & MCP v4 Launcher

Usage:
  npx -y github:Walnut017/IconCraft [install] [options]
  npx -y github:Walnut017/IconCraft doctor [--home <dir>] [--json]
  npx -y github:Walnut017/IconCraft mcp
  npx -y github:Walnut017/IconCraft uninstall [options]

Options:
  --agents <list>         all | auto | comma-separated (${ALL_AGENTS.join(",")}) [default: all]
  --scope <scope>         user | project | both [default: user]
  --dir <path>            Project directory when scope includes project [default: cwd]
  --home <path>           Override ICONCRAFT_HOME [default: ~/.iconcraft]
  --python <path>         Explicit Python 3.11+ interpreter
  --link                  Use current package directory instead of copying into <home>/app
  --core-only             Skip pip/Chromium installs (pure stdlib core + all offline vaults)
  --offline               Air-gapped mode (no network downloads of Python, pip, or Chromium)
  --install-browser       Force Playwright Chromium install even if Chrome/Edge exists
  --no-browser-download   Skip Chromium download if missing
  --mirror <url>          Preferred PyPI mirror URL before default fallback cascade
  --skip-verify           Skip doctor/mcp self-test gates (not recommended)
  --dry-run               Preview all planned actions without writing files
  --json                  Emit machine-readable JSON report to stdout
  --purge                 (uninstall) Also remove user vaults (~/.iconcraft/{icons,shapes,fonts,media,brands})
  -h, --help              Show this help
  -v, --version           Show version
`;
  process.stdout.write(text);
}

function copyFilter(src) {
  const base = path.basename(src);
  if (base === "__pycache__" || base === ".DS_Store" || base.endsWith(".pyc") || base.endsWith(".pyo")) {
    return false;
  }
  return true;
}

function copyRecursive(src, dst) {
  const stat = fs.lstatSync(src);
  if (stat.isDirectory()) {
    fs.mkdirSync(dst, { recursive: true });
    for (const entry of fs.readdirSync(src)) {
      const sChild = path.join(src, entry);
      if (!copyFilter(sChild)) continue;
      copyRecursive(sChild, path.join(dst, entry));
    }
  } else if (stat.isFile()) {
    fs.mkdirSync(path.dirname(dst), { recursive: true });
    fs.copyFileSync(src, dst);
  }
}

function syncAppToHome(pkgRoot, homeDir, { link = false, dryRun = false } = {}) {
  if (link) {
    return { appDir: pkgRoot, mode: "linked" };
  }
  const destDir = path.join(homeDir, "app");
  if (dryRun) {
    return { appDir: destDir, mode: "dry-run-copy" };
  }
  fs.mkdirSync(homeDir, { recursive: true });
  const staging = path.join(homeDir, `app.staging.${process.pid}.${Date.now()}`);
  const oldBak = path.join(homeDir, `app.old.${process.pid}.${Date.now()}`);
  try {
    fs.mkdirSync(staging, { recursive: true });
    for (const item of SYNC_ITEMS) {
      const src = path.join(pkgRoot, item);
      if (!fs.existsSync(src)) continue;
      copyRecursive(src, path.join(staging, item));
    }
    const hadOld = fs.existsSync(destDir);
    if (hadOld) fs.renameSync(destDir, oldBak);
    try {
      fs.renameSync(staging, destDir);
    } catch (swapErr) {
      if (hadOld && fs.existsSync(oldBak) && !fs.existsSync(destDir)) {
        fs.renameSync(oldBak, destDir);
      }
      throw swapErr;
    }
    if (hadOld && fs.existsSync(oldBak)) {
      fs.rmSync(oldBak, { recursive: true, force: true });
    }
    return { appDir: destDir, mode: "copied-atomic" };
  } catch (err) {
    fs.rmSync(staging, { recursive: true, force: true });
    throw err;
  }
}

function ensureUserVaultDirs(homeDir, { dryRun = false } = {}) {
  const names = ["icons", "shapes", "fonts", "media", "brands"];
  const dirs = [];
  for (const nm of names) {
    const p = path.join(homeDir, nm);
    dirs.push(p);
    if (!dryRun) fs.mkdirSync(p, { recursive: true });
  }
  return dirs;
}

function writeCliShims(homeDir, appDir, pythonExe, { dryRun = false } = {}) {
  const binDir = path.join(homeDir, "bin");
  const shCli = path.join(binDir, "iconcraft");
  const shMcp = path.join(binDir, "iconcraft-mcp");
  const cmdCli = path.join(binDir, "iconcraft.cmd");
  const cmdMcp = path.join(binDir, "iconcraft-mcp.cmd");

  const escSh = (s) => `'${String(s).replace(/'/g, "'\\''")}'`;
  const escCmd = (s) => String(s).replace(/"/g, '""');

  const shCliBody = [
    "#!/usr/bin/env sh",
    `export PYTHONPATH=${escSh(appDir)}`,
    `export ICONCRAFT_HOME=${escSh(homeDir)}`,
    "export PYTHONUTF8=1",
    "export PYTHONIOENCODING=utf-8",
    "export PYTHONNOUSERSITE=1",
    `exec ${escSh(pythonExe)} -m iconcraft "$@"`,
    "",
  ].join("\n");

  const shMcpBody = [
    "#!/usr/bin/env sh",
    `export PYTHONPATH=${escSh(appDir)}`,
    `export ICONCRAFT_HOME=${escSh(homeDir)}`,
    "export PYTHONUTF8=1",
    "export PYTHONIOENCODING=utf-8",
    "export PYTHONNOUSERSITE=1",
    `exec ${escSh(pythonExe)} -m iconcraft mcp "$@"`,
    "",
  ].join("\n");

  const cmdCliBody = [
    "@echo off",
    `set "PYTHONPATH=${escCmd(appDir)}"`,
    `set "ICONCRAFT_HOME=${escCmd(homeDir)}"`,
    "set PYTHONUTF8=1",
    "set PYTHONIOENCODING=utf-8",
    "set PYTHONNOUSERSITE=1",
    `"${escCmd(pythonExe)}" -m iconcraft %*`,
    "",
  ].join("\r\n");

  const cmdMcpBody = [
    "@echo off",
    `set "PYTHONPATH=${escCmd(appDir)}"`,
    `set "ICONCRAFT_HOME=${escCmd(homeDir)}"`,
    "set PYTHONUTF8=1",
    "set PYTHONIOENCODING=utf-8",
    "set PYTHONNOUSERSITE=1",
    `"${escCmd(pythonExe)}" -m iconcraft mcp %*`,
    "",
  ].join("\r\n");

  atomicWrite(shCli, shCliBody, { dryRun });
  atomicWrite(shMcp, shMcpBody, { dryRun });
  atomicWrite(cmdCli, cmdCliBody, { dryRun });
  atomicWrite(cmdMcp, cmdMcpBody, { dryRun });
  if (!dryRun && !IS_WIN) {
    fs.chmodSync(shCli, 0o755);
    fs.chmodSync(shMcp, 0o755);
  }
  return [shCli, shMcp, cmdCli, cmdMcp];
}

function runPythonJson(pyExe, appDir, homeDir, args, timeoutMs = 45_000) {
  const res = spawnSync(pyExe, ["-m", "iconcraft", ...args], {
    encoding: "utf8",
    timeout: timeoutMs,
    windowsHide: true,
    env: {
      ...process.env,
      PYTHONPATH: appDir,
      ICONCRAFT_HOME: homeDir,
      PYTHONUTF8: "1",
      PYTHONIOENCODING: "utf-8",
      PYTHONNOUSERSITE: "1",
    },
  });
  if (res.status !== 0) {
    return { ok: false, status: res.status, error: (res.stderr || res.stdout || "").trim().slice(0, 400) };
  }
  try {
    return { ok: true, data: JSON.parse(res.stdout) };
  } catch (err) {
    return { ok: false, error: `Invalid JSON output: ${err.message}` };
  }
}

function verifyInstall(pyExe, appDir, homeDir, writtenFiles) {
  const doctor = runPythonJson(pyExe, appDir, homeDir, ["doctor"]);
  const doctorDs = doctor.data?.design_system || {};
  const doctorOk =
    doctor.ok &&
    doctorDs.lock_verified === true &&
    doctorDs.locked_files === 41 &&
    doctorDs.vendor_verified === true &&
    Number(doctor.data?.icons || 0) >= 21393 &&
    Number(doctorDs.fonts || 0) >= 17 &&
    Number(doctorDs.archetypes || 0) === 14 &&
    Number(doctorDs.art_directions || 0) === 8 &&
    Number(doctorDs.lint_rules || 0) === 24 &&
    Number(doctorDs.mcp_tools || 0) === 17;

  const mcpTest = runPythonJson(pyExe, appDir, homeDir, ["mcp", "--self-test"]);
  const mcpOk =
    mcpTest.ok &&
    mcpTest.data?.ok === true &&
    mcpTest.data?.protocol === "2025-06-18" &&
    mcpTest.data?.tools_count === 17 &&
    mcpTest.data?.resources_count === 10 &&
    mcpTest.data?.hydrate_ok === true;

  const agentCfg = verifyAgentConfigs(writtenFiles);
  return {
    ok: doctorOk && mcpOk && agentCfg.ok,
    doctor: {
      ok: doctorOk,
      icons: doctor.data?.icons ?? 0,
      fonts: doctorDs.fonts ?? 0,
      locked_files: doctorDs.locked_files ?? 0,
      lock_verified: Boolean(doctorDs.lock_verified),
      vendor_verified: Boolean(doctorDs.vendor_verified),
      archetypes: doctorDs.archetypes ?? 0,
      art_directions: doctorDs.art_directions ?? 0,
      lint_rules: doctorDs.lint_rules ?? 0,
      mcp_tools: doctorDs.mcp_tools ?? 0,
      error: doctor.error || null,
    },
    mcp_self_test: {
      ok: mcpOk,
      protocol: mcpTest.data?.protocol || null,
      tools_count: mcpTest.data?.tools_count ?? 0,
      resources_count: mcpTest.data?.resources_count ?? 0,
      bundle_summary_chars: mcpTest.data?.bundle_summary_chars ?? null,
      hydrate_ok: Boolean(mcpTest.data?.hydrate_ok),
      error: mcpTest.error || null,
    },
    agent_configs: agentCfg,
  };
}

function cmdInstall(opts) {
  const homeDir = resolveIconCraftHome(opts.home);
  const venvDir = path.join(homeDir, "runtime", "venv");
  const agents = parseAgentList(opts.agents, os.homedir());
  const warnings = [];

  // 1. Discover Python 3.11+
  const pyRes = discoverPython({
    explicitPython: opts.python,
    venvDir,
    offline: opts.offline,
    dryRun: opts.dryRun,
  });
  warnings.push(...(pyRes.warnings || []));
  if (!pyRes.ok) {
    const fail = { ok: false, stage: "python-discovery", error: pyRes.error, hints: pyRes.hints, warnings };
    emitReport(fail, opts.json);
    process.exit(1);
  }

  // 2. Sync offline asset vaults & runtime atomically
  const syncRes = syncAppToHome(PKG_ROOT, homeDir, { link: opts.link, dryRun: opts.dryRun });
  const appDir = syncRes.appDir;
  const vaultDirs = ensureUserVaultDirs(homeDir, { dryRun: opts.dryRun });

  // 3. Create or reuse isolated --system-site-packages venv
  const venvRes = ensureManagedVenv(pyRes.python, venvDir, { dryRun: opts.dryRun });
  warnings.push(...(venvRes.warnings || []));
  const pythonExe = venvRes.python;
  const isManagedVenv = venvRes.venvDir !== null;

  // 4. Optional full-power render dependency setup (Playwright + Pillow + Chromium)
  const depsRes = ensureRenderDeps(pythonExe, appDir, homeDir, {
    coreOnly: opts.coreOnly,
    offline: opts.offline,
    dryRun: opts.dryRun,
    isManagedVenv,
    installBrowser: opts.installBrowser,
    noBrowserDownload: opts.noBrowserDownload,
    mirror: opts.mirror,
  });
  warnings.push(...(depsRes.warnings || []));

  // 5. Write CLI & MCP shims
  const shims = writeCliShims(homeDir, appDir, pythonExe, { dryRun: opts.dryRun });

  // 6. Configure requested AI agents atomically & non-destructively
  const cfgRes = configureAgents({
    agents,
    scope: opts.scope,
    projectDir: opts.dir,
    userHome: os.homedir(),
    homeDir,
    appDir,
    pythonExe,
    fullPower: true,
    dryRun: opts.dryRun,
  });

  // 7. 5-point post-install verification gate
  let verification = { ok: true, skipped: true };
  if (!opts.skipVerify && !opts.dryRun) {
    verification = verifyInstall(pythonExe, appDir, homeDir, cfgRes.files);
  }

  const receipt = {
    ok: verification.ok,
    version: VERSION,
    installed_at: new Date().toISOString(),
    dry_run: opts.dryRun,
    home_dir: homeDir,
    app_dir: appDir,
    sync_mode: syncRes.mode,
    python: {
      executable: pythonExe,
      version: venvRes.version,
      venv_dir: venvRes.venvDir,
      venv_mode: venvRes.mode,
      installed_via_uv: Boolean(pyRes.installedViaUv),
    },
    capability_tier: depsRes.tier,
    capabilities: depsRes.capabilities,
    dep_actions: depsRes.actions,
    remediation: depsRes.remediation,
    agents,
    scope: opts.scope,
    project_dir: opts.scope === "user" ? null : path.resolve(opts.dir),
    vault_dirs: vaultDirs,
    shims,
    agent_files: cfgRes.files,
    backups: cfgRes.backups,
    mcp_entry: cfgRes.serverEntry,
    verification,
    warnings,
  };

  if (!opts.dryRun) {
    atomicWrite(path.join(homeDir, "install.json"), `${JSON.stringify(receipt, null, 2)}\n`);
  }

  emitReport(receipt, opts.json);
  process.exit(receipt.ok ? 0 : 1);
}

function cmdDoctor(opts) {
  const homeDir = resolveIconCraftHome(opts.home);
  const receiptPath = path.join(homeDir, "install.json");
  let receipt = null;
  if (fs.existsSync(receiptPath)) {
    try {
      receipt = JSON.parse(fs.readFileSync(receiptPath, "utf8"));
    } catch {
      receipt = null;
    }
  }
  const appDir = receipt?.app_dir && fs.existsSync(receipt.app_dir) ? receipt.app_dir : PKG_ROOT;
  const venvDir = path.join(homeDir, "runtime", "venv");
  const pyExe =
    receipt?.python?.executable && fs.existsSync(receipt.python.executable)
      ? receipt.python.executable
      : discoverPython({ explicitPython: opts.python, venvDir, offline: true }).python?.command;

  if (!pyExe) {
    emitReport({ ok: false, error: "Python 3.11+ not found for IconCraft doctor.", home_dir: homeDir }, opts.json);
    process.exit(1);
  }

  const caps = probeRuntimeCapabilities(pyExe, appDir, homeDir);
  const verification = verifyInstall(pyExe, appDir, homeDir, receipt?.agent_files || []);
  const tier = caps.playwright && caps.pillow && caps.browser_kind !== "none" ? "FULL" : "CORE_ONLY";
  const out = {
    ok: verification.ok,
    version: VERSION,
    home_dir: homeDir,
    app_dir: appDir,
    python: pyExe,
    capability_tier: tier,
    capabilities: caps,
    verification,
  };
  emitReport(out, opts.json);
  process.exit(out.ok ? 0 : 1);
}

function cmdMcp(opts) {
  const homeDir = resolveIconCraftHome(opts.home);
  const receiptPath = path.join(homeDir, "install.json");
  let receipt = null;
  if (fs.existsSync(receiptPath)) {
    try {
      receipt = JSON.parse(fs.readFileSync(receiptPath, "utf8"));
    } catch {
      receipt = null;
    }
  }
  const appDir = receipt?.app_dir && fs.existsSync(receipt.app_dir) ? receipt.app_dir : PKG_ROOT;
  const venvDir = path.join(homeDir, "runtime", "venv");
  const pyExe =
    receipt?.python?.executable && fs.existsSync(receipt.python.executable)
      ? receipt.python.executable
      : discoverPython({ explicitPython: opts.python, venvDir, offline: true }).python?.command;

  if (!pyExe) {
    process.stderr.write("[iconcraft-mcp] Error: Python 3.11+ interpreter not found.\n");
    process.exit(1);
  }

  const child = spawn(pyExe, ["-m", "iconcraft", "mcp"], {
    stdio: "inherit",
    windowsHide: true,
    env: {
      ...process.env,
      PYTHONPATH: appDir,
      ICONCRAFT_HOME: homeDir,
      PYTHONUTF8: "1",
      PYTHONIOENCODING: "utf-8",
      PYTHONNOUSERSITE: "1",
    },
  });
  child.on("exit", (code, signal) => {
    if (signal) process.kill(process.pid, signal);
    process.exit(code ?? 0);
  });
  child.on("error", (err) => {
    process.stderr.write(`[iconcraft-mcp] Spawn failed: ${err.message}\n`);
    process.exit(1);
  });
}

function cmdUninstall(opts) {
  const homeDir = resolveIconCraftHome(opts.home);
  const agents = parseAgentList(opts.agents, os.homedir());
  const removedAgentItems = removeAgentConfigs({
    agents,
    scope: opts.scope,
    projectDir: opts.dir,
    userHome: os.homedir(),
    homeDir,
    dryRun: opts.dryRun,
  });

  const runtimeTargets = ["app", "runtime", "bin", "install.json", "mcp-config.json"];
  if (opts.purge) runtimeTargets.push("icons", "shapes", "fonts", "media", "brands", "custom");

  const removedHomeItems = [];
  for (const rel of runtimeTargets) {
    const p = path.join(homeDir, rel);
    if (fs.existsSync(p)) {
      if (!opts.dryRun) fs.rmSync(p, { recursive: true, force: true });
      removedHomeItems.push(p);
    }
  }

  const report = {
    ok: true,
    dry_run: opts.dryRun,
    purged_user_assets: opts.purge,
    home_dir: homeDir,
    agents,
    scope: opts.scope,
    removed_agent_items: removedAgentItems,
    removed_home_items: removedHomeItems,
  };
  emitReport(report, opts.json);
}

function emitReport(data, asJson) {
  if (asJson) {
    process.stdout.write(`${JSON.stringify(data, null, 2)}\n`);
    return;
  }
  if (data.stage === "python-discovery") {
    process.stderr.write(`\n[IconCraft] ERROR: ${data.error}\n`);
    for (const h of data.hints || []) process.stderr.write(`  -> ${h}\n`);
    return;
  }
  if (Array.isArray(data.removed_agent_items)) {
    process.stdout.write(`\nIconCraft v${VERSION} uninstall ${data.dry_run ? "(dry-run) " : ""}complete.\n`);
    process.stdout.write(`  Removed agent entries: ${data.removed_agent_items.length}\n`);
    process.stdout.write(`  Removed runtime items: ${data.removed_home_items.length}\n`);
    process.stdout.write(`  User vaults preserved: ${!data.purged_user_assets}\n`);
    return;
  }
  const v = data.verification || {};
  const d = v.doctor || {};
  const m = v.mcp_self_test || {};
  process.stdout.write(`\nIconCraft v${data.version || VERSION} — ${data.ok ? "READY" : "NEEDS ATTENTION"}${data.dry_run ? " (DRY RUN)" : ""}\n`);
  process.stdout.write(`  Capability Tier : ${data.capability_tier}\n`);
  process.stdout.write(`  Home / App Dir  : ${data.home_dir} / ${data.app_dir}\n`);
  process.stdout.write(`  Python Runtime  : ${data.python?.executable || data.python}\n`);
  if (data.capabilities) {
    process.stdout.write(
      `  Render Stack    : playwright=${data.capabilities.playwright} pillow=${data.capabilities.pillow} browser=${data.capabilities.browser_kind}\n`,
    );
  }
  if (d.icons !== undefined) {
    process.stdout.write(
      `  Asset Vaults    : ${d.icons} icons | ${d.fonts} fonts | ${d.archetypes} archetypes | ${d.art_directions} art-directions | ${d.lint_rules} lint rules | ${d.locked_files} locked (ok=${d.lock_verified})\n`,
    );
  }
  if (m.protocol) {
    process.stdout.write(
      `  MCP v4 Server   : protocol=${m.protocol} tools=${m.tools_count} resources=${m.resources_count} hydrate=${m.hydrate_ok} summary=${m.bundle_summary_chars} chars\n`,
    );
  }
  if (Array.isArray(data.agents)) {
    process.stdout.write(`  Agents (${data.scope})  : ${data.agents.join(", ")} (${(data.agent_files || []).length} files updated)\n`);
  }
  if (data.backups?.length) {
    process.stdout.write(`  Config Backups  : ${data.backups.join(", ")}\n`);
  }
  if (data.remediation?.length) {
    process.stdout.write("  Optional Upgrades:\n");
    for (const r of data.remediation) process.stdout.write(`    - ${r}\n`);
  }
  if (data.warnings?.length) {
    process.stdout.write("  Warnings:\n");
    for (const w of data.warnings) process.stdout.write(`    - ${w}\n`);
  }
  process.stdout.write("\n");
}

function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    process.stderr.write(`[IconCraft] ${err.message}\n`);
    process.exit(1);
  }
  if (opts.help) {
    printHelp();
    process.exit(0);
  }
  if (opts.version) {
    process.stdout.write(`${VERSION}\n`);
    process.exit(0);
  }
  try {
    if (opts.command === "install") cmdInstall(opts);
    else if (opts.command === "doctor" || opts.command === "status") cmdDoctor(opts);
    else if (opts.command === "mcp") cmdMcp(opts);
    else if (opts.command === "uninstall") cmdUninstall(opts);
    else {
      process.stderr.write(`[IconCraft] Unknown command: ${opts.command}. Run with --help.\n`);
      process.exit(1);
    }
  } catch (err) {
    if (opts.json) {
      process.stdout.write(`${JSON.stringify({ ok: false, error: err.message }, null, 2)}\n`);
    } else {
      process.stderr.write(`[IconCraft] FATAL: ${err.message}\n`);
    }
    process.exit(1);
  }
}

main();
