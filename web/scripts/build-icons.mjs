// Rasterises the brand icon into the favicon set. Run after changing
// brand/logo/icon.svg; the output is committed under brand/favicon/.
import { copyFile, mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import sharp from "sharp";

const brand = fileURLToPath(new URL("../../brand/", import.meta.url));
const source = `${brand}logo/icon.svg`;
const outDir = `${brand}favicon/`;

const sizes = [
  { name: "favicon-16.png", size: 16, padding: 0 },
  { name: "favicon-32.png", size: 32, padding: 0 },
  { name: "apple-touch-icon.png", size: 180, padding: 24, background: "#FFFFFF" },
  { name: "icon-192.png", size: 192, padding: 24, background: "#FFFFFF" },
  { name: "icon-512.png", size: 512, padding: 64, background: "#FFFFFF" },
];

await mkdir(outDir, { recursive: true });
const svg = await readFile(source);

for (const { name, size, padding, background } of sizes) {
  const inner = size - padding * 2;
  const icon = await sharp(svg, { density: 384 }).resize(inner, inner).png().toBuffer();
  await sharp({
    create: {
      width: size,
      height: size,
      channels: 4,
      background: background ?? { r: 0, g: 0, b: 0, alpha: 0 },
    },
  })
    .composite([{ input: icon, top: padding, left: padding }])
    .png({ compressionLevel: 9 })
    .toFile(`${outDir}${name}`);
  console.log(`wrote ${name}`);
}

await copyFile(source, `${outDir}favicon.svg`);

const manifest = {
  name: "CityPulse",
  short_name: "CityPulse",
  icons: [
    { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
    { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
  ],
  theme_color: "#FF5A4E",
  background_color: "#F5F7F8",
  display: "standalone",
};
await writeFile(`${outDir}site.webmanifest`, `${JSON.stringify(manifest, null, 2)}\n`);
console.log("wrote site.webmanifest");
