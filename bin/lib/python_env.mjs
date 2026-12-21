/**
 * Pure Node.js stdlib Python 3.11+ discovery, managed --system-site-packages venv,
 * resilient mirror-cascade dependency setup, and offline browser detection.
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

export const IS_WIN = process.platform === "win32";
export const PYPI_MIRRORS = [
  "https://pypi.tuna.tsinghua.edu.cn/simple",
  "https://mirrors.aliyun.com/pypi/simple/",
];
export const PLAYWRIGHT_MIRROR_HOST = "https://npmmirror.com/mirrors/playwright/";

export function resolveIconCraftHome(cliHome) {
  const raw = (cliHome || process.env.ICONCRAFT_HOME || "").trim();
  if (raw) {
    if (raw.startsWith("~/") || raw === "~") {
      return path.resolve(path.join(os.homedir(), raw.slice(1)));
    }
    return path.resolve(raw);
  }
  return path.join(os.homedir(), ".iconcraft");
}

export function venvPythonPath(venvDir) {
  return IS_WIN
    ? path.join(venvDir, "Scripts", "python.exe")
    : path.join(venvDir, "bin", "python");
}

function buildProbeEnv(extra = {}) {
  return {
    ...process.env,
    PYTHONUTF8: "1",
    PYTHONIOENCODING: "utf-8",
    PYTHONNOUSERSITE: "1",
    ...extra,
  };
}

function probePythonCandidate(command, prefixArgs = []) {
  try {
    const res = spawnSync(
      command,
      [
        ...prefixArgs,
        "-c",
        "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}|{sys.executable}')",
      ],
      {
        encoding: "utf8",
        timeout: 10_000,
        windowsHide: true,
        env: buildProbeEnv(),
      },
    );
    if (res.status !== 0 || !res.stdout) return null;
    const line = res.stdout.trim().split(/\r?\n/).pop() || "";
    const sep = line.indexOf("|");
    if (sep <= 0) return null;
    const ver = line.slice(0, sep).trim();
    const exe = line.slice(sep + 1).trim();
    const [majS, minS] = ver.split(".");
    const major = Number(majS);
    const minor = Number(minS);
    if (!Number.isFinite(major) || !Number.isFinite(minor)) return null;
    if (major !== 3 || minor < 11) return null;
    // Filter Windows Store dummy alias that somehow returns unexpected paths
    if (IS_WIN && /Microsoft\\WindowsApps\\python/i.test(exe)) return null;
    if (!exe || !fs.existsSync(exe)) return null;
    return {
      command: exe,
      version: ver,
      major,
      minor,
      source: prefixArgs.length ? `${command} ${prefixArgs.join(" ")}` : command,
    };
  } catch {
    return null;
  }
}

export function hasCommand(cmd) {
  try {
    const res = spawnSync(cmd, ["--version"], {
      encoding: "utf8",
      timeout: 5_000,
      windowsHide: true,
    });
    return res.status === 0;
  } catch {
    return false;
  }
}

function pythonRemediationHints() {
  if (IS_WIN) {
    return [
      "winget install --id Python.Python.3.12 -e",
      "Or install uv: powershell -c \"irm https://astral.sh/uv/install.ps1 | iex\"",
      "Or download Python 3.12+ from python.org (check 'Add python.exe to PATH').",
    ];
  }
  if (process.platform === "darwin") {
    return [
      "brew install python@3.12",
      "Or install uv: curl -LsSf https://astral.sh/uv/install.sh | sh",
    ];
  }
  return [
    "sudo apt-get update && sudo apt-get install -y python3.12 python3.12-venv",
    "Or install uv: curl -LsSf https://astral.sh/uv/install.sh | sh",
  ];
}

export function discoverPython({ explicitPython, venvDir, offline = false, dryRun = false } = {}) {
  const candidates = [];
  const envPy = (explicitPython || process.env.ICONCRAFT_PYTHON || "").trim();
  if (envPy) {
    const found = probePythonCandidate(envPy);
    if (found) return { ok: true, python: found, installedViaUv: false, warnings: [] };
    return {
      ok: false,
      error: `Explicit Python interpreter is missing or < 3.11: ${envPy}`,
      hints: pythonRemediationHints(),
      warnings: [],
    };
  }

  if (venvDir) {
    const existingVenvPy = venvPythonPath(venvDir);
    if (fs.existsSync(existingVenvPy)) {
      candidates.push([existingVenvPy, []]);
    }
  }

  const home = os.homedir();
  if (IS_WIN) {
    candidates.push(
      ["py", ["-3.13"]],
      ["py", ["-3.12"]],
      ["py", ["-3.11"]],
      ["py", ["-3"]],
      ["python", []],
      ["python3", []],
    );
    const localApp = process.env.LOCALAPPDATA || path.join(home, "AppData", "Local");
    for (const tag of ["Python313", "Python312", "Python311"]) {
      candidates.push([path.join(localApp, "Programs", "Python", tag, "python.exe"), []]);
    }
  } else {
    candidates.push(
      ["python3.13", []],
      ["python3.12", []],
      ["python3.11", []],
      ["python3", []],
      ["/opt/homebrew/bin/python3.12", []],
      ["/opt/homebrew/bin/python3.11", []],
      ["/opt/homebrew/bin/python3", []],
      ["/usr/local/bin/python3.12", []],
      ["/usr/local/bin/python3.11", []],
      ["/usr/local/bin/python3", []],
      [path.join(home, ".pyenv", "shims", "python3"), []],
    );
  }

  for (const [cmd, args] of candidates) {
    const found = probePythonCandidate(cmd, args);
    if (found) return { ok: true, python: found, installedViaUv: false, warnings: [] };
  }

  // Last-resort automatic bootstrap via uv if available and online
  const warnings = [];
  if (!offline && !dryRun && hasCommand("uv")) {
    const uvRes = spawnSync("uv", ["python", "install", "3.12"], {
      encoding: "utf8",
      timeout: 300_000,
      windowsHide: true,
    });
    if (uvRes.status === 0) {
      const findRes = spawnSync("uv", ["python", "find", "3.12"], {
        encoding: "utf8",
        timeout: 15_000,
        windowsHide: true,
      });
      const uvPyPath = (findRes.stdout || "").trim().split(/\r?\n/).pop() || "";
      const found = uvPyPath ? probePythonCandidate(uvPyPath) : null;
      if (found) {
        return { ok: true, python: found, installedViaUv: true, warnings };
      }
    } else {
      warnings.push(`uv python install 3.12 failed: ${(uvRes.stderr || "").trim().slice(0, 200)}`);
    }
  }

  return {
    ok: false,
    error: "Python 3.11+ interpreter not found.",
    hints: pythonRemediationHints(),
    warnings,
  };
}

export function ensureManagedVenv(basePython, venvDir, { dryRun = false } = {}) {
  const warnings = [];
  const targetPy = venvPythonPath(venvDir);
  if (fs.existsSync(targetPy)) {
    const check = probePythonCandidate(targetPy);
    if (check) {
      return {
        python: check.command,
        version: check.version,
        venvDir,
        mode: "existing-venv",
        warnings,
      };
    }
    if (!dryRun) {
      fs.rmSync(venvDir, { recursive: true, force: true });
    }
  }

  if (dryRun) {
    return {
      python: basePython.command,
      version: basePython.version,
      venvDir,
      mode: "dry-run-planned-venv",
      warnings,
    };
  }

  fs.mkdirSync(path.dirname(venvDir), { recursive: true });

  // Attempt 1: stdlib venv with --system-site-packages (preserves pre-installed Playwright/Pillow offline)
  const r1 = spawnSync(
    basePython.command,
    ["-m", "venv", "--system-site-packages", venvDir],
    { encoding: "utf8", timeout: 120_000, windowsHide: true, env: buildProbeEnv() },
  );
  if (r1.status === 0 && fs.existsSync(targetPy)) {
    const verified = probePythonCandidate(targetPy);
    if (verified) {
      return { python: verified.command, version: verified.version, venvDir, mode: "stdlib-venv", warnings };
    }
  }
  warnings.push(`python -m venv failed (will try fallback): ${(r1.stderr || r1.stdout || "").trim().slice(0, 180)}`);
  fs.rmSync(venvDir, { recursive: true, force: true });

  // Attempt 2: uv venv --system-site-packages
  if (hasCommand("uv")) {
    const r2 = spawnSync(
      "uv",
      ["venv", "--system-site-packages", "--python", basePython.command, venvDir],
      { encoding: "utf8", timeout: 120_000, windowsHide: true },
    );
    if (r2.status === 0 && fs.existsSync(targetPy)) {
      const verified = probePythonCandidate(targetPy);
      if (verified) {
        return { python: verified.command, version: verified.version, venvDir, mode: "uv-venv", warnings };
      }
    }
    warnings.push(`uv venv failed (will try fallback): ${(r2.stderr || r2.stdout || "").trim().slice(0, 180)}`);
    fs.rmSync(venvDir, { recursive: true, force: true });
  }

  // Attempt 3: python -m virtualenv --system-site-packages
  const r3 = spawnSync(
    basePython.command,
    ["-m", "virtualenv", "--system-site-packages", venvDir],
    { encoding: "utf8", timeout: 120_000, windowsHide: true, env: buildProbeEnv() },
  );
  if (r3.status === 0 && fs.existsSync(targetPy)) {
    const verified = probePythonCandidate(targetPy);
    if (verified) {
      return { python: verified.command, version: verified.version, venvDir, mode: "virtualenv", warnings };
    }
  }
  fs.rmSync(venvDir, { recursive: true, force: true });

  // Attempt 4: Graceful fallback to base Python directly (never hard-crash on restricted hosts)
  warnings.push("Falling back to system Python directly because isolated venv creation is unavailable.");
  return {
    python: basePython.command,
    version: basePython.version,
    venvDir: null,
    mode: "system-python-fallback",
    warnings,
  };
}

export function probeRuntimeCapabilities(pyExe, appDir, homeDir) {
  const script = [
    "import importlib.util, json, sys",
    "from iconcraft.html_engine.browser import detect_browser",
    "b_kind, b_path = detect_browser()",
    "print(json.dumps({",
    "  'executable': sys.executable,",
    "  'version': f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}',",
    "  'playwright': bool(importlib.util.find_spec('playwright')),",
    "  'pillow': bool(importlib.util.find_spec('PIL')),",
    "  'resvg_py': bool(importlib.util.find_spec('resvg_py')),",
    "  'browser_kind': b_kind,",
    "  'browser_path': b_path,",
    "}))",
  ].join("\n");
  const res = spawnSync(pyExe, ["-c", script], {
    encoding: "utf8",
    timeout: 25_000,
    windowsHide: true,
    env: buildProbeEnv({
      PYTHONPATH: appDir,
      ICONCRAFT_HOME: homeDir,
    }),
  });
  if (res.status !== 0 || !res.stdout) {
    return {
      executable: pyExe,
      version: "unknown",
      playwright: false,
      pillow: false,
      resvg_py: false,
      browser_kind: "none",
      browser_path: null,
      probe_error: (res.stderr || res.stdout || "").trim().slice(0, 260),
    };
  }
  const line = res.stdout.trim().split(/\r?\n/).pop() || "{}";
  try {
    return JSON.parse(line);
  } catch {
    return {
      executable: pyExe,
      version: "unknown",
      playwright: false,
      pillow: false,
      resvg_py: false,
      browser_kind: "none",
      browser_path: null,
      probe_error: `Malformed JSON from probe: ${line.slice(0, 120)}`,
    };
  }
}

function ensurePipAvailable(pyExe) {
  const chk = spawnSync(pyExe, ["-m", "pip", "--version"], {
    encoding: "utf8",
    timeout: 15_000,
    windowsHide: true,
    env: buildProbeEnv(),
  });
  if (chk.status === 0) return true;
  const boot = spawnSync(pyExe, ["-m", "ensurepip", "--upgrade"], {
    encoding: "utf8",
    timeout: 60_000,
    windowsHide: true,
    env: buildProbeEnv(),
  });
  return boot.status === 0;
}

function installPackagesCascade(pyExe, packages, { mirror, isManagedVenv, warnings }) {
  if (!packages.length) return { ok: true, used: "already-installed" };
  const mirrors = [];
  if (mirror) mirrors.push(mirror);
  mirrors.push(null, ...PYPI_MIRRORS);

  const hasPip = ensurePipAvailable(pyExe);
  const useUv = !hasPip && hasCommand("uv");
  if (!hasPip && !useUv) {
    warnings.push(`Neither pip nor uv is available to install: ${packages.join(", ")}`);
    return { ok: false, used: "none" };
  }

  for (const idxUrl of mirrors) {
    if (useUv) {
      const args = ["pip", "install", "--python", pyExe, ...packages];
      if (idxUrl) args.push("--index-url", idxUrl);
      const res = spawnSync("uv", args, {
        encoding: "utf8",
        timeout: 300_000,
        windowsHide: true,
        env: buildProbeEnv(),
      });
      if (res.status === 0) return { ok: true, used: idxUrl ? `uv:${idxUrl}` : "uv:default" };
      warnings.push(`uv pip install failed (${idxUrl || "default"}): ${(res.stderr || "").trim().slice(0, 160)}`);
    } else {
      const args = ["-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary"];
      if (!isManagedVenv) args.push("--break-system-packages");
      if (idxUrl) args.push("-i", idxUrl);
      args.push(...packages);
      const res = spawnSync(pyExe, args, {
        encoding: "utf8",
        timeout: 300_000,
        windowsHide: true,
        env: buildProbeEnv(),
      });
      if (res.status === 0) return { ok: true, used: idxUrl ? `pip:${idxUrl}` : "pip:default" };
      warnings.push(`pip install failed (${idxUrl || "default"}): ${(res.stderr || "").trim().slice(0, 160)}`);
    }
  }
  return { ok: false, used: "failed" };
}

export function ensureRenderDeps(pyExe, appDir, homeDir, opts = {}) {
  const {
    coreOnly = false,
    offline = false,
    dryRun = false,
    isManagedVenv = true,
    installBrowser = false,
    noBrowserDownload = false,
    mirror = null,
  } = opts;

  const warnings = [];
  let caps = probeRuntimeCapabilities(pyExe, appDir, homeDir);

  if (coreOnly || offline || dryRun) {
    const tier = caps.playwright && caps.pillow && caps.browser_kind !== "none" ? "FULL" : "CORE_ONLY";
    return { capabilities: caps, tier, actions: [], warnings, remediation: tier === "FULL" ? [] : buildCoreRemediation(caps, pyExe) };
  }

  const actions = [];
  const missingCore = [];
  if (!caps.playwright) missingCore.push("playwright");
  if (!caps.pillow) missingCore.push("Pillow");

  if (missingCore.length > 0) {
    const inst = installPackagesCascade(pyExe, missingCore, { mirror, isManagedVenv, warnings });
    actions.push({ step: "pip-render-deps", packages: missingCore, ok: inst.ok, via: inst.used });
  }

  // Best-effort optional resvg-py (never fails installation)
  if (!caps.resvg_py) {
    const optWarnings = [];
    const opt = installPackagesCascade(pyExe, ["resvg-py"], { mirror, isManagedVenv, warnings: optWarnings });
    actions.push({ step: "pip-optional-resvg", packages: ["resvg-py"], ok: opt.ok, via: opt.used });
    if (!opt.ok) {
      warnings.push("Optional package resvg-py was skipped (pure-stdlib/browser rendering still works).");
    }
  }

  caps = probeRuntimeCapabilities(pyExe, appDir, homeDir);

  const shouldDownloadBrowser =
    caps.playwright &&
    !noBrowserDownload &&
    (caps.browser_kind === "none" || installBrowser);

  if (shouldDownloadBrowser) {
    const r1 = spawnSync(pyExe, ["-m", "playwright", "install", "chromium"], {
      encoding: "utf8",
      timeout: 360_000,
      windowsHide: true,
      env: buildProbeEnv(),
    });
    if (r1.status === 0) {
      actions.push({ step: "playwright-chromium", ok: true, via: "default" });
    } else {
      warnings.push(`Playwright chromium download failed via default host; retrying mirror.`);
      const r2 = spawnSync(pyExe, ["-m", "playwright", "install", "chromium"], {
        encoding: "utf8",
        timeout: 360_000,
        windowsHide: true,
        env: buildProbeEnv({ PLAYWRIGHT_DOWNLOAD_HOST: PLAYWRIGHT_MIRROR_HOST }),
      });
      actions.push({ step: "playwright-chromium", ok: r2.status === 0, via: r2.status === 0 ? "npmmirror" : "failed" });
      if (r2.status !== 0) {
        warnings.push(`Playwright chromium mirror download failed: ${(r2.stderr || "").trim().slice(0, 180)}`);
      }
    }
    caps = probeRuntimeCapabilities(pyExe, appDir, homeDir);
  }

  const tier = caps.playwright && caps.pillow && caps.browser_kind !== "none" ? "FULL" : "CORE_ONLY";
  return {
    capabilities: caps,
    tier,
    actions,
    warnings,
    remediation: tier === "FULL" ? [] : buildCoreRemediation(caps, pyExe),
  };
}

function buildCoreRemediation(caps, pyExe) {
  const hints = [];
  if (!caps.playwright || !caps.pillow) {
    hints.push(`To enable 2x/3x PNG, PDF, IC101-IC106 browser lint & DOM-measured PPTX v2, run: "${pyExe}" -m pip install playwright Pillow`);
  }
  if (caps.playwright && caps.browser_kind === "none") {
    hints.push(`To install offline Chromium, run: "${pyExe}" -m playwright install chromium (or install Chrome/Edge locally).`);
  }
  return hints;
}
