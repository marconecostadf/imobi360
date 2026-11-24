// Fonte única da versão = APP_VERSION em src/version.js: gera public/version.json e alinha mobile/app.json (expo.version) no build.
const fs = require("fs");
const path = require("path");
const src = fs.readFileSync(path.join(__dirname, "src/version.js"), "utf8");
const versao = (/APP_VERSION = "([\d.]+)"/.exec(src) || [])[1] || "0.0.0";
fs.writeFileSync(path.join(__dirname, "public/version.json"), JSON.stringify({ versao, build_em: new Date().toISOString(), build: process.env.BUILD_NUMBER || null }));
const app = path.join(__dirname, "../mobile/app.json");
if (fs.existsSync(app)) {
  const j = JSON.parse(fs.readFileSync(app, "utf8"));
  if (j.expo && j.expo.version !== versao) {
    j.expo.version = versao;
    fs.writeFileSync(app, JSON.stringify(j, null, 2) + "\n");
    console.log("mobile/app.json →", versao);
  }
}
console.log("version.json", versao);
