import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg, openFile, shareFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { ImprimirBtn } from "@/src/components/Impressao";
import { toast } from "@/src/toast";
import { C } from "@/src/theme";
import { Btn, Card, H, Input, P, Sheet, s } from "@/src/ui";

const TIPOS: [string, string][] = [["precontrato", "Pré-contrato"], ["intermediacao", "Contrato de intermediação"], ["ambos", "Pré-contrato + contrato de intermediação"]];

// Pré-contrato Botânico (frente/verso) e Contrato de Corretagem (001/002) — espelho de frontend/src/components/PreContrato.jsx
export function PreContrato({ p }: { p: any }) {
  const { can } = useAuth();
  const [d, setD] = useState<any>(null);
  const [conf, setConf] = useState<string | null>(null);
  const [exc, setExc] = useState(false);
  const [f, setF] = useState({ corretor: "", motivo: "" });
  const load = () => api.get(`/propostas/${p.id}/divisao`).then(setD).catch(() => {});
  useEffect(() => { load(); }, [p.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const bot = p.loteamento?.motor === "botanico";
  const path = (t: string) => `/propostas/${p.id}/precontrato?tipo=${t}&forcar=true`;
  const abrir = (t: string, share = false) => (share ? shareFile(path(t), `${t}_${p.numero}.pdf`) : openFile(path(t))).catch((e) => toast.error(errMsg(e)));
  const pedir = (t: string) => (d?.faltando?.length ? setConf(t) : abrir(t));
  const salvar = async () => { try { await api.put(`/propostas/${p.id}/divisao`, { corretor: Number(f.corretor.replace(",", ".")), motivo: f.motivo }); toast.success("Divisão ajustada"); setExc(false); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="precontrato-card">
      <H>{bot ? "Pré-contrato e contrato de intermediação" : "Contrato de intermediação"}</H>
      {d?.faltando?.length > 0 && <Text style={[s.p, { color: C.warning }]} testID="precontrato-faltando">Dados faltando no documento: {d.faltando.join(", ")}</Text>}
      {TIPOS.filter(([t]) => bot || t === "intermediacao").map(([t, l]) => <Btn key={t} small variant="outline" label={l} onPress={() => pedir(t)} testID={`precontrato-${t}`} />)}
      <ImprimirBtn path={path(bot ? "ambos" : "intermediacao")} testID="precontrato-imprimir" small label={bot ? "Imprimir pré-contrato + contrato" : "Imprimir contrato de intermediação"} nomePdf={`${bot ? "Pre-contrato" : "Contrato de intermediacao"} ${p.numero}.pdf`} />
      {d && <P testID="precontrato-divisao">Intermediação {d.total}: Imobiliária {d.imobiliaria} · Corretor {d.corretor}{d.excecao ? ` (ajustada: ${d.excecao.motivo})` : ""}</P>}
      {d && can("propostas.decidir") && <Btn small variant="ghost" label="Ajustar divisão nesta proposta" onPress={() => setExc(true)} testID="precontrato-divisao-ajustar" />}
      <Sheet visible={!!conf} onClose={() => setConf(null)} title="Dados faltando no documento" testID="precontrato-faltando-dialog">
        <P>{d?.faltando?.join(", ")}</P><P muted>Esses campos sairão com "-".</P>
        <Btn label="Gerar assim mesmo" onPress={() => { const t = conf as string; setConf(null); abrir(t); }} testID="precontrato-gerar-assim" />
        <Btn variant="outline" label="Compartilhar PDF" onPress={() => { const t = conf as string; setConf(null); abrir(t, true); }} testID="precontrato-compartilhar" />
      </Sheet>
      <Sheet visible={exc} onClose={() => setExc(false)} title="Divisão da intermediação" testID="precontrato-divisao-dialog">
        <Input label="Valor do corretor (R$)" keyboardType="numeric" value={f.corretor} onChange={(v) => setF({ ...f, corretor: v })} testID="precontrato-divisao-corretor" />
        <Input label="Motivo" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testID="precontrato-divisao-motivo" />
        <P muted>A imobiliária fica com o restante (inclusive centavos).</P>
        <Btn label="Salvar" onPress={salvar} testID="precontrato-divisao-salvar" />
      </Sheet>
    </Card>
  );
}
