import { useEffect, useRef, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { br } from "@/src/escala";
import { Banner, Btn, Input, Loading, P, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { erroEscala } from "@/src/components/escala/ErroEscala";

// Espelha frontend/src/components/escala/Vagas.jsx: motivo obrigatório da quebra de regra, preencher vaga, resumo da geração
const SUG = ["Falta de corretores disponíveis", "Pedido do corretor", "Cobertura de urgência", "Acordo com a equipe"];

export function useMotivo() {
  const [st, setSt] = useState<{ titulo: string } | null>(null);
  const [m, setM] = useState("");
  const res = useRef<((v: string | null) => void) | undefined>(undefined);
  const pedir = (titulo: string) => new Promise<string | null>((ok) => { res.current = ok; setM(""); setSt({ titulo }); });
  const fim = (v: string | null) => { setSt(null); res.current?.(v); };
  const node = st ? (
    <Sheet visible onClose={() => fim(null)} title="Motivo (obrigatório)" testID="motivo-sheet">
      <P>{st.titulo}</P>
      <View style={[s.row, { flexWrap: "wrap" }]}>{SUG.map((x) => <Btn key={x} small variant="ghost" label={x} onPress={() => setM(x)} testID={`motivo-sug-${x}`} />)}</View>
      <Input label="Motivo" value={m} onChange={setM} testID="motivo-input" />
      <View style={s.row}><Btn style={s.flex} variant="ghost" label="Cancelar" onPress={() => fim(null)} testID="motivo-cancelar" /><Btn style={s.flex} label="Confirmar" disabled={!m.trim()} onPress={() => fim(m.trim())} testID="motivo-confirmar" /></View>
    </Sheet>
  ) : null;
  return { node, pedir };
}

export function PreencherVaga({ pid, onClose, onDone }: { pid: string; onClose: () => void; onDone: () => void }) {
  const { user } = useAuth();
  const [c, setC] = useState<any>(null);
  const mot = useMotivo();
  const ger = ["GERENTE", "GERENTE_ADM", "ADMIN"].includes(user?.role);
  useEffect(() => { api.get(`/plantoes/${pid}/candidatos`).then(setC).catch((e) => { erroEscala(e); onClose(); }); }, [pid]);
  const escolher = async (u: any, quebra: boolean) => {
    let motivo: string | null = "";
    if (quebra) { motivo = await mot.pedir(`${u.name}: ${u.motivo}`); if (!motivo) return; }
    try { await api.put(`/plantoes/${pid}`, { corretor_id: u.id, confirmar: quebra, motivo }); toast.success(`${u.name} colocado na vaga`); onDone(); onClose(); } catch (e) { erroEscala(e); }
  };
  const manter = async () => { const m = await mot.pedir("Manter o plantão vago"); if (!m) return; try { await api.post(`/plantoes/${pid}/manter-vago`, { motivo: m }); toast.success("Vago (confirmado)"); onDone(); onClose(); } catch (e) { erroEscala(e); } };
  const Grupo = ({ t, l, quebra = false, bloq = false, id }: any) => (
    <View style={{ gap: 4 }} testID={`vaga-grupo-${id}`}>
      <Text style={[s.p, s.bold]}>{t} ({l.length})</Text>
      {l.map((u: any) => (
        <View key={u.id} style={s.between}>
          <View style={s.flex}><P>{u.name}</P>{!!u.motivo && <P muted>{u.motivo}</P>}</View>
          <Btn small variant={quebra ? "outline" : "primary"} label={bloq ? "Exceção" : "Escolher"} disabled={bloq && !ger} onPress={() => escolher(u, quebra)} testID={`vaga-escolher-${u.id}`} />
        </View>))}
      {!l.length && <P muted>—</P>}
    </View>
  );
  return (
    <Sheet visible onClose={onClose} title={c ? `Preencher vaga – ${br(c.plantao.data)} ${c.plantao.periodo_nome} – ${c.plantao.local_nome}` : "Preencher vaga"} testID="vaga-sheet">
      {!c ? <Loading /> : <>
        <Grupo t="Disponíveis" l={c.disponiveis} id="disponiveis" />
        <Grupo t="Disponíveis com quebra de regra" l={c.com_quebra} quebra id="quebra" />
        <Grupo t="Indisponíveis (só Gerente/Administrador, como exceção)" l={c.indisponiveis} quebra bloq id="indisponiveis" />
      </>}
      <View style={s.row}><Btn style={s.flex} variant="outline" label="MANTER VAGO" onPress={manter} testID="vaga-manter" /><Btn style={s.flex} variant="ghost" label="Fechar" onPress={onClose} testID="vaga-fechar" /></View>
      {mot.node}
    </Sheet>
  );
}

export function ResumoGeracao({ esc, onPreencher }: { esc: any; onPreencher: (pid: string) => void }) {
  const [ver, setVer] = useState(false);
  const qb = (esc.avisos || []).filter((a: any) => a.tipo === "regra_quebrada");
  const vg = (esc.avisos || []).filter((a: any) => a.tipo === "vaga_aberta");
  const vaga = (a: any) => (esc.plantoes || []).find((p: any) => p.data === a.data && p.local_id === a.local_id && p.periodo_id === a.periodo_id && !p.corretor_id && !p.vago_confirmado);
  return (
    <>
      {qb.length > 0 && <Banner tone="warning" testID="resumo-quebradas">
        <Btn small variant="ghost" label={`Escala gerada com ${qb.length} regra(s) quebrada(s) — ${ver ? "ocultar" : "ver lista"}`} onPress={() => setVer(!ver)} testID="resumo-quebradas-ver" />
        {ver && qb.map((a: any, i: number) => <P key={i} testID={`resumo-quebrada-${i}`}>{a.regra} · {a.onde} · {a.quem}. Motivo: {a.motivo}</P>)}
      </Banner>}
      {vg.length > 0 && <Banner tone="error" testID="resumo-vagas">
        <Text style={[s.p, s.bold]}>PLANTÕES VAGOS – PREENCHER MANUALMENTE</Text>
        {vg.map((a: any, i: number) => { const p = vaga(a); return (
          <View key={i} style={{ gap: 2 }} testID={`resumo-vaga-${i}`}>
            <P>{a.mensagem}</P>
            {p ? <Btn small label="PREENCHER" onPress={() => onPreencher(p.id)} testID={`resumo-vaga-preencher-${i}`} /> : <P muted>resolvida</P>}
          </View>); })}
      </Banner>}
    </>
  );
}
