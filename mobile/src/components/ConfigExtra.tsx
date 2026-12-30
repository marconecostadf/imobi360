import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, Chip, H, Input, Label, Loading, P, Select, TimeInput, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Abas de Configurações espelhadas de frontend/src/pages/Configuracoes.jsx (Estrutura, Mensagens, Leads e timer).
const num = (v: any) => (v === "" || v == null ? "" : String(v));

export function Estrutura() {
  const { meta, refresh } = useAuth();
  const [e, setE] = useState<any>(null);
  const [prods, setProds] = useState<any[]>([]);
  const [afet, setAfet] = useState<any[] | null>(null);
  useEffect(() => { api.get("/config/estrutura").then(setE).catch(() => {}); api.get("/produtos").then(setProds).catch(() => {}); }, []);
  if (!e) return <Loading />;
  const sv = (k: string) => (v: any) => setE({ ...e, [k]: v });
  const com = (pid: string, nivel: string, v: string) => setE({ ...e, comissoes_nivel: { ...e.comissoes_nivel, [pid]: { ...(e.comissoes_nivel[pid] || {}), [nivel]: v === "" ? "" : Number(v.replace(",", ".")) } } });
  const niveis = [["corretor", "Corretor", true], ["supervisor", "Supervisor", e.usa_supervisor], ["gerente", "Gerente", e.usa_gerente], ["imobiliaria", "Imobiliária", true]].filter((n) => n[2]) as [string, string, boolean][];
  const save = async () => {
    try { await api.put("/config/estrutura", e); setAfet(null); toast.success("Estrutura salva"); refresh?.(); }
    catch (err: any) { if (err?.status === 409 && err?.detail?.usuarios) setAfet(err.detail.usuarios); else toast.error(errMsg(err)); }
  };
  return (
    <View style={{ gap: 16 }} testID="estrutura-config">
      <Card>
        <H>Níveis usados pela imobiliária</H>
        {[["usa_gerente", "Gerente"], ["usa_supervisor", "Supervisor"], ["usa_sdr", "SDR"]].map(([k, l]) => <Toggle key={k} label={`${l} ${e[k] ? "usa" : "não usa"}`} value={!!e[k]} onChange={sv(k)} testID={`estrutura-${k}`} />)}
        <P muted>Corretor sempre ativo. Aprovações e notificações sobem para o próximo nível existente; sem SDR, roleta e solicitações de simulação ficam com o nível superior.</P>
        <Input label="Validade da senha provisória (horas)" keyboardType="number-pad" value={num(e.senha_provisoria_h)} onChange={(v) => sv("senha_provisoria_h")(Number(v))} testID="estrutura-senha-h" />
      </Card>
      <Card>
        <H>Comissões por nível e produto (%)</H>
        <Toggle label="Parte de nível desativado volta para a imobiliária" value={!!e.nivel_off_volta_imobiliaria} onChange={sv("nivel_off_volta_imobiliaria")} testID="estrutura-volta-imobiliaria" />
        {prods.map((p) => (
          <View key={p.id} style={st.prod}>
            <Text style={st.prodN}>{p.nome}</Text>
            <View style={s.grid2}>{niveis.map(([k, l]) => <Input key={k} style={s.half} label={l} keyboardType="decimal-pad" value={num(e.comissoes_nivel[p.id]?.[k])} onChange={(v) => com(p.id, k, v)} testID={`comissao-${p.id}-${k}`} />)}</View>
          </View>
        ))}
      </Card>
      {afet && <Banner testID="estrutura-afetados"><Text style={[s.p, s.bold]}>Reatribua estes vínculos em Usuários antes de salvar:</Text>{afet.map((u) => <Text key={u.id} style={s.p}>{u.name} ({meta?.role_label?.[u.role]}) — {u.motivo}</Text>)}</Banner>}
      <Btn label="Salvar estrutura" onPress={save} testID="estrutura-save-btn" />
    </View>
  );
}

