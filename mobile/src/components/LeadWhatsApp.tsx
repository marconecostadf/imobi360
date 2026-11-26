import { useOrigens } from "@/src/components/EquipeCfg";
import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { Camera, CalendarPlus, FileText, Image as ImageIcon, Sparkles, X } from "lucide-react-native";
import { api, errMsg, uploadMany } from "@/src/api";
import { useAuth } from "@/src/auth";
import { maskPhone } from "@/src/format";
import { toIso, useProdutos } from "@/src/leads";
import { pickDocuments, pickImages, takePhoto } from "@/src/pick";
import { DataHora } from "@/src/components/AgendaKit";
import type { LocalFile } from "@/src/utils/upload";
import { C, F } from "@/src/theme";
import { Banner, Btn, Chip, Input, Label, P, Select, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { agendar as agendarComVencidos } from "@/src/agendaVencida";

// Espelha frontend/src/components/LeadWhatsApp.jsx: conversa (texto, .txt/.zip, prints) → IA → conferência → lead.
const INFO = [["faixa_valor", "Faixa de valor"], ["entrada_disponivel", "Entrada disponível"], ["parcela_desejada", "Parcela desejada"], ["forma_pagamento", "Forma de pagamento"], ["prazo_compra", "Prazo de compra"], ["finalidade", "Finalidade"]];
const DOCS = ["text/plain", "application/zip", "application/x-zip-compressed", "application/octet-stream", "image/*"];
const joinResumo = (c: any) => [c.resumo, c.proximo_passo && `Próximo passo: ${c.proximo_passo}`].filter(Boolean).join("\n");

/** Botão "Criar lead a partir do WhatsApp": só com leads.whatsapp e com a função ligada em Configurações. */
export function LeadWhatsAppBtn({ onDone }: { onDone: () => void }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [ativo, setAtivo] = useState(false);
  useEffect(() => { if (can("leads.whatsapp")) api.get("/config/leads").then((c: any) => setAtivo(!!c.ia_whatsapp_ativo)).catch(() => {}); }, [can]);
  if (!can("leads.whatsapp") || !ativo) return null;
  return (
    <>
      <Btn variant="outline" label="Criar lead a partir do WhatsApp" icon={<Sparkles size={16} color="#F59E0B" />} onPress={() => setOpen(true)} testID="lead-whatsapp-btn-open" style={{ borderColor: "#FBBF24" }} />
      {open && <LeadWhatsApp onClose={(ok) => { setOpen(false); if (ok) onDone(); }} />}
    </>
  );
}

const HL = ({ on, children }: { on: boolean; children: any }) => <View style={on && st.hl}>{children}</View>;

function Entrada({ onRead }: { onRead: (d: any) => void }) {
  const [texto, setTexto] = useState("");
  const [files, setFiles] = useState<LocalFile[]>([]);
  const [busy, setBusy] = useState(false);
  const add = (fn: () => Promise<any>) => fn().then((r) => { const a = Array.isArray(r) ? r : r ? [r] : []; if (a.length) setFiles((x) => [...x, ...a]); }).catch((e) => toast.error(errMsg(e)));
  const ler = async () => {
    setBusy(true);
    try { onRead(await uploadMany("/leads/whatsapp/extrair", { texto }, files)); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  return (
    <>
      <Input label="Cole a conversa copiada do WhatsApp" multiline value={texto} onChange={setTexto} placeholder="[10/11/2026 14:02] Maria: Oi, vi o anúncio do Unique..." testID="lead-whatsapp-texto" style={{ minHeight: 160 }} />
      <Label>Ou envie a conversa exportada (.txt / .zip) ou prints</Label>
      <View style={s.row}>
        <Btn small iconOnly style={s.flex} variant="outline" label="Arquivo" icon={<FileText size={15} color={C.onSurface} />} onPress={() => add(() => pickDocuments(DOCS))} testID="lead-whatsapp-files" />
        <Btn small iconOnly style={s.flex} variant="outline" label="Prints" icon={<ImageIcon size={15} color={C.onSurface} />} onPress={() => add(pickImages)} testID="lead-whatsapp-images" />
        <Btn small iconOnly style={s.flex} variant="outline" label="Foto" icon={<Camera size={15} color={C.onSurface} />} onPress={() => add(takePhoto)} testID="lead-whatsapp-camera" />
      </View>
      {files.length > 0 && <View style={[s.row, { flexWrap: "wrap" }]} testID="lead-whatsapp-file-list">{files.map((f, i) => (
        <Pressable key={i} onPress={() => setFiles((x) => x.filter((_, j) => j !== i))} style={st.file} testID={`lead-whatsapp-file-${i}`}><Text style={st.fileTxt} numberOfLines={1}>{f.name}</Text><X size={13} color={C.muted} /></Pressable>
      ))}</View>}
      <Btn label={busy ? "A IA está lendo a conversa…" : "Ler com IA"} icon={<Sparkles size={16} color={C.onBrandPrimary} />} onPress={ler} loading={busy} disabled={busy || (!texto.trim() && !files.length)} testID="lead-whatsapp-ler-btn" />
    </>
  );
}

function Conferencia({ r, c, setC, produtos }: { r: any; c: any; setC: (f: (x: any) => any) => void; produtos: any[] }) {
  const origens = useOrigens(c.origem);
  const sv = (k: string) => (v: any) => setC((x: any) => ({ ...x, [k]: v }));
  const inc = (k: string) => (r.campos.incertos || []).includes(k) || (["nome", "telefone", "produto_id"].includes(k) && !c[k]);
  const F_ = ({ k, l, ...p }: any) => <HL on={inc(k)}><Input label={l} value={c[k] || ""} onChange={sv(k)} testID={`ia-campo-${k}`} {...p} /></HL>;
  return (
    <View style={{ gap: 10 }} testID="lead-whatsapp-conferencia">
      <P muted>Confira os dados. Campos em <Text style={st.yellow}> amarelo </Text> a IA não teve certeza.</P>
      {F_({ k: "nome", l: "Nome" })}
      {F_({ k: "telefone", l: "Telefone/WhatsApp", mask: maskPhone, keyboardType: "phone-pad" })}
      {F_({ k: "email", l: "E-mail", keyboardType: "email-address", autoCapitalize: "none" })}
      {F_({ k: "imovel_ou_lote", l: "Quadra/lote ou imóvel citado" })}
      <HL on={inc("produto_id")}><Select label="Produto de interesse" value={c.produto_id || ""} onChange={sv("produto_id")} options={produtos.map((p) => ({ value: p.id, label: p.nome }))} testID="ia-campo-produto" /></HL>
      <HL on={inc("origem")}><Select label="Origem" value={c.origem || ""} onChange={sv("origem")} options={origens} testID="ia-campo-origem" /></HL>
      <View style={s.grid2}>{INFO.map(([k, l]) => <View key={k} style={s.half}>{F_({ k, l })}</View>)}</View>
      {F_({ k: "resumo", l: "Resumo (vai para as observações)", multiline: true })}
      {F_({ k: "proximo_passo", l: "Próximo passo sugerido" })}
      <HL on={inc("proximo_passo_data")}><Label>Data/hora do próximo passo</Label><DataHora d={c.pd || ""} t={c.pt || "09:00"} setD={sv("pd")} setT={sv("pt")} testid="ia-campo-proximo-data" /></HL>
    </View>
  );
}

export function LeadWhatsApp({ onClose }: { onClose: (ok: boolean) => void }) {
  const produtos = useProdutos();
  const [r, setR] = useState<any>(null);
  const [c, setC] = useState<any>({});
  const [aba, setAba] = useState("dados");
  const [busy, setBusy] = useState(false);
  const [criado, setCriado] = useState<string | null>(null);
  const onRead = (d: any) => {
    const pd = (d.campos.proximo_passo_data || "").slice(0, 16);
    setR(d); setAba("dados");
    setC({ ...d.campos, telefone: maskPhone((d.campos.telefone || "").replace(/^55(?=\d{10,11}$)/, "")), origem: d.campos.origem || "WhatsApp", pd: /^\d{4}-\d{2}-\d{2}/.test(pd) ? pd.slice(0, 10) : "", pt: pd.slice(11, 16) || "09:00" });
  };
  const info = Object.fromEntries(INFO.map(([k]) => [k, c[k] || ""]));
  const salvar = async () => {
    setBusy(true);
    try {
      const d = await api.post("/leads", { nome: c.nome, email: c.email || "", telefone: c.telefone, produto_id: c.produto_id, origem: c.origem, interesse_detalhe: c.imovel_ou_lote || "",
        info_comercial: info, observacao: joinResumo(c), anexos: r.anexos, origem_ia: true });
      toast.success(d.ofertado_a ? `Lead criado e ofertado a ${d.ofertado_a}` : "Lead criado");
      if (d.corretor_id && c.pd) setCriado(d.id); else onClose(true);
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const atualizar = async () => {
    try { await api.post(`/leads/${r.duplicado.id}/whatsapp-merge`, { resumo: joinResumo(c), info_comercial: info, anexos: r.anexos }); toast.success("Lead existente atualizado"); onClose(true); } catch (e) { toast.error(errMsg(e)); }
  };
  const agendar = async () => {
    try { await agendarComVencidos({ lead_id: criado, inicio: toIso(c.pd, c.pt), tipo: c.proximo_passo_tipo || "visita", descricao: c.proximo_passo }); toast.success("Agendamento criado"); } catch (e) { toast.error(errMsg(e)); }
    onClose(true);
  };
  return (
    <Sheet visible onClose={() => onClose(false)} title="Criar lead a partir do WhatsApp" testID="lead-whatsapp-dialog">
      {criado ? (
        <View style={{ gap: 12 }} testID="lead-whatsapp-agendar">
          <P>Próximo passo sugerido: <Text style={s.bold}>{c.proximo_passo || "agendamento"}</Text> ({c.pd.split("-").reverse().join("/")} às {c.pt}).</P>
          <Btn label="Criar agendamento" icon={<CalendarPlus size={16} color={C.onBrandPrimary} />} onPress={agendar} testID="lead-whatsapp-agendar-btn" />
          <Btn variant="ghost" label="Agora não" onPress={() => onClose(true)} testID="lead-whatsapp-agendar-skip" />
        </View>
      ) : !r ? <Entrada onRead={onRead} /> : (
        <>
          {r.duplicado && (
            <Banner testID="lead-whatsapp-duplicado">
              <P>Já existe um lead com este telefone/e-mail: <Text style={s.bold}>{r.duplicado.nome}</Text>{r.duplicado.corretor_nome ? ` (${r.duplicado.corretor_nome})` : ""}.{r.duplicado.visivel ? "" : " Ele pertence a outra equipe — fale com o gestor."}</P>
              {r.duplicado.visivel && <Btn small label="Atualizar o lead existente" onPress={atualizar} testID="lead-whatsapp-atualizar-btn" />}
            </Banner>
          )}
          <View style={s.row}>
            <Chip label="Dados extraídos" active={aba === "dados"} onPress={() => setAba("dados")} testID="lead-whatsapp-tab-dados" />
            <Chip label="Conversa" active={aba === "conversa"} onPress={() => setAba("conversa")} testID="lead-whatsapp-tab-conversa" />
          </View>
          {aba === "dados" ? <Conferencia r={r} c={c} setC={setC} produtos={produtos} /> : (
            <View style={st.conv} testID="lead-whatsapp-conversa">
              <ScrollView nestedScrollEnabled style={{ maxHeight: 420 }}><Text style={st.convTxt} selectable>{r.conversa || "(conversa enviada em imagens)"}</Text></ScrollView>
              {r.anexos.length > 0 && <Text style={st.anexos}>Anexos: {r.anexos.map((a: any) => a.nome).join(", ")}</Text>}
            </View>
          )}
          <View style={s.row}>
            <Btn style={s.flex} variant="ghost" label="Voltar" onPress={() => setR(null)} testID="lead-whatsapp-voltar" />
            <Btn style={{ flex: 2 }} label="Confirmar e salvar lead" onPress={salvar} loading={busy} disabled={busy || !c.nome || !c.telefone || !c.produto_id} testID="lead-whatsapp-salvar-btn" />
          </View>
        </>
      )}
    </Sheet>
  );
}

const st = StyleSheet.create({
  hl: { backgroundColor: "#FEF9C3", borderColor: "#FACC15", borderWidth: 1.5, borderRadius: 14, padding: 8 },
  yellow: { backgroundColor: "#FEF9C3", fontFamily: F.bodyBold },
  file: { flexDirection: "row", alignItems: "center", gap: 6, maxWidth: "100%", borderWidth: 1, borderColor: C.border, borderRadius: 999, paddingHorizontal: 12, minHeight: 36, backgroundColor: C.surfaceSecondary },
  fileTxt: { fontFamily: F.body, fontSize: 12, color: C.onSurface, flexShrink: 1 },
  conv: { backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 12, gap: 8 },
  convTxt: { fontFamily: "monospace", fontSize: 12, color: C.onSurface, lineHeight: 18 },
  anexos: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
