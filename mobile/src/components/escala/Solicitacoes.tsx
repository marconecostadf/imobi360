import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { br, opts, SOL_STATUS, SOL_TIPOS } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Card, DateInput, Empty, Input, P, Select, Sheet, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { toast } from "@/src/toast";
import { SolicitarSheet } from "@/src/components/escala/Dialogs";
import { erroEscala } from "@/src/components/escala/ErroEscala";

function Decidir({ x, onClose, onDone }: { x: any; onClose: () => void; onDone: () => void }) {
  const [dec, setDec] = useState("atendida");
  const [just, setJust] = useState("");
  const [acao, setAcao] = useState(x.plantao_id ? (x.tipo === "folga" ? "remover" : "mover") : x.tipo === "extra" ? "incluir" : "");
  const [alt, setAlt] = useState<any>({ data: x.data || "", local_id: x.local_id || "", periodo_id: x.periodo_id || "", corretor_id: "", escala_id: "" });
  const [locais, setLocais] = useState<any[]>([]);
  const [escalas, setEscalas] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [afet, setAfet] = useState<any[] | null>(null);
  useEffect(() => { api.get("/plantao-locais").then((r: any[]) => setLocais(r.filter((l) => l.ativo))).catch(() => {}); api.get("/escalas").then(setEscalas).catch(() => {}); api.get("/escala/corretores").then(setCors).catch(() => {}); }, []);
  const escAtual = escalas.find((e) => e.id === (alt.escala_id || x.escala_id));
  const locaisEsc = escAtual ? locais.filter((l) => escAtual.local_ids.includes(l.id)) : locais;
  const alteracao = acao ? { acao, plantao_id: x.plantao_id, ...alt, corretor_id: acao === "incluir" ? alt.corretor_id || x.corretor_id : alt.corretor_id || null, escala_id: alt.escala_id || null } : null;
  useEffect(() => { setAfet(null); if (alteracao && dec !== "nao_atendida") api.post(`/escala/solicitacoes/${x.id}/previa`, alteracao).then((r) => setAfet(r.afetados)).catch(() => {}); }, [acao, JSON.stringify(alt), dec]); // eslint-disable-line
  const lc = locais.find((l) => l.id === alt.local_id);
  const enviar = async () => {
    try { await api.post(`/escala/solicitacoes/${x.id}/decidir`, { decisao: dec, justificativa: just, alteracoes: dec !== "nao_atendida" && alteracao ? [alteracao] : [] }); toast.success("Decisão registrada e corretor notificado"); onDone(); } catch (e) { erroEscala(e); }
  };
  const sa = (k: string) => (v: any) => setAlt((a: any) => ({ ...a, [k]: v, ...(k === "local_id" ? { periodo_id: "" } : {}) }));
  return (
    <Sheet visible onClose={onClose} title={`${x.corretor_nome}: ${SOL_TIPOS[x.tipo]}`} testID="decidir-dialog">
      {!!x.plantao_desc && <P>{x.plantao_desc}</P>}
      <P muted>{[x.preferencia, x.motivo].filter(Boolean).join(" ")}</P>
      <Select label="Decisão" value={dec} onChange={setDec} allowEmpty={false} options={[{ value: "atendida", label: "Atendida" }, { value: "parcial", label: "Atendida parcialmente" }, { value: "nao_atendida", label: "Não atendida" }]} testID="decidir-decisao" />
      {dec !== "nao_atendida" && <Card>
        <Select label="Aplicar na escala" value={acao} onChange={setAcao} placeholder="(sem alteração automática)" options={[...(x.plantao_id ? [{ value: "mover", label: "Mover o plantão para…" }, { value: "remover", label: "Retirar o corretor (folga)" }, { value: "atribuir", label: "Substituir por outro corretor" }] : []), { value: "incluir", label: "Incluir plantão" }]} testID="decidir-acao" />
        {acao === "incluir" && <Select label="Escala" value={alt.escala_id} onChange={sa("escala_id")} options={opts(escalas)} testID="decidir-escala" />}
        {["mover", "incluir"].includes(acao) && <>
          <DateInput label="Data" value={alt.data} onChange={sa("data")} testID="decidir-data" />
          <Select label="Local" value={alt.local_id} onChange={sa("local_id")} options={opts(locaisEsc)} testID="decidir-local" />
          {lc && <Select label="Período" value={alt.periodo_id} onChange={sa("periodo_id")} options={opts(lc.periodos)} testID="decidir-periodo" />}
        </>}
        {acao === "atribuir" && <Select label="Novo corretor" value={alt.corretor_id} onChange={sa("corretor_id")} options={opts(cors)} testID="decidir-corretor" />}
        {afet && <P testID="decidir-afetados"><Text style={s.bold}>Afetados: </Text>{afet.length ? afet.map((a) => `${a.nome} (${a.efeito})`).join("; ") : "ninguém além do solicitante"}</P>}
      </Card>}
      <Input label={dec === "atendida" ? "Justificativa (opcional)" : "Justificativa (obrigatória)"} multiline value={just} onChange={setJust} testID="decidir-justificativa" />
      <Btn label="Registrar decisão" onPress={enviar} disabled={dec !== "atendida" && !just.trim()} testID="decidir-enviar" />
    </Sheet>
  );
}

