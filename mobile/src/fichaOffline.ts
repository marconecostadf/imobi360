// Ficha de avaliação SEM INTERNET (app): dados no AsyncStorage e fotos copiadas para a pasta do app; envio automático sem duplicar.
import AsyncStorage from "@react-native-async-storage/async-storage";
import * as FS from "expo-file-system/legacy";
import { api, upload } from "@/src/api";

const K = (aid: string) => `ficha_aval_${aid}`;
export const lerLocal = async (aid: string) => { const v = await AsyncStorage.getItem(K(aid)); return v ? JSON.parse(v) : null; };
export const salvarLocal = (aid: string, v: any) => AsyncStorage.setItem(K(aid), JSON.stringify(v));
export const novoUid = () => `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;

// Copia a foto para a pasta permanente do app (não some se o app fechar ou o cache for limpo)
export async function guardarFoto(uri: string) {
  const uid = novoUid();
  const dir = `${FS.documentDirectory}fichas/`;
  await FS.makeDirectoryAsync(dir, { intermediates: true }).catch(() => {});
  const dest = `${dir}${uid}.jpg`;
  await FS.copyAsync({ from: uri, to: dest });
  return { uid, local: dest };
}

const fotosDe = (d: any) => [...(d.fachada || []), ...Object.values(d.comodos || {}).flatMap((c: any) => (c.linhas || []).flatMap((l: any) => l.fotos || []))];

let rodando: Promise<any> | null = null;
export function sincronizar(aid: string) {
  if (!rodando) rodando = (async () => {
    try {
      const loc = await lerLocal(aid);
      if (!loc?.pendente) return null;
      const d = JSON.parse(JSON.stringify(loc.dados));
      for (const f of fotosDe(d)) {
        if (f.fid || !f.local) continue;
        const r = await upload(`/avaliacoes/${aid}/ficha/fotos`, { uri: f.local, name: `${f.uid}.jpg`, mimeType: "image/jpeg" }, { uid: f.uid });
        f.fid = r.id;
      }
      const srv = await api.put(`/avaliacoes/${aid}/ficha`, { dados: loc.reabrir ? { ...d, _reabrir: true } : d, rev: loc.rev });
      const atual = await lerLocal(aid);
      if (atual?.rev === loc.rev) await salvarLocal(aid, { ...atual, dados: d, pendente: false });
      else await salvarLocal(aid, { ...atual, dados: mesclarFids(atual.dados, d) });
      return srv;
    } finally { rodando = null; }
  })();
  return rodando;
}

// Mantém os ids do servidor nas fotos já enviadas quando o usuário editou durante o envio
function mesclarFids(novo: any, enviado: any) {
  const m = new Map(fotosDe(enviado).filter((f: any) => f.fid).map((f: any) => [f.uid, f.fid]));
  const n = JSON.parse(JSON.stringify(novo));
  for (const f of fotosDe(n)) if (!f.fid && m.has(f.uid)) f.fid = m.get(f.uid);
  return n;
}
