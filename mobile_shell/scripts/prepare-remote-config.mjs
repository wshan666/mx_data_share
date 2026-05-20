import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const configPath = path.join(root, "capacitor.config.json");
const remoteUrl =
  process.env.APP_REMOTE_URL || "https://YOUR_DOMAIN.example.com/panel.html#overview";

const config = JSON.parse(fs.readFileSync(configPath, "utf8"));
config.server = {
  ...(config.server || {}),
  url: remoteUrl,
  cleartext: /^http:\/\//i.test(remoteUrl),
  allowNavigation: ["*"],
};

fs.writeFileSync(configPath, JSON.stringify(config, null, 2) + "\n", "utf8");
console.log(`Capacitor remote URL set to: ${remoteUrl}`);


