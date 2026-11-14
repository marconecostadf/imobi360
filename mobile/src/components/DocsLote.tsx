import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Image } from "expo-image";
import { Camera, FileText, FilePlus2, Image as ImageIcon, RefreshCw, Sparkles, Trash2, Upload, X } from "lucide-react-native";
import { api, errMsg, fileUrl, openFile, upload, uploadMany } from "@/src/api";
import { pickDocuments, pickImages, takePhoto } from "@/src/pick";
import type { LocalFile } from "@/src/utils/upload";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, H, Input, P, Select, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Espelha o upload em lote do web (itens 7): vários arquivos, tipo + "De quem é" com sugestão da IA, páginas, substituir, excluir.
export const TIPOS_DOC = ["Habilitação (CNH)", "Identidade (RG)", "CPF", "Comprovante de endereço", "Certidão de nascimento", "Certidão de casamento",
  "Certidão de casamento com averbação de divórcio", "Certidão de óbito do cônjuge", "Declaração/escritura de união estável", "Comprovante de renda", "Outro"];
const TITULAR = [{ value: "titular", label: "Titular" }, { value: "conjuge", label: "Cônjuge/2º proponente" }];
const NAO = "Tipo não informado";
const ACEITA = ["application/pdf", "image/*"];

function DocItem({ pid, d, reload }: { pid: string; d: any; reload: () => void }) {
  const [desc, setDesc] = useState(d.descricao || "");
  const salvar = async (rotulo: string, titular: string, descricao = desc) => {
    try { const r = await api.put(`/people/${pid}/documentos/${d.id}`, { rotulo, titular, descricao }); toast.success(`Classificado: ${r.tipo}`); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const arquivo = async (rota: "paginas" | "substituir") => {
    const f = (await pickImages().catch(() => []))[0] || null;
    if (!f) return;
    try { await upload(`/people/${pid}/documentos/${d.id}/${rota}`, f); toast.success(rota === "paginas" ? "Página adicionada" : "Arquivo substituído"); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const del = async () => { if (await confirm("Excluir documento", "Deseja excluir este documento?")) { await api.del(`/people/${pid}/documentos/${d.id}`).catch((e) => toast.error(errMsg(e))); reload(); } };
  const img = (d.content_type || "").startsWith("image/");
  const sug = d.sugestao;
  return (
    <View style={st.item} testID={`doc-lote-${d.id}`}>
      <View style={s.row}>
        <Pressable onPress={() => openFile(`/files/${d.id}`)} style={st.thumb} testID={`doc-lote-abrir-${d.id}`}>
          {img ? <Image source={{ uri: fileUrl(d.id) }} style={StyleSheet.absoluteFill} contentFit="cover" /> : <FileText size={22} color={C.brandPrimary} />}
        </Pressable>
        <View style={s.flex}>
          <Text style={st.nome} numberOfLines={1}>{d.filename || d.tipo}</Text>
          <Text style={[st.tipo, (!d.rotulo || d.tipo === NAO) && { color: C.warning }]} testID={`doc-lote-tipo-${d.id}`}>{d.rotulo ? d.tipo : NAO}{d.paginas?.length ? ` · ${d.paginas.length + 1} páginas` : ""}</Text>
        </View>
        <Pressable onPress={del} style={st.icon} testID={`doc-lote-del-${d.id}`} accessibilityLabel="Excluir"><Trash2 size={18} color={C.muted} /></Pressable>
      </View>
      {!!sug?.rotulo && sug.rotulo !== d.rotulo && (
        <Pressable onPress={() => salvar(sug.rotulo, sug.titular || "titular")} style={st.sug} testID={`doc-lote-sugestao-${d.id}`}>
          <Sparkles size={14} color={C.accentDeep} /><Text style={st.sugTxt}>IA sugere: {sug.rotulo} · {sug.titular === "conjuge" ? "Cônjuge" : "Titular"} — toque para confirmar</Text>
        </Pressable>
      )}
      <Select label="Tipo de documento" value={d.rotulo || ""} placeholder={NAO} onChange={(v) => v && salvar(v, d.titular || "titular")} options={TIPOS_DOC} testID={`doc-lote-rotulo-${d.id}`} />
      <Select label="De quem é" value={d.titular || "titular"} allowEmpty={false} onChange={(v) => d.rotulo && salvar(d.rotulo, v)} options={TITULAR} testID={`doc-lote-titular-${d.id}`} />
      {d.rotulo === "Outro" && <Input label="Descrição" value={desc} onChange={setDesc} onBlur={() => salvar("Outro", d.titular || "titular", desc)} testID={`doc-lote-desc-${d.id}`} />}
      <View style={s.row}>
        <Btn small style={s.flex} variant="outline" label="Adicionar página" icon={<FilePlus2 size={14} color={C.onSurface} />} onPress={() => arquivo("paginas")} testID={`doc-lote-pagina-${d.id}`} />
        <Btn small style={s.flex} variant="outline" label="Substituir" icon={<RefreshCw size={14} color={C.onSurface} />} onPress={() => arquivo("substituir")} testID={`doc-lote-substituir-${d.id}`} />
      </View>
    </View>
  );
}

/** Vários documentos de uma vez (galeria com seleção múltipla, várias fotos seguidas, PDFs) → POST /people/{id}/documentos/lote. */
export function DocsLote({ pid, docs, reload }: { pid: string; docs: any[]; reload: () => void }) {
  const [fila, setFila] = useState<LocalFile[]>([]);
  const [busy, setBusy] = useState(false);
  const add = (fn: () => Promise<any>) => fn().then((r) => { const a = Array.isArray(r) ? r : r ? [r] : []; if (a.length) setFila((x) => [...x, ...a]); }).catch((e) => toast.error(errMsg(e)));
  const enviar = async () => {
    setBusy(true);
    try { const r = await uploadMany(`/people/${pid}/documentos/lote`, { sugerir_ia: "true" }, fila); toast.success(`${r.length} documento(s) enviado(s) — escolha o tipo de cada um`); setFila([]); reload(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const semTipo = docs.filter((d) => !d.rotulo || d.tipo === NAO).length;
  return (
    <Card testID="docs-lote">
      <H>Documentos — vários de uma vez</H>
      <P muted>Selecione vários arquivos ou tire várias fotos seguidas; depois escolha o tipo e de quem é cada documento.</P>
      <View style={s.row}>
        <Btn small iconOnly style={s.flex} variant="outline" label="Galeria" icon={<ImageIcon size={16} color={C.onSurface} />} onPress={() => add(pickImages)} testID="docs-lote-galeria" />
        <Btn small iconOnly style={s.flex} variant="outline" label="Câmera" icon={<Camera size={16} color={C.onSurface} />} onPress={() => add(takePhoto)} testID="docs-lote-camera" />
        <Btn small iconOnly style={s.flex} variant="outline" label="Arquivos (PDF)" icon={<FileText size={16} color={C.onSurface} />} onPress={() => add(() => pickDocuments(ACEITA))} testID="docs-lote-arquivos" />
      </View>
      {fila.length > 0 && <View style={[s.row, { flexWrap: "wrap" }]} testID="docs-lote-fila">{fila.map((f, i) => (
        <Pressable key={i} onPress={() => setFila((x) => x.filter((_, j) => j !== i))} style={st.chip} testID={`docs-lote-fila-${i}`}><Text style={st.chipTxt} numberOfLines={1}>{f.name}</Text><X size={13} color={C.muted} /></Pressable>
      ))}</View>}
      {fila.length > 0 && <Btn label={`Enviar ${fila.length} arquivo(s)`} icon={<Upload size={16} color={C.onBrandPrimary} />} onPress={enviar} loading={busy} testID="docs-lote-enviar" />}
      {semTipo > 0 && <Banner testID="docs-lote-sem-tipo">{`${semTipo} documento(s) com "Tipo não informado": classifique para contar no checklist.`}</Banner>}
      {docs.map((d) => <DocItem key={d.id} pid={pid} d={d} reload={reload} />)}
    </Card>
  );
}

const st = StyleSheet.create({
  item: { gap: 8, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 10 },
  thumb: { width: 56, height: 56, borderRadius: 10, backgroundColor: C.surfaceTertiary, overflow: "hidden", alignItems: "center", justifyContent: "center" },
  nome: { fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface },
  tipo: { fontFamily: F.body, fontSize: 12, color: C.success },
  icon: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  sug: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: C.accentSoft, borderRadius: 10, padding: 8, minHeight: 44 },
  sugTxt: { flex: 1, fontFamily: F.bodyBold, fontSize: 12, color: C.onAccentSoft },
  chip: { flexDirection: "row", alignItems: "center", gap: 4, maxWidth: 160, borderWidth: 1, borderColor: C.border, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 6 },
  chipTxt: { fontFamily: F.body, fontSize: 12, color: C.onSurface, flexShrink: 1 },
});
