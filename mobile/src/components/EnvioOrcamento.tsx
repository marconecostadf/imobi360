import { useEffect, useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Eye, Link2, Mail, MessageCircle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { copy } from "@/src/hooks";
import { useAuth } from "@/src/auth";
import { fmtDateTime, maskPhone } from "@/src/format";
import { fillMsg, getMensagens, openUrl, waUrl } from "@/src/components/WhatsAcesso";
import { C, F } from "@/src/theme";
import { Btn, Card, Input, Label, P, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Espelha frontend/src/components/EnvioOrcamento.jsx: link rastreável único por envio.
export function LinksPainel() {
  const [p, setP] = useState<any>(null);
  useEffect(() => { api.get("/orc-links-painel").then(setP).catch(() => {}); }, []);
  if (!p || (!p.por_corretor?.length && !p.por_sdr?.length)) return null;
  const T = ({ t, rows, id }: { t: string; rows: any[]; id: string }) => (
    <Card testID={`links-painel-${id}`}>
      <Label>{t}</Label>
      {rows.map((r) => <View key={r.nome} style={s.between}><Text style={s.p}>{r.nome}</Text><Text style={[s.p, s.bold]}>{r.abertos}/{r.enviados} · {Number(r.taxa).toLocaleString("pt-BR")}%</Text></View>)}
      {!rows.length && <P muted>—</P>}
    </Card>
  );
  return <View style={{ gap: 12 }} testID="links-painel"><T t="Taxa de abertura por corretor" rows={p.por_corretor} id="corretor" /><T t="Taxa de abertura por SDR" rows={p.por_sdr} id="sdr" /></View>;
}

const BADGE: Record<string, [string, string, string]> = { aberto: ["#D1FAE5", "#065F46", "Aberto"], enviado: ["#E0F2FE", "#075985", "Enviado"], sem_abertura: ["#FEE2E2", "#991B1B", "Sem abertura"] };
export function EnvioBadge({ e, testID }: { e: any; testID?: string }) {
  if (!e) return <Text style={st.none} testID={testID}>Não enviado</Text>;
  const m = BADGE[e.status] || BADGE.enviado;
  return (
    <View style={[st.badge, { backgroundColor: m[0] }]} testID={testID}>
      <Eye size={11} color={m[1]} /><Text style={[st.badgeTxt, { color: m[1] }]}>{e.status === "aberto" ? `${m[2]} (${e.qtd}×)` : m[2]}</Text>
    </View>
  );
}

/** Cria link rastreável e abre o WhatsApp com a mensagem padrão da simulação. */
export async function enviarWhats(o: any, tel: string, user: any) {
  try {
    const d = await api.post(`/orcamentos/${o.id}/links`, { canal: "whatsapp", para: "cliente", destino: tel });
    const m = await getMensagens();
    // A simulação não traz o telefone do corretor: usa o do próprio usuário quando ele é o corretor; senão tira o trecho vazio.
    const fone = user?.id === o.corretor_id && user?.phone ? maskPhone(user.phone) : "";
    let modelo = fone ? m.orcamento_whatsapp : m.orcamento_whatsapp.replace(/\s*pelo\s*\{TELEFONE_CORRETOR\}/g, "");
    if (o.simulacao) modelo = modelo.replace(/do lote \{QUADRA\}\/\{LOTE\}/g, "da simulação por valor (sem lote definido)");
    openUrl(waUrl(tel, fillMsg(o.cliente_nome ? modelo : modelo.replace(/,?\s*\{NOME_CLIENTE\}/g, ""), { NOME_CLIENTE: (o.cliente_nome || "").split(" ")[0], NOME_CORRETOR: o.corretor_guerra || o.corretor_name, QUADRA: o.simulacao ? "-" : o.quadra, LOTE: o.simulacao ? "-" : o.lote, LOTEAMENTO: o.loteamento_nome, LINK_DO_ORCAMENTO: d.url, TELEFONE_CORRETOR: fone })));
    return true;
  } catch (e) { toast.error(errMsg(e)); return false; }
}

/** Lembrete "cliente não abriu": reenvio pelo WhatsApp num toque (mesmo telefone do último envio). */
export function ReenvioBanner({ o, forcar, onSent }: { o: any; forcar?: boolean; onSent?: () => void }) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const e = o.envio_status;
  if (o.status !== "valido" || o.vencido || !(e?.status === "sem_abertura" || (forcar && e && e.status !== "aberto"))) return null;
  const tel = o.reenvio_telefone;
  const go = async () => { setBusy(true); if (await enviarWhats(o, tel, user)) { toast.success("Novo link enviado pelo WhatsApp"); onSent?.(); } setBusy(false); };
  return (
    <View style={{ gap: 8, borderWidth: 1, borderColor: "#FECACA", backgroundColor: "#FEF2F2", borderRadius: 12, padding: 12 }} testID="orc-nao-aberto-banner">
      <Text style={[st.small, { color: "#7F1D1D" }]}><Text style={{ fontFamily: F.bodyBold }}>O cliente ainda não abriu esta simulação.</Text> Último envio em {fmtDateTime(e.enviado_em)}.{tel ? ` Reenviar para ${maskPhone(tel)}:` : " Informe o WhatsApp do cliente abaixo para reenviar."}</Text>
      {!!tel && <Btn variant="whatsapp" label="Reenviar pelo WhatsApp" icon={<MessageCircle size={16} color="#FFFFFF" />} loading={busy} onPress={go} testID="orc-reenviar-whats-btn" />}
    </View>
  );
}

export function EnvioOrcamento({ o }: { o: any }) {
  const { user } = useAuth();
  const [links, setLinks] = useState<any[]>([]);
  const [email, setEmail] = useState(o.cliente_email || "");
  const [tel, setTel] = useState(o.cliente_whatsapp || "");
  const [busy, setBusy] = useState("");
  const [todos, setTodos] = useState(false);
  const load = () => api.get(`/orcamentos/${o.id}/links`).then(setLinks).catch(() => {});
  useEffect(() => { load(); }, [o.id]); // eslint-disable-line
  const criar = async (canal: string) => {
    setBusy(canal);
    if (canal === "whatsapp") { if (await enviarWhats(o, tel, user)) load(); setBusy(""); return; }
    try {
      const d = await api.post(`/orcamentos/${o.id}/links`, { canal, para: "cliente", destino: canal === "email" ? email : canal === "whatsapp" ? tel : "" });
      if (canal === "whatsapp") {
        const m = await getMensagens();
        // A simulação não traz o telefone do corretor: usa o do próprio usuário quando ele é o corretor; senão tira o trecho vazio.
        const fone = user?.id === o.corretor_id && user?.phone ? maskPhone(user.phone) : "";
        const modelo = fone ? m.orcamento_whatsapp : m.orcamento_whatsapp.replace(/\s*pelo\s*\{TELEFONE_CORRETOR\}/g, "");
        openUrl(waUrl(tel, fillMsg(o.cliente_nome ? modelo : modelo.replace(/,?\s*\{NOME_CLIENTE\}/g, ""), { NOME_CLIENTE: (o.cliente_nome || "").split(" ")[0], NOME_CORRETOR: o.corretor_guerra || o.corretor_name, QUADRA: o.simulacao ? "-" : o.quadra, LOTE: o.simulacao ? "-" : o.lote, LOTEAMENTO: o.simulacao ? `${o.loteamento_nome} (SIMULAÇÃO POR VALOR – sem lote definido)` : o.loteamento_nome, LINK_DO_ORCAMENTO: d.url, TELEFONE_CORRETOR: fone })));
      } else if (canal === "link") await copy(d.url, "Link copiado");
      else toast.success("Simulação enviada por e-mail");
      load();
    } catch (e) { toast.error(errMsg(e)); }
    setBusy("");
  };
  const bloqueado = o.status !== "valido" || o.validade < new Date().toISOString();
  const dia = new Date(Date.now() - 24 * 3600e3).toISOString();
  return (
    <Card testID="envio-orcamento">
      <Text style={st.sec}>Enviar ao cliente</Text>
      {bloqueado ? <P muted>Disponível para simulações válidas e dentro da validade.</P> : <>
        <PhoneInput label="WhatsApp do cliente" value={tel} onChange={setTel} testID="envio-whats-input"
          right={<Btn small variant="whatsapp" label="Enviar" icon={<MessageCircle size={15} color="#FFFFFF" />} onPress={() => criar("whatsapp")} loading={busy === "whatsapp"} disabled={tel.replace(/\D/g, "").length < 10} testID="envio-whats-btn" />} />
        <Input label="E-mail do cliente" value={email} onChange={setEmail} keyboardType="email-address" autoCapitalize="none" testID="envio-email-input"
          right={<Btn small variant="outline" label="Enviar" icon={<Mail size={15} color={C.onSurface} />} onPress={() => criar("email")} loading={busy === "email"} disabled={!email.includes("@")} testID="envio-email-btn" />} />
        <Btn variant="outline" label="Copiar link" icon={<Link2 size={16} color={C.onSurface} />} onPress={() => criar("link")} loading={busy === "link"} testID="envio-copiar-btn" />
      </>}
      {links.length > 0 && (
        <View style={st.links} testID="envio-links">
          {(todos ? links : links.slice(0, 1)).map((l) => (
            <View key={l.id} style={st.link} testID={`envio-link-${l.id}`}>
              <Text style={st.small}>{fmtDateTime(l.created_at)} · {l.canal}{l.destino ? ` (${l.destino})` : ""} · por {l.enviado_por_nome}</Text>
              {l.qtd ? <Text style={[st.small, st.open]}>Aberto {l.qtd}× · 1ª {fmtDateTime(l.primeira)} · última {fmtDateTime(l.ultima)}</Text>
                : <Text style={st.small}>{l.created_at < dia ? "Sem abertura" : "Enviado, ainda não aberto"}</Text>}
            </View>
          ))}
          {links.length > 1 && <Pressable onPress={() => setTodos(!todos)} style={st.link} testID="envio-links-todos"><Text style={[st.small, st.open, { color: C.brandPrimary }]}>{todos ? "Mostrar só o último envio" : `Ver todos os envios (${links.length})`}</Text></Pressable>}
        </View>
      )}
    </Card>
  );
}

const st = StyleSheet.create({
  none: { fontFamily: F.body, fontSize: 11, color: C.muted },
  badge: { flexDirection: "row", alignItems: "center", gap: 4, alignSelf: "flex-start", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  badgeTxt: { fontFamily: F.bodyBold, fontSize: 11 },
  links: { borderWidth: 1, borderColor: C.border, borderRadius: 12 },
  link: { gap: 2, paddingHorizontal: 12, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.divider },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  sec: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.8, textTransform: "uppercase", color: C.muted },
  open: { fontFamily: F.bodyBold, color: C.success },
});
