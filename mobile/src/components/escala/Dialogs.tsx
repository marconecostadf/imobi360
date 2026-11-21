import { useEffect, useState } from "react";
import { View } from "react-native";
import { api, errMsg } from "@/src/api";
import { descPl, opts, SOL_TIPOS } from "@/src/escala";
import { Btn, DateInput, Input, P, Select, Sheet } from "@/src/ui";
import { toast } from "@/src/toast";
import { erroEscala } from "@/src/components/escala/ErroEscala";

type DP = { p: any; onClose: () => void; onDone: () => void };

export function TrocaSheet({ p, tipo, onClose, onDone }: DP & { tipo: string }) {
  const [eleg, setEleg] = useState<any[] | null>(null);
  const [colega, setColega] = useState("");
  const [contra, setContra] = useState("");
  useEffect(() => { if (tipo !== "oferta") api.get(`/plantoes/${p.id}/elegiveis`).then(setEleg).catch(() => setEleg([])); }, [p.id, tipo]);
  const c = (eleg || []).find((x) => x.id === colega);
  const enviar = async () => {
    try { await api.post(`/plantoes/${p.id}/troca`, { tipo, colega_id: colega || null, plantao_colega_id: contra || null }); toast.success("Pedido enviado"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Sheet visible onClose={onClose} title={({ troca: "Trocar plantão", cessao: "Ceder plantão", oferta: "Oferecer a todos" } as any)[tipo]} testID="troca-dialog">
      <P muted>{descPl(p)}</P>
      {tipo === "oferta" ? <P>Todos os colegas elegíveis para este local e período serão avisados; o primeiro que aceitar fica com o plantão.</P> : (
        <View style={{ gap: 10 }}>
          {eleg && !eleg.length && <P testID="troca-sem-elegiveis">Nenhum colega elegível para este local/período.</P>}
          <Select label="Colega elegível" value={colega} onChange={(v) => { setColega(v); setContra(""); }} options={opts(eleg || [])} testID="troca-colega" />
          {tipo === "troca" && c && <Select label="Plantão do colega que você recebe" value={contra} onChange={setContra} options={c.plantoes.map((x: any) => ({ value: x.id, label: x.descricao }))} placeholder={c.plantoes.length ? "Selecione…" : "O colega não tem plantões futuros"} testID="troca-contra" />}
        </View>
      )}
      <Btn label="Enviar" onPress={enviar} disabled={tipo !== "oferta" && (!colega || (tipo === "troca" && !contra))} testID="troca-enviar" />
    </Sheet>
  );
}

export function AusenciaSheet({ p, onClose, onDone }: DP) {
  const [motivo, setMotivo] = useState("");
  const enviar = async () => {
    try { const r = await api.post(`/plantoes/${p.id}/ausencia`, { motivo }); toast.success(r.antecipado ? "Ausência registrada" : "Ausência registrada (aviso em cima da hora)"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Sheet visible onClose={onClose} title="Não poderei comparecer" testID="ausencia-dialog">
      <P muted>{descPl(p)}</P>
      <Input label="Motivo" multiline value={motivo} onChange={setMotivo} testID="ausencia-motivo" />
      <P muted>O plantão fica vago e o seu supervisor/gerente é avisado.</P>
      <Btn variant="danger" label="Confirmar ausência" onPress={enviar} disabled={!motivo.trim()} testID="ausencia-enviar" />
    </Sheet>
  );
}

export function SolicitarSheet({ p, onClose, onDone }: DP) {
  const [f, setF] = useState<any>({ tipo: p ? "mudar_dia" : "folga", data: p?.data || "", local_id: "", periodo_id: "", preferencia: "", motivo: "" });
  const [locais, setLocais] = useState<any[]>([]);
  useEffect(() => { api.get("/plantao-locais").then((r: any[]) => setLocais(r.filter((x) => x.ativo))).catch(() => {}); }, []);
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const lc = locais.find((x) => x.id === f.local_id);
  const tipos = Object.entries(SOL_TIPOS).filter(([k]) => p || !["mudar_dia", "mudar_local"].includes(k));
  const enviar = async () => {
    try { await api.post("/escala/solicitacoes", { ...f, plantao_id: p?.id || null, local_id: f.local_id || null, periodo_id: f.periodo_id || null, data: f.data || null }); toast.success("Solicitação enviada"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Sheet visible onClose={onClose} title="Solicitar alteração na escala" testID="solicitar-dialog">
      {p && <P muted>{descPl(p)}</P>}
      <Select label="Tipo" value={f.tipo} onChange={sv("tipo")} allowEmpty={false} options={tipos.map(([value, label]) => ({ value, label }))} testID="sol-tipo" />
      <DateInput label="Data desejada / da folga" value={f.data} onChange={sv("data")} testID="sol-data" />
      <Select label="Local (opcional)" value={f.local_id} onChange={(v) => setF((x: any) => ({ ...x, local_id: v, periodo_id: "" }))} options={opts(locais)} testID="sol-local" />
      {lc && <Select label="Período" value={f.periodo_id} onChange={sv("periodo_id")} options={lc.periodos.map((x: any) => ({ value: x.id, label: `${x.nome} ${x.inicio}–${x.fim}` }))} testID="sol-periodo" />}
      <Input label="Preferência" value={f.preferencia} onChange={sv("preferencia")} placeholder="Ex.: prefiro quinta à tarde" testID="sol-preferencia" />
      <Input label="Motivo / observação" multiline value={f.motivo} onChange={sv("motivo")} testID="sol-motivo" />
      <Btn label="Enviar solicitação" onPress={enviar} disabled={!f.motivo.trim()} testID="sol-enviar" />
    </Sheet>
  );
}
