import { cpSync } from "node:fs";
import { join } from "node:path";

const liveFiles = new Set(
  ["data.json", "rays.json", "nowcast.json"].map((name) => join("docs", name)),
);

// Vercel serves files before checking rewrites. Live JSON comes from the worker.
cpSync("docs", "dist", {
  recursive: true,
  filter: (source) => !liveFiles.has(source),
});
