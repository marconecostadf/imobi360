// Versão gerada no BUILD: grava public/version.json (build_id + hashes do código) e src/build_info.js; o número é atribuído pelo servidor a cada build novo (GET /api/version).
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const src = fs.readFileSync(path.join(__dirname, "src/version.js"), "utf8");
const base = (/APP_VERSION = "([\d.]+)"/.exec(src) || [])[1] || "0.0.1";

function arquivos(dir, rel = "") {
  if (!fs.existsSync(dir)) return null;
  let out = [];
  for (const n of fs.readdirSync(dir)) {
    const p = path.join(dir, n), r = rel ? `${rel}/${n}` : n;
    if (fs.statSync(p).isDirectory()) out = out.concat(arquivos(p, r)); else out.push([r, p]);
  }
  return out;
}
function hash(dir, filtro) {
  const fs_ = arquivos(dir);
  if (!fs_) return null;
  const h = crypto.createHash("sha1");
  fs_.filter(([r]) => filtro(r)).sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)).forEach(([r, p]) => { h.update(`${r}\n`); h.update(fs.readFileSync(p)); h.update("\n"); });
  return h.digest("hex").slice(0, 16);
}
const hash_backend = hash(path.join(__dirname, "../backend"), (r) => r.endsWith(".py") && !r.includes("/"));
const hash_frontend = hash(path.join(__dirname, "src"), (r) => r !== "build_info.js");
// o que também vai para o ar além do código: arquivos públicos (menos o version.json, gerado aqui) e modelos de documentos
const hash_arquivos = [hash(path.join(__dirname, "public"), (r) => r !== "version.json"), hash(path.join(__dirname, "../backend/templates"), () => true)];
// build_id = conteúdo de TUDO que é publicado (telas + servidor + arquivos): qualquer mudança → versão nova;
// montar o MESMO código várias vezes (build, start, réplicas) → MESMO id → mesmo número
const partes = [hash_frontend, hash_backend, ...hash_arquivos].map((x) => x || "-").join("|");
const build_id = `c-${crypto.createHash("sha1").update(partes).digest("hex").slice(0, 16)}`;
fs.writeFileSync(path.join(__dirname, "public/version.json"), JSON.stringify({ versao: base, base, build_id, build_em: new Date().toISOString(), hash_backend, hash_frontend }));
fs.writeFileSync(path.join(__dirname, "src/build_info.js"), `// gerado no build (scripts_version.js) — não editar\nexport const BUILD_ID = "${build_id}";\n`);
console.log("version.json", base, build_id);
