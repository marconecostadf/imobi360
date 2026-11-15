import { useEffect, useState } from "react";
import { PhoneInput } from "@/components/PhoneField";
import { toast } from "sonner";
import { MessageCircle, Mail, Link2, Eye } from "lucide-react";
import { api, errMsg, fmtDateTime, maskPhone } from "@/lib/api";
import { fillMsg, waUrl, getMensagens } from "@/components/WhatsAcesso";
import { Card } from "@/components/Kit";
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

export default function EnvioOrcamento({ o }) {
  const [links, setLinks] = useState([]);
  const [email, setEmail] = useState("");
  const [tel, setTel] = useState("");
  const load = () => api.get(`/orcamentos/${o.id}/links`).then((r) => setLinks(r.data)).catch(() => {});
  useEffect(() => { load(); }, [o.id]); // eslint-disable-line
  const criar = async (canal) => {
    const win = canal === "whatsapp" ? window.open("about:blank", "_blank") : null;
    try {
      const { data } = await api.post(`/orcamentos/${o.id}/links`, { canal, para: "cliente", destino: canal === "email" ? email : canal === "whatsapp" ? tel : "" });
      if (canal === "whatsapp") {
        const m = await getMensagens();
        const txt = fillMsg(m.orcamento_whatsapp, { NOME_CLIENTE: o.cliente_nome.split(" ")[0], NOME_CORRETOR: o.corretor_name, QUADRA: o.simulacao ? "-" : o.quadra, LOTE: o.simulacao ? "-" : o.lote, LOTEAMENTO: o.simulacao ? `${o.loteamento_nome} (SIMULAÇÃO POR VALOR – sem lote definido)` : o.loteamento_nome, LINK_DO_ORCAMENTO: data.url, TELEFONE_CORRETOR: "" });
        if (win) win.location.href = waUrl(tel, txt); else window.open(waUrl(tel, txt), "_blank");
      } else if (canal === "link") {
        await navigator.clipboard?.writeText(data.url).catch(() => {});
        toast.success("Link copiado");
      } else toast.success("Orçamento enviado por e-mail");
      load();
    } catch (e) { win?.close(); toast.error(errMsg(e)); }
  };
  const bloqueado = o.status !== "valido" || o.validade < new Date().toISOString();
  return (
    <Card className="mb-6 space-y-3" data-testid="envio-orcamento">
      <h3 className="font-display font-semibold">Enviar ao cliente (link rastreável)</h3>
      {bloqueado ? <p className="text-sm text-muted-foreground">Disponível para orçamentos válidos e dentro da validade.</p> : (
        <div className="flex flex-wrap items-end gap-2">
          <PhoneInput className="w-64" placeholder="WhatsApp do cliente" value={tel} onChange={setTel} testid="envio-whats-input" />
          <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => criar("whatsapp")} disabled={tel.replace(/\D/g, "").length < 10} data-testid="envio-whats-btn"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</Button>
          <Input className="w-56" type="email" placeholder="E-mail do cliente" value={email} onChange={(e) => setEmail(e.target.value)} data-testid="envio-email-input" />
          <Button size="sm" variant="outline" onClick={() => criar("email")} disabled={!email.includes("@")} data-testid="envio-email-btn"><Mail className="mr-1 h-4 w-4" />E-mail</Button>
          <Button size="sm" variant="outline" onClick={() => criar("link")} data-testid="envio-copiar-btn"><Link2 className="mr-1 h-4 w-4" />Copiar link</Button>
        </div>
      )}
      {links.length > 0 && (
        <div className="divide-y rounded-lg border text-sm" data-testid="envio-links">
          {links.map((l) => (
            <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2" data-testid={`envio-link-${l.id}`}>
              <span>{fmtDateTime(l.created_at)} · {l.canal} {l.destino && `(${l.destino})`} · por {l.enviado_por_nome}</span>
              <span className="text-xs">{l.qtd ? <b className="text-emerald-700">Aberto {l.qtd}× · 1ª {fmtDateTime(l.primeira)} · última {fmtDateTime(l.ultima)}</b> : <span className="text-muted-foreground">{l.created_at < new Date(Date.now() - 24 * 3600e3).toISOString() ? "Sem abertura" : "Enviado, ainda não aberto"}</span>}</span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