const COR: Record<string, string> = { pendente: "#92400E", atendida: "#065F46", parcial: "#075985", nao_atendida: "#991B1B", cancelada: C.muted };

export function SolicitacoesEscala() {
  const { can, user } = useAuth();
  const ger = can("escala.gerenciar");
  const [f, setF] = useState({ status: "", corretor_id: "", local_id: "", inicio: "", fim: "" });
  const [items, setItems] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const [dec, setDec] = useState<any>(null);
  const [nova, setNova] = useState(false);
  const load = () => api.get("/escala/solicitacoes", Object.fromEntries(Object.entries(f).filter(([, v]) => v))).then(setItems).catch(() => {});
  useEffect(() => { load(); }, [JSON.stringify(f)]); // eslint-disable-line
  useEffect(() => { api.get("/escala/corretores").then(setCors).catch(() => {}); api.get("/plantao-locais").then(setLocais).catch(() => {}); }, []);
  const cancelar = async (x: any) => { try { await api.post(`/escala/solicitacoes/${x.id}/cancelar`); load(); } catch (e) { erroEscala(e); } };
  const sf = (k: string) => (v: any) => setF((x) => ({ ...x, [k]: v }));
  return (
    <View style={{ gap: 10 }} testID="escala-solicitacoes">
      <Btn label="Nova solicitação" onPress={() => setNova(true)} testID="sol-nova" />
      <Card>
        <Select label="Status" value={f.status} onChange={sf("status")} options={Object.entries(SOL_STATUS).map(([value, label]) => ({ value, label }))} placeholder="Todos" testID="sol-f-status" />
        {(ger || can("escala.equipe")) && <Select label="Corretor" value={f.corretor_id} onChange={sf("corretor_id")} options={opts(cors)} placeholder="Todos" testID="sol-f-corretor" />}
        <Select label="Local" value={f.local_id} onChange={sf("local_id")} options={opts(locais)} placeholder="Todos" testID="sol-f-local" />
        <View style={s.grid2}><DateInput style={s.half} label="De" value={f.inicio} onChange={sf("inicio")} testID="sol-f-inicio" /><DateInput style={s.half} label="Até" value={f.fim} onChange={sf("fim")} testID="sol-f-fim" /></View>
        <LimparFiltros testID="escala-sol-limpar-filtros" ativo={Object.values(f).some(Boolean)} onPress={() => setF({ status: "", corretor_id: "", local_id: "", inicio: "", fim: "" })} />
      </Card>
      {items.map((x) => (
        <Card key={x.id} style={x.status === "pendente" ? { borderColor: "#FCD34D" } : undefined} testID={`sol-${x.id}`}>
          <Text style={[s.p, s.bold]}>{x.corretor_nome} · {SOL_TIPOS[x.tipo]}</Text>
          <Text style={[s.p, s.bold, { color: COR[x.status] }]} testID={`sol-status-${x.id}`}>{SOL_STATUS[x.status]}</Text>
          {!!x.plantao_desc && <P>{x.plantao_desc}</P>}
          <P muted>{[x.data && `Data: ${br(x.data)}`, x.local_nome, x.preferencia].filter(Boolean).join(" · ")}</P>
          <P>{x.motivo}</P>
          {!!x.justificativa && <P muted>Resposta de {x.decidido_por}: {x.justificativa}</P>}
          <P muted>{fmtDateTime(x.created_at)}</P>
          <View style={s.row}>
            {ger && x.status === "pendente" && <Btn small label="Decidir" onPress={() => setDec(x)} testID={`sol-decidir-${x.id}`} />}
            {x.corretor_id === user?.id && x.status === "pendente" && <Btn small variant="outline" label="Cancelar" onPress={() => cancelar(x)} testID={`sol-cancelar-${x.id}`} />}
          </View>
        </Card>
      ))}
      {!items.length && <Empty testID="sol-vazio">Nenhuma solicitação.</Empty>}
      {dec && <Decidir x={dec} onClose={() => setDec(null)} onDone={() => { setDec(null); load(); }} />}
      {nova && <SolicitarSheet p={null} onClose={() => setNova(false)} onDone={() => { setNova(false); load(); }} />}
    </View>
  );
}
