#!/usr/bin/env node

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

function readPayload() {
  try {
    return JSON.parse(readFileSync(0, "utf8"));
  } catch {
    return null;
  }
}

function collectFilePaths(payload) {
  if (
    payload?.hook_event_name !== "PostToolUse" ||
    payload?.tool_name !== "apply_patch"
  ) {
    return [];
  }

  const patch = payload?.tool_input?.command;
  if (typeof patch !== "string" || patch.length === 0) {
    return [];
  }

  const files = new Set();
  let current = null;

  function flushCurrent() {
    if (current) {
      const base =
        typeof payload.cwd === "string" && payload.cwd.length > 0
          ? payload.cwd
          : process.cwd();
      files.add(
        path.isAbsolute(current)
          ? path.normalize(current)
          : path.resolve(base, current),
      );
    }
    current = null;
  }

  for (const line of patch.split(/\r?\n/)) {
    const fileHeader = line.match(
      /^\*\*\* (Add|Update|Delete) File: (.+)$/,
    );
    if (fileHeader) {
      flushCurrent();
      current = fileHeader[1] === "Delete" ? null : fileHeader[2];
      continue;
    }

    const moveHeader = line.match(/^\*\*\* Move to: (.+)$/);
    if (moveHeader && current) {
      current = moveHeader[1];
      continue;
    }

    if (line === "*** End Patch") {
      flushCurrent();
    }
  }
  flushCurrent();

  return [...files];
}

function formatterFor(filePath) {
  switch (path.extname(filePath).toLowerCase()) {
    case ".tf":
      return ["terraform", ["fmt", filePath]];
    case ".py":
      return ["uvx", ["ruff", "format", filePath]];
    case ".ts":
    case ".tsx":
    case ".js":
    case ".jsx":
    case ".json":
      return ["biome", ["format", "--write", filePath]];
    default:
      return null;
  }
}

function main() {
  const payload = readPayload();
  if (!payload) {
    return;
  }

  for (const filePath of collectFilePaths(payload)) {
    if (!existsSync(filePath)) {
      continue;
    }

    const formatter = formatterFor(filePath);
    if (!formatter) {
      continue;
    }

    const [command, args] = formatter;
    spawnSync(command, args, {
      stdio: "ignore",
      timeout: 8000,
    });
  }
}

try {
  main();
} catch {
  // Formatting is best-effort and must not fail the completed tool call.
}
