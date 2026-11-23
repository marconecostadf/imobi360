import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { ChevronLeft, ChevronRight, FileDown } from "lucide-react-native";
import { api, errMsg, shareFile } from "@/src/api";
import { addDays, addMonths, br, fimMes, hoje, inicioMes, inicioSemana, opts, range } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Card, Empty, Select, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { toast } from "@/src/toast";
import { Grade } from "@/src/components/escala/Grade";
import { router } from "expo-router";
import { useAuth } from "@/src/auth";
import { erroEscala } from "@/src/components/escala/ErroEscala";
import { PendentesBanner, celulasPend, usePendentes } from "@/src/components/escala/Pendentes";

export function EscalaGeral() {
  const [vis, setVis] = useState("semana");
  const [ref, setRef] = useState(inicioSemana(hoje()));
  const [f, setF] = useState({ local_id: "", corretor_id: "", periodo_id: "" });
  const [pls, setPls] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const base = vis === "semana" ? inicioSemana(ref) : inicioMes(ref);
  const fim = vis === "semana" ? addDays(base, 6) : fimMes(base);
  const ini = base < hoje() && hoje() <= fim ? hoje() : base; // período atual: do dia de hoje em diante
  const filtros = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
  useEffect(() => { api.get("/plantao-locais").then(setLocais).catch(() => {}); api.get("/escala/corretores").then(setCors).catch(() => {}); }, []);
  useEffect(() => { api.get("/escala/geral", { inicio: ini, fim, ...filtros }).then(setPls).catch(() => setPls([])); }, [ini, fim, JSON.stringify(f)]); // eslint-disable-line
  const [xs, setXs] = useState<any[]>([]);
  useEffect(() => { api.get("/local-exclusoes/celulas", { inicio: ini, fim, ...(f.local_id ? { local_id: f.local_id } : {}) }).then(setXs).catch(() => setXs([])); }, [ini, fim, f.local_id]);
  const xv = f.corretor_id ? [] : xs.filter((c) => !f.periodo_id || c.periodo_id === f.periodo_id);
  const nav = (n: number) => setRef(vis === "semana" ? addDays(base, 7 * n) : addMonths(base, n));
  const pdf = () => shareFile(`/escala/geral.pdf?${new URLSearchParams({ inicio: ini, fim, ...filtros }).toString()}`, `escala_${ini}_${fim}.pdf`).catch((e) => erroEscala(e));
  const lc = locais.find((x) => x.id === f.local_id);
  const { can } = useAuth();
  const podeEditar = can("escala.gerenciar") || can("escala.montar");
  const [salvas, setSalvas] = useState<any[]>([]);
  useEffect(() => { if (podeEditar) api.get("/escalas-salvas").then(setSalvas).catch(() => {}); }, [podeEditar]);
  const ids = [...new Set(pls.map((p) => p.escala_id))];
  const daqui = salvas.filter((e) => e.status === "publicada" && ids.includes(e.id));
  const [pend, loadPend] = usePendentes(podeEditar);
  return (
    <View style={{ gap: 12 }} testID="escala-geral">
      {podeEditar && <PendentesBanner lista={pend} onAplicado={() => { loadPend(); setF((x) => ({ ...x })); }} />}
      {podeEditar && daqui.length > 0 && <Card testID="geral-editar-lista">
        <Text style={[s.p, s.bold]}>Escalas neste período</Text>
        {daqui.map((e) => <Btn key={e.id} small variant="outline" label={`Editar ${e.nome}`} onPress={() => router.setParams({ aba: "montar", editar: e.id })} testID={`geral-editar-${e.id}`} />)}
      </Card>}
      <Card>
        <View style={s.row}>
          {["semana", "mes"].map((v) => <Btn key={v} small style={s.flex} variant={vis === v ? "primary" : "outline"} label={v === "semana" ? "Semanal" : "Mensal"} onPress={() => setVis(v)} testID={`geral-vis-${v}`} />)}
        </View>
        <View style={[s.row, { justifyContent: "space-between" }]}>
          <Btn small variant="outline" label="" icon={<ChevronLeft size={18} color={C.onSurface} />} onPress={() => nav(-1)} testID="geral-ant" />
          <Text style={[s.p, s.bold]} testID="geral-intervalo">{br(ini)} a {br(fim)}</Text>
          <Btn small variant="outline" label="" icon={<ChevronRight size={18} color={C.onSurface} />} onPress={() => nav(1)} testID="geral-prox" />
        </View>
        <Select label="Local" value={f.local_id} onChange={(v) => setF({ ...f, local_id: v, periodo_id: "" })} options={opts(locais)} placeholder="Todos" testID="geral-f-local" />
        {lc && <Select label="Período" value={f.periodo_id} onChange={(v) => setF({ ...f, periodo_id: v })} options={opts(lc.periodos)} placeholder="Todos" testID="geral-f-periodo" />}
        <Select label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={opts(cors)} placeholder="Todos" testID="geral-f-corretor" />
        <View style={s.between}>
          <LimparFiltros testID="geral-limpar-filtros" ativo={Object.values(f).some(Boolean)} onPress={() => setF({ local_id: "", corretor_id: "", periodo_id: "" })} />
          <Btn iconOnly variant="outline" label="Compartilhar PDF" icon={<FileDown size={18} color={C.onSurface} />} onPress={pdf} testID="geral-pdf" />
        </View>
      </Card>
      {pls.length || xv.length ? <Grade plantoes={pls} exclusoes={xv} dias={range(ini, fim)} pend={celulasPend(pend)} /> : <Empty testID="geral-vazia">Nenhum plantão publicado neste período.</Empty>}
    </View>
  );
}
