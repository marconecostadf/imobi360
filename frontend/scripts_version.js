// Gera public/version.json no build (fonte da verdade = versão embutida no build web/PWA).
const fs = require("fs");
const path = require("path");
const src = fs.readFileSync(path.join(__dirname, "src/version.js"), "utf8");
const versao = (/APP_VERSION = "([\d.]+)"/.exec(src) || [])[1] || "0.0.0";
fs.writeFileSync(path.join(__dirname, "public/version.json"), JSON.stringify({ versao, build_em: new Date().toISOString(), build: process.env.BUILD_NUMBER || null }));
console.log("version.json", versao);
