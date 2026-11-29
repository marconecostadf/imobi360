// Ficha de avaliação SEM INTERNET: dados e fotos guardados no aparelho (IndexedDB) e enviados quando a conexão voltar, sem duplicar.
import { api } from "@/lib/api";

const abrir = () => new Promise((ok, err) => {
  const r = indexedDB.open("imobi_fichas", 1);
  r.onupgradeneeded = () => { r.result.createObjectStore("fichas"); r.result.createObjectStore("fotos"); };
  r.onsuccess = () => ok(r.result); r.onerror = () => err(r.error);
});
const op = async (loja, modo, fn) => { const db = await abrir(); return new Promise((ok, err) => { const t = db.transaction(loja, modo); const q = fn(t.objectStore(loja)); t.oncomplete = () => ok(q?.result); t.onerror = () => err(t.error); }); };
export const lerLocal = (aid) => op("fichas", "readonly", (s) => s.get(aid));
export const salvarLocal = (aid, v) => op("fichas", "readwrite", (s) => s.put(v, aid)).then((r) => { window.dispatchEvent(new Event("ficha-salva")); return r; });
// ids das fichas guardadas no aparelho e ainda não enviadas
export const pendentes = async () => { const db = await abrir(); return new Promise((ok, err) => { const out = []; const t = db.transaction("fichas", "readonly"); const c = t.objectStore("fichas").openCursor(); c.onsuccess = () => { const x = c.result; if (x) { if (x.value?.pendente) out.push(x.key); x.continue(); } }; t.oncomplete = () => ok(out); t.onerror = () => err(t.error); }); };
export const lerFoto = (uid) => op("fotos", "readonly", (s) => s.get(uid));
export const guardarFoto = (uid, v) => op("fotos", "readwrite", (s) => s.put(v, uid));

export const novoUid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);

// Compressão automática (lado maior 1600px, JPEG 0,75)
export async function comprimir(file) {
  const img = await createImageBitmap(file).catch(() => null);
  if (!img) return file;
  const k = Math.min(1, 1600 / Math.max(img.width, img.height));
  const c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  return new Promise((ok) => c.toBlob((b) => ok(b || file), "image/jpeg", 0.75));
}

const fotosDe = (d) => [...(d.fachada || []), ...Object.values(d.comodos || {}).flatMap((c) => (c.linhas || []).flatMap((l) => l.fotos || []))];

// Mantém os ids do servidor nas fotos já enviadas quando houve edição durante o envio
export function comFids(novo, enviado) {
  const m = new Map(fotosDe(enviado).filter((f) => f.fid).map((f) => [f.uid, f.fid]));
  const n = JSON.parse(JSON.stringify(novo));
  for (const f of fotosDe(n)) if (!f.fid && m.has(f.uid)) f.fid = m.get(f.uid);
  return n;
}

// Envia fotos pendentes e depois a ficha. Retorna a ficha do servidor (ou null sem internet).
let rodando = null;
export function sincronizar(aid) {
  if (!rodando) rodando = (async () => {
    try {
      const loc = await lerLocal(aid);
      if (!loc?.pendente || !navigator.onLine) return null;
      const d = JSON.parse(JSON.stringify(loc.dados));
      for (const f of fotosDe(d)) {
        if (f.fid) continue;
        const x = await lerFoto(f.uid);
        if (!x) continue;
        if (x.fid) { f.fid = x.fid; continue; }
        const fd = new FormData(); fd.append("uid", f.uid); fd.append("file", x.blob, `${f.uid}.jpg`);
        const { data } = await api.post(`/avaliacoes/${aid}/ficha/fotos`, fd);
        f.fid = data.id; await guardarFoto(f.uid, { ...x, fid: data.id });
      }
      const { data } = await api.put(`/avaliacoes/${aid}/ficha`, { dados: loc.reabrir ? { ...d, _reabrir: true } : d, rev: loc.rev });
      // a foto enviada vira só o vínculo uid→id do servidor (libera o espaço, nunca perde a referência)
      for (const f of fotosDe(d)) if (f.fid) await guardarFoto(f.uid, { fid: f.fid });
      const atual = await lerLocal(aid);
      if (atual?.rev === loc.rev) await salvarLocal(aid, { ...atual, dados: d, pendente: false, enviado_em: new Date().toISOString() });
      else await salvarLocal(aid, { ...atual, dados: comFids(atual.dados, d) });
      return { ficha: data, dados: (await lerLocal(aid)).dados, pendente: atual?.rev !== loc.rev };
    } finally { rodando = null; }
  })();
  return rodando;
}
