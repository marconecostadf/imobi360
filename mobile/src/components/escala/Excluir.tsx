import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Banner, Btn, Chip, Input, Loading, P, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { erroEscala } from "@/src/components/escala/ErroEscala";

// Exclusão de escala (rascunho / publicada) e Lixeira — espelha frontend/src/components/escala/Excluir.jsx
const br = (d?: string) => (d ? d.split("-").reverse().join("/") : "");

export function podeExcluir(can: (p: string) => boolean, user: any, e: any) {
  if (!e || user?.role === "CORRETOR") return false;
  if (e.status === "rascunho") return can("escala.excluir_rascunho") && (user.role !== "SUPERVISOR" || e.created_by === user.name);
  return can("escala.excluir_publicada");
}

export function ExcluirEscala({ id, onClose, onDone }: { id: string; onClose: () => void; onDone?: (d: any) => void }) {
  const { can } = useAuth();
  const [m, setM] = useState<any>(null);
  const [f, setF] = useState({ modo: "inteira", motivo: "", outro: "", palavra: "" });
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/escalas/${id}/impacto-exclusao`).then((r: any) => { setM(r); setF((x) => ({ ...x, modo: r.modo_padrao })); }).catch((e) => { erroEscala(e); onClose(); }); }, [id]);
  const pub = m?.status === "publicada";
  const inteiraOk = m && (!m.iniciada || can("escala.excluir_total"));
  const motivo = f.motivo === "Outro" ? (f.outro.trim() ? `Outro: ${f.outro.trim()}` : "") : f.motivo;
  const ok = m && (!pub || (motivo && f.palavra.trim().toUpperCase() === "EXCLUIR" && (f.modo === "futuros" || inteiraOk)));
  const go = async () => {
    setBusy(true);
    try { const d = await api.post(`/escalas/${id}/excluir`, { modo: f.modo, motivo, palavra: f.palavra }); toast.success(pub ? `${d.removidos} plantão(ões) removido(s), ${d.avisados} corretor(es) avisado(s)` : "Rascunho excluído — enviado para a lixeira"); onDone?.(d); onClose(); }
    catch (e) { erroEscala(e); } finally { setBusy(false); }
  };
  return (
    <Sheet visible onClose={onClose} title={pub ? `Excluir escala publicada — ${m?.nome || ""}` : "Excluir rascunho"} testID="excluir-escala-sheet">
      {!m ? <Loading /> : !pub ? <P testID="excluir-rascunho-texto">Excluir o rascunho {m.nome} – {br(m.inicio)} a {br(m.fim)}?</P> : (
        <View style={{ gap: 8 }}>
          <Banner testID="excluir-impacto">
            <P>Período: {br(m.inicio)} a {br(m.fim)} · Local: {m.locais.join(", ") || "—"}</P>
            <P testID="excluir-impacto-futuros">{m.plantoes_futuros} plantão(ões) futuro(s){m.corretores.length ? `: ${m.corretores.map((c: any) => `${c.nome} (${c.datas.map(br).join(", ")})`).join("; ")}` : ""}</P>
            <P testID="excluir-impacto-trocas">Trocas pendentes: {m.trocas_pendentes} · Alterações pendentes: {m.alteracoes_pendentes}</P>
            <P testID="excluir-impacto-roleta">{m.turno_andamento.length ? `Turno em andamento hoje (Roleta do Plantão): ${m.turno_andamento.join("; ")} — os dias de hoje são mantidos` : "Nenhum turno em andamento hoje usando esta escala na Roleta do Plantão"}</P>
          </Banner>
          {m.iniciada && <Chip label={`SOMENTE OS DIAS FUTUROS (a partir de ${br(m.corte)})`} active={f.modo === "futuros"} onPress={() => setF({ ...f, modo: "futuros" })} testID="excluir-modo-futuros" />}
          {inteiraOk ? <Chip label="A ESCALA INTEIRA" active={f.modo === "inteira"} onPress={() => setF({ ...f, modo: "inteira" })} testID="excluir-modo-inteira" /> : <P muted testID="excluir-inteira-bloqueada">Escala já iniciada: excluir inteira somente pelo Administrador.</P>}
          <Text style={[s.p, s.bold]}>Motivo (obrigatório)</Text>
          <View style={[s.row, { flexWrap: "wrap" }]}>{m.motivos.map((x: string) => <Chip key={x} label={x} active={f.motivo === x} onPress={() => setF({ ...f, motivo: x })} testID={`excluir-motivo-${x}`} />)}</View>
          {f.motivo === "Outro" && <Input label="Descreva o motivo" value={f.outro} onChange={(v) => setF({ ...f, outro: v })} testID="excluir-motivo-outro" />}
          <Input label="Digite EXCLUIR para confirmar" value={f.palavra} onChange={(v) => setF({ ...f, palavra: v })} autoCapitalize="characters" testID="excluir-palavra" />
        </View>)}
      <View style={s.row}>
        <Btn style={s.flex} variant="ghost" label="Cancelar" onPress={onClose} testID="excluir-cancelar" />
        <Btn style={s.flex} label="Excluir" onPress={go} disabled={!ok || busy} loading={busy} testID="excluir-confirmar" />
      </View>
    </Sheet>
  );
}

export function Lixeira({ onClose, onRestaurada }: { onClose: () => void; onRestaurada?: () => void }) {
  const { can } = useAuth();
  const [items, setItems] = useState<any[] | null>(null);
  const [dias, setDias] = useState("");
  const load = () => api.get("/escalas-lixeira").then(setItems).catch((e) => erroEscala(e));
  useEffect(() => { load(); api.get("/escala/config").then((c: any) => setDias(String(c.lixeira_dias ?? 30))).catch(() => {}); }, []);
  const restaurar = async (t: any) => { try { const d = await api.post(`/escalas-lixeira/${t.id}/restaurar`, {}); toast.success(`Restaurada como rascunho: ${d.nome}`); load(); onRestaurada?.(); } catch (e) { erroEscala(e); } };
  const definitivo = async (t: any) => { if (!(await confirm("Excluir definitivamente", `"${t.nome}" não poderá ser restaurada.`))) return; try { await api.del(`/escalas-lixeira/${t.id}`); toast.success("Excluída definitivamente"); load(); } catch (e) { erroEscala(e); } };
  const salvarDias = async () => { try { await api.put("/escala/config", { lixeira_dias: Math.max(1, Number(dias) || 30) }); toast.success("Prazo da lixeira salvo"); } catch (e) { erroEscala(e); } };
  return (
    <Sheet visible onClose={onClose} title="Lixeira de escalas" testID="escala-lixeira">
      {can("escala.excluir_total") && <View style={s.row}><Input style={s.flex} label="Excluir definitivamente após (dias)" keyboardType="number-pad" value={dias} onChange={setDias} testID="lixeira-dias" /><Btn small variant="outline" label="Salvar" onPress={salvarDias} testID="lixeira-dias-salvar" /></View>}
      {!items ? <Loading /> : items.map((t) => (
        <View key={t.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8, gap: 3 }} testID={`lixeira-item-${t.id}`}>
          <Text style={[s.p, s.bold]}>{t.nome}</Text>
          <P>{t.locais.join(", ")} · {br(t.inicio)} a {br(t.fim)} · {t.modo === "futuros" ? "dias futuros" : "escala inteira"} · {t.n_plantoes} plantão(ões)</P>
          <P muted>Antes: {t.situacao_antes === "publicada" ? "Publicada" : "Rascunho"} · por {t.por} em {fmtDateTime(t.em)}{t.motivo ? ` · ${t.motivo}` : ""} · expira {fmtDateTime(t.expira_em)}</P>
          <View style={s.row}>
            {can("escala.restaurar") && <Btn small variant="outline" label="Restaurar" onPress={() => restaurar(t)} testID={`lixeira-restaurar-${t.id}`} />}
            {can("escala.excluir_total") && <Btn small variant="ghost" label="Excluir definitivamente" onPress={() => definitivo(t)} testID={`lixeira-definitivo-${t.id}`} />}
          </View>
        </View>))}
      {items && !items.length && <P muted testID="lixeira-vazia">Lixeira vazia.</P>}
    </Sheet>
  );
}
