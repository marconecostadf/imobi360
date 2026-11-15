import { useEffect, useState } from "react";
import { View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Download } from "lucide-react-native";
import { api, errMsg, postDownload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, Chip, Chips, Input, P, Screen } from "@/src/ui";
import { Filtros } from "@/src/components/extracao/Filtros";
import { Colunas } from "@/src/components/extracao/Colunas";
import { Modelos } from "@/src/components/extracao/Modelos";
import { Previa } from "@/src/components/extracao/Previa";
import { MIME } from "@/src/components/extracao/consts";

function useOpcoes() {
  const [o, setO] = useState<Record<string, [string, string][]>>({});
  useEffect(() => {
    const set = (k: string, v: [string, string][]) => setO((x) => ({ ...x, [k]: v }));
    api.get("/users/options").then((r: any[]) => set("corretores", r.map((u) => [u.id, u.name]))).catch(() => {});
    api.get("/loteamentos").then((r: any[]) => set("loteamentos", r.map((l) => [l.id, l.nome]))).catch(() => {});
    api.get("/crm/config").then((c: any) => { set("etapas", (c.colunas || []).map((e: any) => [e.id, e.nome])); set("motivos", (c.motivos || []).map((m: string) => [m, m])); set("tipos", (c.tipos_imovel || []).map((t: string) => [t, t])); }).catch(() => {});
  }, []);
  return o;
}

export default function ExtracaoScreen() {
  const { base: b0 } = useLocalSearchParams<{ base?: string }>();
  const { user } = useAuth();
  const router = useRouter();
  const sdr = user?.role === "SDR";
  const base = sdr || user?.role === "CORRETOR" ? "leads" : b0 === "clientes" ? "clientes" : "leads";
  const [cols, setCols] = useState<any[]>([]);
  const [sel, setSel] = useState<string[]>([]);
  const [f, setF] = useState<any>({});
  const [masc, setMasc] = useState(true);
  const [obrig, setObrig] = useState(true);
  const [prev, setPrev] = useState<any>(null);
  const [modelos, setModelos] = useState<any[]>([]);
  const [busy, setBusy] = useState("");
  const [q, setQ] = useState("");
  const [marc, setMarc] = useState<string[]>([]);
  const opts = useOpcoes();
  const loadModelos = () => api.get(`/extracao/${base}/modelos`).then(setModelos).catch(() => {});
  useEffect(() => {
    setF({}); setPrev(null);
    api.get(`/extracao/${base}/colunas`).then((r: any) => { setCols(r.colunas); setSel(r.colunas.map((c: any) => c.id)); setObrig(r.mascarar_obrigatorio); }).catch((e) => toast.error(errMsg(e)));
    loadModelos();
  }, [base]); // eslint-disable-line react-hooks/exhaustive-deps
  const body = (formato?: string) => ({ filtros: Object.fromEntries(Object.entries(f).filter(([, v]) => v)), colunas: sel, mascarar: obrig || masc, q, limit: 100, ...(formato ? { formato, ids: marc } : {}) });
  useEffect(() => { if (!sel.length) return; const t = setTimeout(() => preview(), 400); return () => clearTimeout(t); }, [f, sel, q, masc]); // eslint-disable-line react-hooks/exhaustive-deps
  const preview = async () => { setBusy("prev"); try { setPrev(await api.post(`/extracao/${base}/preview`, body())); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); } };
  const exportar = async (fm: string) => {
    setBusy(fm);
    try { await postDownload(`/extracao/${base}/exportar`, body(fm), `extracao_${base}.${fm}`, MIME[fm]); toast.success("Extração gerada e registrada no histórico"); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  return (
    <Screen back title={base === "clientes" ? "Extração de Clientes" : "Extração de Leads"} testID={`extracao-${base}-page`}
      sub={`Filtros e colunas, pré-visualize e exporte em Excel, CSV ou PDF. ${user?.role === "ADMIN" ? "Você extrai toda a base." : "Somente a base que você pode ver."}`}>
      {!sdr && user?.role !== "CORRETOR" && <Chips>{[["clientes", "Clientes"], ["leads", "Leads"]].map(([k, l]) => <Chip key={k} label={l} active={base === k} onPress={() => router.setParams({ base: k })} testID={`ext-base-${k}`} />)}</Chips>}
      <Filtros base={base} f={f} setF={setF} opts={opts} masc={masc} setMasc={setMasc} obrig={obrig} />
      <Colunas cols={cols} sel={sel} setSel={setSel} />
      <Modelos base={base} modelos={modelos} reload={loadModelos} f={f} sel={sel} aplicar={(m) => { setF(m.filtros || {}); setSel(m.colunas?.length ? m.colunas : cols.map((c) => c.id)); }} />
      <Input label="Busca rápida" value={q} onChange={setQ} placeholder="Nome, telefone ou CPF" testID="ext-busca" />
      {marc.length > 0 && <P muted testID="ext-selecionados">{marc.length} selecionado(s) — a exportação leva só eles (toque longo para marcar)</P>}
      <View style={{ flexDirection: "row", gap: 8 }}>
        {["xlsx", "csv", "pdf"].map((fm) => <Btn key={fm} style={{ flex: 1 }} variant="outline" label={fm === "xlsx" ? "Excel" : fm.toUpperCase()} icon={<Download size={16} color={C.onSurface} />} loading={busy === fm} disabled={!sel.length || !!busy} onPress={() => exportar(fm)} testID={`ext-exportar-${fm}`} />)}
      </View>
      <Previa prev={prev} base={base} marc={marc} setMarc={setMarc} onOpen={(r) => router.push(base === "leads" ? `/lead/${r._id}` : `/pessoa/${r._id}?tipo=cliente`)} />
    </Screen>
  );
}
