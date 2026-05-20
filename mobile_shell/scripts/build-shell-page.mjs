import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const webTemplatePath = path.join(root, "web", "index.template.html");
const webIndexPath = path.join(root, "web", "index.html");
const packageJsonPath = path.join(root, "package.json");
const remoteUrl =
  process.env.APP_REMOTE_URL || "https://YOUR_DOMAIN.example.com/panel.html#overview";
const packageVersion = JSON.parse(
  fs.readFileSync(packageJsonPath, "utf8"),
).version;

let html = fs.readFileSync(webTemplatePath, "utf8");
html = html.replaceAll("__APP_REMOTE_URL__", remoteUrl);
html = html.replaceAll("__APP_PACKAGE_VERSION__", packageVersion);
fs.writeFileSync(webIndexPath, html, "utf8");
console.log(
  `Shell landing page updated for remote URL: ${remoteUrl} (package ${packageVersion})`,
);


