import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { cpSync, createReadStream, existsSync, statSync } from "node:fs";
import { join, resolve, sep } from "node:path";

// The forecast JSON and photos are still written to ../docs by the Python pipeline.
const docs = resolve(import.meta.dirname, "../docs");
const allowed = /^\/(?:(?:data|rays|nowcast|hero|analogs)\.json|(?:hero|analogs)\/[\w.-]+\.jpg)$/;
const type = (p) => (p.endsWith(".json") ? "application/json" : "image/jpeg");

function pipelineFiles() {
  const serve = (server) => {
    server.middlewares.use((req, res, next) => {
      const path = decodeURIComponent(req.url.split("?")[0]);
      const file = join(docs, path);
      if (!allowed.test(path) || !file.startsWith(docs + sep) || !existsSync(file) || !statSync(file).isFile()) return next();
      res.setHeader("Content-Type", type(path));
      createReadStream(file).pipe(res);
    });
  };
  let out;
  return {
    name: "pipeline-files",
    configureServer: serve,
    configurePreviewServer: serve,
    configResolved(c) { out = resolve(c.root, c.build.outDir); },
    // data, rays and nowcast are live files that Vercel rewrites to cloud storage, so they are not copied
    closeBundle() {
      for (const f of ["hero.json", "analogs.json", "hero", "analogs"]) cpSync(join(docs, f), join(out, f), { recursive: true });
    },
  };
}

export default defineConfig({ plugins: [react(), pipelineFiles()], server: { port: 5199 }, build: { chunkSizeWarningLimit: 1200 } });
