import { useEffect, useState } from "react";
import { PhoneInput } from "@/components/PhoneField";
import { toast } from "sonner";
import { Copy, FileDown, MessageCircle, Mail, Link2, Eye } from "lucide-react";
import { api, errMsg, fmtDateTime, maskPhone, openBlob } from "@/lib/api";
import { msgSimulacao } from "@/components/EnviarSimulacao";
import { fillMsg, waUrl, getMensagens } from "@/components/WhatsAcesso";
import { Card } from "@/components/Kit";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function LinksPainel() {
  const [p, setP] = useState(null);
  useEffect(() => { api.get("/orc-links-painel").then((r) => setP(r.data)).catch(() => {}); }, []);
  if (!p || (!p.por_corretor.length && !p.por_sdr.length)) return null;
  const T = ({ t, rows, id }) => (
    <Card className="p-4" data-testid={`links-painel-${id}`}>
      <p className="mb-2 text-[11px] font-semibold uppercase text-muted-foreground">{t}</p>
      {rows.map((r) => <p key={r.nome} className="flex justify-between text-sm"><span>{r.nome}</span><b className="tabular">{r.abertos}/{r.enviados} · {r.taxa.toLocaleString("pt-BR")}%</b></p>)}
      {!rows.length && <p className="text-sm text-muted-foreground">—</p>}
    </Card>
  );
  return <div className="mb-6 grid gap-3 md:grid-cols-2" data-testid="links-painel"><T t="Taxa de abertura por corretor" rows={p.por_corretor} id="corretor" /><T t="Taxa de abertura por SDR" rows={p.por_sdr} id="sdr" /></div>;
}

