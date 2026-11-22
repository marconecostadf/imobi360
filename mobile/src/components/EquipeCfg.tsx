import { comMarca } from "@/src/marca";
import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, Text, View } from "react-native";
import { ArrowDown, ArrowUp, Cake, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Card, H, Input, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** Espelha frontend/src/components/OrigensCfg.jsx e AniversariosCfg.jsx. */
export function useOrigens(atual?: string) {
  const [l, setL] = useState<string[]>([]);
  useEffect(() => { api.get("/origens?ativas=true").then((r: any) => setL(r.map((o: any) => o.descricao))).catch(() => {}); }, []);
  return atual && !l.includes(atual) ? [...l, atual] : l;
}

export function OrigensCfg() {
  const [l, setL] = useState<any[]>([]);
  const [nova, setNova] = useState("");
  const load = useCallback(() => api.get("/origens").then(setL).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<any>, ok?: string) => { try { await f(); if (ok) toast.success(ok); load(); } catch (e) { toast.error(errMsg(e)); } };
  const mover = (i: number, d: number) => { const n = [...l]; const [x] = n.splice(i, 1); n.splice(i + d, 0, x); setL(n); run(() => api.put("/origens-ordem", { ids: n.map((o) => o.id) }), "Ordem salva"); };
  return (
    <Card testID="origens-cfg">
      <H>Origens do Lead</H>
      <Text style={[s.p, s.muted]}>Inativa some para novos leads e continua nos antigos. Origem já usada não pode ser excluída — só inativada.</Text>
      <Input label="Nova origem" value={nova} onChange={setNova} testID="origem-nova-input" />
      <Btn label="+ Nova origem" disabled={!nova.trim()} onPress={() => run(() => api.post("/origens", { descricao: nova }), "Origem criada").then(() => setNova(""))} testID="origem-nova-btn" />
      {l.map((o, i) => (
        <View key={o.id} style={{ borderWidth: 1, borderColor: C.divider, borderRadius: 10, padding: 8, gap: 6, opacity: o.ativa ? 1 : 0.6 }} testID={`origem-${o.id}`}>
          <Input label={`${o.usos || 0} lead(s)`} value={o.descricao} onChange={(v) => setL(l.map((x) => (x.id === o.id ? { ...x, descricao: v } : x)))} onBlur={() => run(() => api.put(`/origens/${o.id}`, { descricao: o.descricao, ativa: o.ativa }), "Origem atualizada")} testID={`origem-desc-${o.id}`} />
          <View style={[s.row, { flexWrap: "wrap", alignItems: "center" }]}>
            <Toggle label={o.ativa ? "Ativa" : "Inativa"} value={o.ativa} onChange={(v: boolean) => run(() => api.put(`/origens/${o.id}`, { descricao: o.descricao, ativa: v }), v ? "Origem ativada" : "Origem inativada")} testID={`origem-ativa-${o.id}`} />
            {i > 0 && <Pressable onPress={() => mover(i, -1)} testID={`origem-subir-${o.id}`}><ArrowUp size={18} color={C.onSurface} /></Pressable>}
            {i < l.length - 1 && <Pressable onPress={() => mover(i, 1)} testID={`origem-descer-${o.id}`}><ArrowDown size={18} color={C.onSurface} /></Pressable>}
            {!o.usos && <Pressable onPress={() => run(() => api.del(`/origens/${o.id}`), "Origem excluída")} testID={`origem-excluir-${o.id}`}><Trash2 size={18} color={C.error} /></Pressable>}
          </View>
        </View>
      ))}
    </Card>
  );
}

export function AniversariantesCard() {
  const { user } = useAuth();
  const [d, setD] = useState<any>(null);
  const ok = ["GERENTE", "DIRETOR", "ADMIN"].includes(user?.role || "");
  useEffect(() => { if (ok) api.get("/aniversarios").then(setD).catch(() => {}); }, [ok]);
  if (!ok || !d || (!d.hoje.length && !d.proximos.length)) return null;
  return (
    <Card testID="aniversariantes-card">
      <View style={[s.row, { alignItems: "center" }]}><Cake size={18} color="#DB2777" /><H>Aniversariantes</H></View>
      {d.hoje.map((a: any) => (
        <View key={a.id} style={{ backgroundColor: "#FDF2F8", borderRadius: 10, padding: 10, gap: 6 }} testID={`aniv-hoje-${a.id}`}>
          <Text style={s.bold}>Hoje: {a.nome} <Text style={[s.p, s.muted]}>({a.cargo} – equipe {a.equipe})</Text></Text>
          {!!a.whatsapp_url && <Btn small variant="whatsapp" label="Enviar parabéns pelo WhatsApp" onPress={() => Linking.openURL(a.whatsapp_url)} testID={`aniv-parabens-${a.id}`} />}
        </View>
      ))}
      {d.proximos.map((a: any) => <Text key={a.id} style={s.p} testID={`aniv-prox-${a.id}`}>{a.dia} · {a.nome} ({a.cargo} – equipe {a.equipe})</Text>)}
    </Card>
  );
}

export function AniversariosCfg() {
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/config/aniversarios").then(setC).catch((e) => toast.error(errMsg(e))); }, []);
  if (!c) return null;
  const save = async () => { try { const { sem_data, ...b } = c; await api.put("/config/aniversarios", b); toast.success("Aniversários da equipe salvos"); } catch (e) { toast.error(errMsg(e)); } };
  const canal = (k: string, l: string) => <Toggle label={l} value={!!c.canais[k]} onChange={(v: boolean) => setC({ ...c, canais: { ...c.canais, [k]: v } })} testID={`aniv-canal-${k}`} />;
  return (
    <Card testID="aniversarios-cfg">
      <H>Aniversários da equipe</H>
      <Toggle label="Aviso diário aos Gerentes, Diretores e Administrador" value={c.ativo} onChange={(v: boolean) => setC({ ...c, ativo: v })} testID="aniv-ativo" />
      <Input label="Horário (Brasília, HH:MM)" value={c.horario} onChange={(v) => setC({ ...c, horario: v })} testID="aniv-horario" />
      {canal("push", "Push + sino")}{canal("email", "E-mail")}{canal("whatsapp", "Botão de WhatsApp")}
      <Input label="Modelo do aviso ([Nome], [cargo], [equipe])" value={c.modelo_aviso} onChange={(v) => setC({ ...c, modelo_aviso: v })} multiline testID="aniv-modelo-aviso" />
      <Input label="Mensagem de parabéns" value={c.modelo_parabens} onChange={(v) => setC({ ...c, modelo_parabens: v })} multiline testID="aniv-modelo-parabens" />
      <Toggle label={comMarca("Parabéns automático ao aniversariante em nome da LUH Imóveis")} value={!!c.parabens_automatico} onChange={(v: boolean) => setC({ ...c, parabens_automatico: v })} testID="aniv-auto" />
      <Btn label="Salvar" onPress={save} testID="aniv-salvar" />
      <Text style={[s.p, s.muted]} testID="aniv-sem-data">Sem data de nascimento ({c.sem_data.length}): {c.sem_data.map((u: any) => u.nome).join(" · ") || "nenhum"}</Text>
    </Card>
  );
}
