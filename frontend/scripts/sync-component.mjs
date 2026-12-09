/* Copy the framework-free web component into public/ for the Next.js demo. */

import { copyFile, mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const sourceDir = resolve(here, "../../web-component");
const targetDir = resolve(here, "../public/ai-demand-intake");

const files = [
  "demand-intake.js",
  "demand-intake.samples.js",
  "demand-intake.styles.js",
];

await mkdir(targetDir, { recursive: true });

for (const file of files) {
  await copyFile(resolve(sourceDir, file), resolve(targetDir, file));
  console.log(`synced ${file}`);
}

console.log(`web component synced to ${targetDir}`);