export function EnvioBadge({ e, testid }) {
  if (!e) return <span className="text-xs text-muted-foreground" data-testid={testid}>Não enviado</span>;
  const m = { aberto: ["bg-emerald-100 text-emerald-800", `Aberto (${e.qtd}×)`], enviado: ["bg-sky-100 text-sky-800", "Enviado"], sem_abertura: ["bg-red-100 text-red-800", "Sem abertura"] }[e.status];
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${m[0]}`} data-testid={testid}><Eye className="h-3 w-3" />{m[1]}</span>;
}

/** Cria link rastreável e abre o WhatsApp com a mensagem padrão da simulação. */
export const msgOrcamento = (modelo, o, url, user) => {
  // Telefone do corretor: o do próprio usuário quando ele é o corretor; senão tira o trecho vazio. Simulação: sem "lote -/-".
  const fone = user?.id === o.corretor_id && user?.phone ? maskPhone(user.phone) : "";
  let m = fone ? modelo : modelo.replace(/\s*pelo\s*\{TELEFONE_CORRETOR\}/g, "");
  if (!o.cliente_nome) m = m.replace(/,?\s*\{NOME_CLIENTE\}/g, ""); // simulação sem cliente: "Olá!"
  if (o.simulacao) m = m.replace(/do lote \{QUADRA\}\/\{LOTE\}/g, "da simulação por valor (sem lote definido)");
  return fillMsg(m, { NOME_CLIENTE: (o.cliente_nome || "").split(" ")[0], NOME_CORRETOR: o.corretor_guerra || o.corretor_name, QUADRA: o.simulacao ? "-" : o.quadra, LOTE: o.simulacao ? "-" : o.lote, LOTEAMENTO: o.loteamento_nome, LINK_DO_ORCAMENTO: url, TELEFONE_CORRETOR: fone });
};

export async function enviarWhats(o, tel, user) {
  const win = window.open("about:blank", "_blank");
  try {
    const { data } = await api.post(`/orcamentos/${o.id}/links`, { canal: "whatsapp", para: "cliente", destino: tel });
    const m = await getMensagens();
    const txt = msgOrcamento(m.orcamento_whatsapp, o, data.url, user);
    if (win) win.location.href = waUrl(tel, txt); else window.open(waUrl(tel, txt), "_blank");
    return true;
  } catch (e) { win?.close(); toast.error(errMsg(e)); return false; }
}

/** Lembrete "cliente não abriu": reenvio pelo WhatsApp num toque (mesmo telefone do último envio). */
export function ReenvioBanner({ o, forcar, onSent }) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const e = o.envio_status;
  if (o.status !== "valido" || o.vencido || !(e?.status === "sem_abertura" || (forcar && e && e.status !== "aberto"))) return null;
  const tel = o.reenvio_telefone;
  const go = async () => { setBusy(true); if (await enviarWhats(o, tel, user)) { toast.success("Novo link enviado pelo WhatsApp"); onSent?.(); } setBusy(false); };
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-900" data-testid="orc-nao-aberto-banner">
      <span><b>O cliente ainda não abriu esta simulação.</b> Último envio em {fmtDateTime(e.enviado_em)}.{tel ? ` Reenviar para ${maskPhone(tel)}:` : " Informe o WhatsApp do cliente abaixo para reenviar."}</span>
      {tel && <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" disabled={busy} onClick={go} data-testid="orc-reenviar-whats-btn"><MessageCircle className="mr-1 h-4 w-4" />Reenviar pelo WhatsApp</Button>}
    </div>
  );
}

export default function EnvioOrcamento({ o }) {
  const { user } = useAuth();
  const [links, setLinks] = useState([]);
  const [email, setEmail] = useState(o.cliente_email || "");
  const [tel, setTel] = useState(o.cliente_whatsapp || "");
  const [todos, setTodos] = useState(false);
  const load = () => api.get(`/orcamentos/${o.id}/links`).then((r) => setLinks(r.data)).catch(() => {});
  useEffect(() => { load(); }, [o.id]); // eslint-disable-line
  const criar = async (canal) => {
    if (canal === "whatsapp") { if (await enviarWhats(o, tel, user)) load(); return; }
    if (canal === "email" && !window.confirm(`Enviar a simulação por e-mail para ${email.trim()}?`)) return;
    try {
      const { data } = await api.post(`/orcamentos/${o.id}/links`, { canal, para: "cliente", destino: canal === "email" ? email : "" });
      if (canal === "link") {
        await navigator.clipboard?.writeText(data.url).catch(() => {});
        toast.success("Link copiado");
      } else toast.success("Simulação enviada por e-mail");
      load();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const copiarResumo = async () => {
    const txt = (o.cenarios || []).map((c, i) => msgSimulacao({ r: c.resultado, p: c.resultado?.planos?.find((x) => x.id === c.plano_id) || c.resultado?.planos?.[0], produto: o.loteamento_nome,
      local: o.simulacao ? "" : `${o.organizacao || "Quadra"} ${o.quadra} · Lote ${o.lote}`, nome: i ? "" : o.cliente_nome, corretor: o.corretor_guerra || o.corretor_name || "" })).filter(Boolean).join("\n\n———\n\n");
    try { await navigator.clipboard.writeText(txt); toast.success("Resumo copiado"); } catch { toast.error("Não foi possível copiar"); }
  };
  const bloqueado = o.status !== "valido" || o.validade < new Date().toISOString();
  return (
    <Card className="mb-6 space-y-3 p-4" data-testid="envio-orcamento">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Enviar ao cliente</h3>
      {bloqueado ? <p className="text-sm text-muted-foreground">Disponível para simulações válidas e dentro da validade.</p> : (
        <div className="flex flex-wrap items-end gap-2">
          <PhoneInput className="w-80" placeholder="WhatsApp do cliente" value={tel} onChange={setTel} testid="envio-whats-input" />
          <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => criar("whatsapp")} disabled={tel.replace(/\D/g, "").length < 10} data-testid="envio-whats-btn"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</Button>
          <Input className="w-56" type="email" placeholder="E-mail do cliente" value={email} onChange={(e) => setEmail(e.target.value)} data-testid="envio-email-input" />
          <Button size="sm" variant="outline" onClick={() => criar("email")} disabled={!email.includes("@")} data-testid="envio-email-btn"><Mail className="mr-1 h-4 w-4" />E-mail</Button>
          <Button size="sm" variant="outline" onClick={() => criar("link")} data-testid="envio-copiar-btn"><Link2 className="mr-1 h-4 w-4" />Copiar link</Button>
          <Button size="sm" variant="outline" onClick={copiarResumo} data-testid="envio-copiar-resumo-btn"><Copy className="mr-1 h-4 w-4" />Copiar resumo</Button>
          <Button size="sm" variant="outline" onClick={() => openBlob(`/imprimir/orcamento/${o.id}`, o.pdf_nome || true)} data-testid="envio-pdf-btn"><FileDown className="mr-1 h-4 w-4" />Baixar PDF</Button>
        </div>
      )}
      {links.length > 0 && (
        <div className="divide-y rounded-lg border text-sm" data-testid="envio-links">
          {(todos ? links : links.slice(0, 1)).map((l) => (
            <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2" data-testid={`envio-link-${l.id}`}>
              <span>{fmtDateTime(l.created_at)} · {l.canal} {l.destino && `(${l.destino})`} · por {l.enviado_por_nome}</span>
              <span className="text-xs">{l.qtd ? <b className="text-emerald-700">Aberto {l.qtd}× · 1ª {fmtDateTime(l.primeira)} · última {fmtDateTime(l.ultima)}</b> : <span className="text-muted-foreground">{l.created_at < new Date(Date.now() - 24 * 3600e3).toISOString() ? "Sem abertura" : "Enviado, ainda não aberto"}</span>}</span>
            </div>
          ))}
          {links.length > 1 && <button type="button" onClick={() => setTodos(!todos)} className="w-full px-3 py-1.5 text-left text-xs font-semibold text-primary" data-testid="envio-links-todos">{todos ? "Mostrar só o último envio" : `Ver todos os envios (${links.length})`}</button>}
        </div>
      )}
    </Card>
  );
}
