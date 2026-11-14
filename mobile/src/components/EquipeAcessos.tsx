import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { MessageCircle, Send } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useLoad } from "@/src/hooks";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Banner, Btn, Chip, Chips, Empty, Loading, P, Sheet, confirm, s } from "@/src/ui";
import { abrirUrl } from "@/src/components/AutoLinkBtn";
import { toast } from "@/src/toast";

const STATUS = ["Não enviado", "Enviado", "Enviado – senha vencida", "Primeiro acesso feito", "Cadastro completo", "Aprovado"];
const PENDENTE = (st: string) => ["Não enviado", "Enviado", "Enviado – senha vencida"].includes(st);

/** Minha Equipe › Acessos: status do primeiro acesso, envio individual/em lote e lista de WhatsApp (GET /equipe/acessos, POST /equipe/enviar-acesso). */
export function EquipeAcessos() {
  const [f, setF] = useState("");
  const [busy, setBusy] = useState("");
  const [res, setRes] = useState<any[] | null>(null);
  const [items, load] = useLoad(() => api.get("/equipe/acessos"), []);
  const enviar = async (body: any, key: string) => {
    setBusy(key);
    try { const r = await api.post("/equipe/enviar-acesso", body); setRes(r); load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  const lote = async () => {
    const n = (items || []).filter((u: any) => PENDENTE(u.status_acesso)).length;
    if (await confirm("Enviar acesso em lote", `Gerar nova senha provisória (48h) e enviar acesso e passo a passo para ${n} corretor(es) que ainda não fizeram o primeiro acesso?`)) enviar({ todos_pendentes: true }, "lote");
  };
  if (!items) return <Loading />;
  const shown = items.filter((u: any) => !f || u.status_acesso === f);
  return (
    <View style={{ gap: 12 }} testID="equipe-acessos">
      <Btn label="Enviar para todos os que ainda não fizeram o primeiro acesso" icon={<Send size={16} color={C.onBrandPrimary} />} onPress={lote} loading={busy === "lote"} testID="acessos-enviar-lote" />
      <Chips>{[["", "Todos"], ...STATUS.map((x) => [x, x])].map(([k, l]) => <Chip key={k || "todos"} label={`${l} · ${k ? items.filter((u: any) => u.status_acesso === k).length : items.length}`} active={f === k} onPress={() => setF(k)} testID={`acessos-filtro-${k || "todos"}`} />)}</Chips>
      {!shown.length ? <Empty>Ninguém neste status.</Empty> : shown.map((u: any) => {
        const pend = PENDENTE(u.status_acesso);
        return (
          <View key={u.id} style={st.row} testID={`acesso-${u.id}`}>
            <View style={s.between}><Text style={st.nome} numberOfLines={1}>{u.name}</Text><Text style={[st.st, pend && { color: C.warning }]} testID={`acesso-status-${u.id}`}>{u.status_acesso}</Text></View>
            <Text style={st.small}>{u.email}{u.ultimo_envio ? ` · último envio ${fmtDateTime(u.ultimo_envio.data)} por ${u.ultimo_envio.por} (${(u.ultimo_envio.canais || []).join(", ") || "sem canal"})` : " · nunca enviado"}</Text>
            {pend ? <Btn small label="Enviar acesso e passo a passo" onPress={() => enviar({ user_ids: [u.id] }, u.id)} loading={busy === u.id} testID={`acesso-enviar-${u.id}`} />
              : <View style={s.row}>
                <Btn small style={s.flex} variant="ghost" label="Acesso já ativo" disabled testID={`acesso-ativo-${u.id}`} />
                <Btn small style={s.flex} variant="outline" label="Reenviar passo a passo" onPress={() => enviar({ user_ids: [u.id], so_passo: true }, u.id)} loading={busy === u.id} testID={`acesso-passo-${u.id}`} />
              </View>}
          </View>
        );
      })}
      <Sheet visible={!!res} onClose={() => setRes(null)} title="Envio de acessos" testID="acessos-resultado">
        <P muted>Toque em cada corretor para abrir a conversa no WhatsApp com a mensagem pronta.</P>
        {(res || []).map((r) => (
          <View key={r.id} style={st.row} testID={`acesso-res-${r.id}`}>
            <Text style={st.nome}>{r.nome}</Text>
            <Text style={st.small}>{r.erro || `${r.com_senha ? "Nova senha provisória (48h)" : "Só o passo a passo"} · e-mail ${r.email_ok ? "enviado" : "não enviado"} · ${r.status}`}</Text>
            {r.whatsapp_url ? <Btn small variant="whatsapp" label="Abrir WhatsApp" icon={<MessageCircle size={14} color="#FFFFFF" />} onPress={() => abrirUrl(r.whatsapp_url)} testID={`acesso-res-wa-${r.id}`} />
              : <Banner testID={`acesso-res-semtel-${r.id}`}>Sem telefone cadastrado.</Banner>}
          </View>
        ))}
      </Sheet>
    </View>
  );
}

const st = StyleSheet.create({
  row: { gap: 6, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 12 },
  nome: { flex: 1, fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  st: { fontFamily: F.bodyBold, fontSize: 11, color: C.success },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