export function Mensagens() {
  const [m, setM] = useState<any>(null);
  useEffect(() => { api.get("/config/mensagens").then(setM).catch(() => {}); }, []);
  if (!m) return <Loading />;
  const save = async () => { try { await api.put("/config/mensagens", m); toast.success("Mensagens salvas"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="mensagens-config">
      <H>Envio de acesso por WhatsApp</H>
      <P muted>Variáveis: {"{NOME} {LINK_DO_SISTEMA} {EMAIL} {SENHA_PROVISORIA}"}</P>
      <Input multiline value={m.acesso_whatsapp} onChange={(v) => setM({ ...m, acesso_whatsapp: v })} testID="msg-acesso-textarea" />
      <H>Envio de simulação por WhatsApp</H>
      <P muted>Variáveis: {"{NOME_CLIENTE} {NOME_CORRETOR} {QUADRA} {LOTE} {LOTEAMENTO} {LINK_DO_ORCAMENTO} {TELEFONE_CORRETOR} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO}"}</P>
      <Input multiline value={m.orcamento_whatsapp} onChange={(v) => setM({ ...m, orcamento_whatsapp: v })} testID="msg-orcamento-textarea" />
      <Btn label="Salvar mensagens" onPress={save} testID="msg-save-btn" />
    </Card>
  );
}

const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
export function LeadsCfg() {
  const [c, setC] = useState<any>(null);
  const [prods, setProds] = useState<any[]>([]);
  const [rols, setRols] = useState<any[]>([]);
  useEffect(() => { api.get("/config/leads").then(setC).catch(() => {}); api.get("/produtos").then(setProds).catch(() => {}); api.get("/roletas").then(setRols).catch(() => {}); }, []);
  if (!c) return <Loading />;
  const sv = (k: string) => (v: any) => setC({ ...c, [k]: v });
  const h = (k: string) => (v: any) => setC({ ...c, horario: { ...c.horario, [k]: v } });
  const map = (k: string, id: string, v: string) => setC({ ...c, [k]: { ...c[k], [id]: v.replace(/\D/g, "") } });
  const save = async () => { try { await api.put("/config/leads", c); toast.success("Configurações de leads salvas"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <View style={{ gap: 16 }} testID="leads-config">
      <Card>
        <Toggle label="Criar lead a partir do WhatsApp com IA" value={!!c.ia_whatsapp_ativo} onChange={sv("ia_whatsapp_ativo")} testID="cfg-ia-whatsapp" />
        <Toggle label="Aplicar o timer de atendimento ao lead próprio do corretor (padrão: não aplicar; o criado pela IA sempre tem timer)" value={!!c.timer_lead_proprio} onChange={sv("timer_lead_proprio")} testID="cfg-timer-lead-proprio" />
        <View style={s.grid2}>
          <Input style={s.half} label="Timer padrão (minutos)" keyboardType="number-pad" value={num(c.timer_min_padrao)} onChange={(v) => sv("timer_min_padrao")(Number(v.replace(/\D/g, "")))} testID="cfg-timer-padrao" />
          <Input style={s.half} label="Aviso quando faltar (%)" keyboardType="number-pad" value={num(c.aviso_pct)} onChange={(v) => sv("aviso_pct")(Number(v.replace(/\D/g, "")))} testID="cfg-aviso-pct" />
        </View>
        <Toggle label="Horário noturno (lead atribuído à noite começa a contar no fim da janela)" value={c.noturno?.ativo !== false} onChange={(v) => sv("noturno")({ ...(c.noturno || {}), ativo: v })} testID="cfg-noturno-ativo" />
        <View style={s.grid2}>
          <TimeInput style={s.half} label="Noturno das" value={c.noturno?.inicio || "18:00"} onChange={(v) => sv("noturno")({ ...(c.noturno || {}), inicio: v })} testID="cfg-noturno-inicio" />
          <TimeInput style={s.half} label="Até" value={c.noturno?.fim || "09:00"} onChange={(v) => sv("noturno")({ ...(c.noturno || {}), fim: v })} testID="cfg-noturno-fim" />
        </View>
        <Select label="Contagem" value={c.timer_modo} onChange={sv("timer_modo")} allowEmpty={false} options={[{ value: "corrido", label: "Tempo corrido" }, { value: "horario", label: "Só no horário de atendimento" }]} testID="cfg-timer-modo" />
        {c.timer_modo === "horario" && <>
          <Label>Horário de atendimento (leads da roleta usam o horário da roleta)</Label>
          <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={c.horario.dias.includes(i)} onPress={() => h("dias")(c.horario.dias.includes(i) ? c.horario.dias.filter((x: number) => x !== i) : [...c.horario.dias, i])} testID={`cfg-horario-dia-${i}`} />)}</View>
          <View style={s.grid2}>
            <TimeInput style={s.half} label="Das" value={c.horario.hora_ini} onChange={h("hora_ini")} testID="cfg-horario-ini" />
            <TimeInput style={s.half} label="Às" value={c.horario.hora_fim} onChange={h("hora_fim")} testID="cfg-horario-fim" />
          </View>
        </>}
      </Card>
      <Card>
        <H>Timer por produto</H>
        <P muted>Minutos; vazio = padrão.</P>
        {prods.map((p) => <View key={p.id} style={st.line}><Text style={[s.p, s.flex]}>{p.nome}</Text><Input style={st.min} keyboardType="number-pad" value={num(c.timer_por_produto[p.id])} onChange={(v) => map("timer_por_produto", p.id, v)} testID={`cfg-timer-produto-${p.id}`} /></View>)}
      </Card>
      {rols.length > 0 && (
        <Card>
          <H>Timer por roleta</H>
          <P muted>Minutos; tem prioridade sobre o produto.</P>
          {rols.map((r) => <View key={r.id} style={st.line}><Text style={[s.p, s.flex]}>{r.nome}</Text><Input style={st.min} keyboardType="number-pad" value={num(c.timer_por_roleta[r.id])} onChange={(v) => map("timer_por_roleta", r.id, v)} testID={`cfg-timer-roleta-${r.id}`} /></View>)}
        </Card>
      )}
      <Card>
        <H>Aviso de simulação aberta</H>
        <Input label="Novo push de reabertura após (h)" keyboardType="number-pad" value={num(c.orc_reabertura_h)} onChange={(v) => sv("orc_reabertura_h")(Number(v.replace(/\D/g, "")))} testID="cfg-orc-reabertura" />
        <Input label="Lembrete se o cliente não abrir o link em (horas, padrão 24)" keyboardType="number-pad" value={num(c.orc_nao_aberto_h)} onChange={(v) => sv("orc_nao_aberto_h")(Number(v.replace(/\D/g, "")))} testID="cfg-orc-nao-aberto" />
      </Card>
      <Btn label="Salvar" onPress={save} testID="cfg-leads-save" />
    </View>
  );
}

const st = StyleSheet.create({
  prod: { gap: 6, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 10 },
  prodN: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  line: { flexDirection: "row", alignItems: "center", gap: 10, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6 },
  min: { width: 96 },
});
