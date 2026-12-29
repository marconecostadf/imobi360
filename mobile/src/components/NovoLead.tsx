import { useOrigens } from "@/src/components/EquipeCfg";
import { useEffect, useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { maskPhone } from "@/src/format";
import { toIso } from "@/src/leads";
import { DataHora } from "@/src/components/AgendaKit";
import { C, F } from "@/src/theme";
import { Banner, Btn, Chip, Chips, Input, P, Select, Sheet, Toggle } from "@/src/ui";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { EscolhaDistribuicao, distribuicaoOk } from "@/src/components/Distribuir";

// Espelha NovoLead de frontend/src/pages/Leads.jsx (lead próprio do corretor + "Lead do plantão" com a visita no mesmo formulário).
const VAZIO = { nome: "", email: "", telefone: "", produto_id: "", imovel_id: "", origem: "", tipo_imovel: "", observacao: "" };
const VISITA = { modo: "agora", d: "", t: "", local: "", observacao: "" };
const TIPOS = ["Loteamento", "Apartamento", "Casa", "Usados", "Chácara", "Fazenda"];

function BlocoPlantao({ pl, setPl, info }: { pl: any; setPl: (fn: (x: any) => any) => void; info: any }) {
  const sv = (k: string) => (v: any) => setPl((x) => ({ ...x, visita: { ...x.visita, [k]: v } }));
  const v = pl.visita;
  return (
    <View style={st.bloco} testID="lead-plantao-bloco">
      {info?.plantao ? <Text style={st.small} testID="lead-plantao-escala">Escalado hoje: <Text style={st.bold}>{info.plantao.local_nome}</Text>{info.plantao.periodo ? ` · ${info.plantao.periodo}` : ""} ({info.plantao.inicio}–{info.plantao.fim})</Text>
        : <Text style={[st.small, { color: C.warning }]} testID="lead-plantao-sem-escala">{info ? "Você não está escalado hoje — escolha o local do plantão." : "Buscando seu plantão de hoje…"}</Text>}
      <Select label="Local do plantão" value={pl.local_id} onChange={(x) => setPl((y) => ({ ...y, local_id: x }))} options={(info?.locais || []).map((l: any) => ({ value: l.id, label: l.nome }))} testID="lead-plantao-local" />
      <Text style={st.label}>VISITA</Text>
      <Chips>
        {[["agora", "Cliente visitou agora"], ["agendar", "Agendar visita"], ["", "Sem visita"]].map(([k, l]) => <Chip key={k || "nenhuma"} label={l} active={v.modo === k} onPress={() => sv("modo")(k)} testID={`lead-visita-${k || "nenhuma"}`} />)}
      </Chips>
      {v.modo === "agendar" && <>
        <DataHora d={v.d} t={v.t} setD={sv("d")} setT={sv("t")} testid="lead-visita-inicio" />
        <Input label="Local da visita (opcional)" value={v.local} onChange={sv("local")} placeholder="Padrão: local do plantão" testID="lead-visita-local" />
      </>}
      {!!v.modo && <Input label="Observação da visita (lotes de interesse, perfil)" value={v.observacao} onChange={sv("observacao")} multiline testID="lead-visita-obs" />}
    </View>
  );
}

const msgOk = (d: any) => (d.atribuido_a ? `Lead cadastrado e atribuído direto a ${d.atribuido_a}` : d.corretor_id && !d.roleta
  ? `Lead cadastrado e atribuído a você${d.timer ? " — timer iniciado" : " (lead próprio, sem timer)"}${d.visita ? (d.visita.status === "visitou" ? " · visita registrada" : " · visita agendada") : ""}`
  : d.ofertado_a ? `Lead cadastrado e ofertado a ${d.ofertado_a} (roleta ${d.roleta})` : d.roleta ? `Lead aguardando distribuição na roleta ${d.roleta}` : "Lead cadastrado — aguardando distribuição pelo SDR");

type P = { open: boolean; onClose: (ok: boolean) => void; produtos: any[]; proprio?: boolean; onSaved?: () => void };
export function NovoLead({ open, onClose, produtos, proprio, onSaved }: P) {
  const origens = useOrigens();
  const { can } = useAuth();
  const distribui = !proprio && can("leads.distribuir");
  const [dist, setDist] = useState<any>({ modo: "auto" });
  const [f, setF] = useState<any>(VAZIO);
  const [imoveis, setImoveis] = useState<any[]>([]);
  const [plantao, setPlantao] = useState(false);
  const [pl, setPl] = useState<any>({ local_id: "", visita: VISITA });
  const [info, setInfo] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { if (open) { setF(VAZIO); setPlantao(false); setErr(""); setDist({ modo: "auto" }); setPl((x: any) => ({ ...x, visita: VISITA })); } }, [open]);
  useEffect(() => { if (plantao && !info) api.get("/leads/plantao-hoje").then((r: any) => { setInfo(r); setPl((x: any) => ({ ...x, local_id: x.local_id || r.plantao?.local_id || "" })); }).catch(() => setInfo({ locais: [] })); }, [plantao]); // eslint-disable-line
  useEffect(() => { if (f.produto_id === "imoveis" && !imoveis.length) api.get("/imoveis").then(setImoveis).catch(() => {}); }, [f.produto_id]); // eslint-disable-line
  const sv = (k: string) => (v: any) => { setErr(""); setF((x: any) => ({ ...x, [k]: v })); };
  const v = pl.visita;
  const ok = (!distribui || distribuicaoOk(dist)) && !!f.nome && !!f.telefone && !!(f.produto_id || (plantao && pl.local_id)) && (!plantao || !!pl.local_id) && !(plantao && v.modo === "agendar" && (!v.d || !/^\d{2}:\d{2}$/.test(v.t)));
  const save = async (outro: boolean) => {
    setBusy(true); setErr("");
    try {
      const visita = { modo: v.modo, observacao: v.observacao, ...(v.modo === "agendar" ? { inicio: toIso(v.d, v.t), local: v.local } : {}) };
      const d = await api.post("/leads", { ...f, imovel_id: f.imovel_id || null, plantao: plantao ? { local_id: pl.local_id, visita } : null,
        ...(distribui && dist.modo === "roleta" ? { roleta_id: dist.roleta_id } : {}), ...(distribui && dist.modo === "direto" ? { corretor_id: dist.corretor_id } : {}) });
      toast.success(msgOk(d));
      if (outro) { setF((x: any) => ({ ...VAZIO, produto_id: plantao ? x.produto_id : "" })); setPl((x: any) => ({ ...x, visita: VISITA })); onSaved?.(); } else onClose(true);
    } catch (e) { setErr(errMsg(e)); toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const localNome = (info?.locais || []).find((l: any) => l.id === pl.local_id)?.nome;
  return (
    <Sheet visible={open} onClose={() => onClose(false)} title="Novo lead" testID="novo-lead-dialog">
      {proprio && <Toggle label="Lead do plantão" value={plantao} onChange={setPlantao} testID="lead-plantao-check" />}
      <Input label="Nome" value={f.nome} onChange={(v) => sv("nome")(v.toUpperCase())} autoCapitalize="characters" testID="lead-nome-input" />
      <PhoneInput label="Telefone / WhatsApp" value={f.telefone} onChange={sv("telefone")} testID="lead-telefone-input" />
      <Input label="E-mail (opcional)" value={f.email} onChange={sv("email")} keyboardType="email-address" autoCapitalize="none" testID="lead-email-input" />
      <Select label={plantao ? "Produto (padrão: empreendimento do plantão)" : "Produto de interesse"} value={f.produto_id} onChange={(x) => setF((y: any) => ({ ...y, produto_id: x, imovel_id: "" }))}
        options={produtos.map((p) => ({ value: p.id, label: p.id === "imoveis" ? "Imóvel" : p.nome }))} placeholder={plantao ? "Do plantão" : "Selecione…"} testID="lead-produto-select" />
      {proprio ? <Text style={st.small} testID="lead-origem-propria">Origem: <Text style={st.bold}>{plantao ? `Plantão – ${localNome || "…"}` : "Captação própria do corretor"}</Text></Text>
        : <Select label="Origem" value={f.origem} onChange={sv("origem")} options={origens} testID="lead-origem-select" />}
      <Select label="Tipo de imóvel de interesse" value={f.tipo_imovel || ""} onChange={sv("tipo_imovel")} options={TIPOS} placeholder="Não informado" testID="lead-tipo-imovel-select" />
      {f.produto_id === "imoveis" && <Select label="Imóvel da carteira" placeholder="Genérico (sem imóvel definido)" value={f.imovel_id} onChange={sv("imovel_id")}
        options={imoveis.map((i) => ({ value: i.id, label: `${i.codigo || ""} ${i.titulo || i.tipo || ""}`.trim() }))} testID="lead-imovel-select" />}
      <Input label="Observação (opcional)" placeholder="Ex.: pergunta específica do cliente" value={f.observacao} onChange={sv("observacao")} multiline testID="lead-obs-input" />
      {plantao && <BlocoPlantao pl={pl} setPl={setPl} info={info} />}
      {distribui && <View style={st.dist} testID="lead-distribuicao"><Text style={st.label}>DISTRIBUIÇÃO</Text><EscolhaDistribuicao value={dist} onChange={setDist} auto /></View>}
      <P muted>{proprio ? "Lead próprio: fica com você, não entra na roleta." : "A data de entrada é registrada automaticamente."}</P>
      {!!err && <Banner tone="error" testID="lead-save-error">{err}</Banner>}
      {plantao && <Btn variant="outline" label="Salvar e cadastrar outro" onPress={() => save(true)} loading={busy} disabled={!ok} testID="lead-save-outro-btn" />}
      <Btn label="Cadastrar lead" onPress={() => save(false)} loading={busy} disabled={!ok} testID="lead-save-btn" />
    </Sheet>
  );
}

const st = StyleSheet.create({
  bloco: { gap: 10, borderWidth: 1, borderColor: "#A7F3D0", backgroundColor: "#ECFDF5", borderRadius: 14, padding: 12 },
  small: { fontFamily: F.body, fontSize: 13, color: C.onSurfaceSecondary },
  bold: { fontFamily: F.bodyBold, color: C.onSurface },
  dist: { gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 14, padding: 12 },
  label: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.8, color: C.muted },
});
