import { useState } from "react";
import { toast } from "sonner";
import { Copy, FileDown, MessageCircle } from "lucide-react";
import { api, brl, errMsg } from "@/lib/api";
import { waUrl } from "@/components/WhatsAcesso";
import { PhoneInput } from "@/components/PhoneField";
import { Card } from "@/components/Kit";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { nomeMarca } from "@/components/Marca";
import { useAuth } from "@/context/Auth";
import { linhaDoTempo, parcelasEntrada, totalEntrada } from "@/components/SimulacaoCelular";

const dig = (v) => String(v || "").replace(/\D/g, "");
const pctTxt = (v) => String(+Number(v).toFixed(2)).replace(".", ",");
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const parseBR = (s) => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(s || ""); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };

/** Mensagem do WhatsApp com a simulação (o que o cliente recebe). Usa o nome da imobiliária cadastrada, nunca IMOBI360. */
export function msgSimulacao({ r, p, produto, local, nome, corretor, url }) {
  if (!r || !p) return "";
  const tot = totalEntrada(r);
  const ps = parcelasEntrada(r);
  const resto = ps.slice(1);
  const L = [];
  const pn = (nome || "").trim().split(" ")[0];
  L.push(`${pn ? `Olá, ${pn[0].toUpperCase()}${pn.slice(1).toLowerCase()}!` : "Olá!"} Segue a simulação que preparei para você:`, "");
  L.push(`🏡 *${produto}*`);
  if (local) L.push(`📍 ${local}`);
  L.push(`💰 Valor: *${brl(r.valor_final)}*`);
  if (r.desconto_total > 0.005) L.push(`🏷️ Desconto: ${brl(r.desconto_total)}`);
  L.push("", `✅ *Entrada: ${brl(tot)}*${r.valor_final ? ` (${pctTxt((tot / r.valor_final) * 100)}%)` : ""}`);
  if (resto.length) {
    const ig = resto.every((x) => Math.abs(x.v - resto[0].v) < 0.01);
    L.push(`• No ato: ${brl(ps[0].v)}`, `• ${resto.length}× ${ig ? `de ${brl(resto[0].v)}` : `(total ${brl(resto.reduce((a, x) => a + x.v, 0))})`}`);
  }
  L.push("");
  (p.series || []).forEach((s) => L.push(`📅 *${s.qtd}× de ${brl(s.valor)}* · ${s.descricao}`));
  if (r.indice) L.push(`Correção: ${r.indice}.`);
  if (resto.length) {
    const ini = (p.series || []).map((s) => parseBR(s.inicio)).filter(Boolean).sort((a, b) => a - b)[0];
    L.push(`O financiamento começa depois da quitação da entrada${ini ? `, em ${MES[ini.getMonth()]}/${ini.getFullYear()}` : ""}.`);
  }
  L.push("", "🗓️ *Linha do tempo*", ...linhaDoTempo(r, p).map((x) => `▸ ${x.q.toLowerCase()}: ${x.o}`));
  if (url) L.push("", `Veja a simulação completa: ${url}`);
  L.push("", "Valores estimados, sujeitos à tabela vigente e à aprovação da vendedora.", "", `${corretor} · ${nomeMarca()}`);
  return L.join("\n");
}

const negrito = (t) => t.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]).replace(/\*([^*\n]+)\*/g, "<b>$1</b>");

/**
 * Enviar ao cliente: copiar resumo, baixar PDF e WhatsApp.
 * WhatsApp: com o celular do cliente, salva a simulação ligada ao cliente (vira lead do corretor quando ainda não é cliente/lead)
 * e abre a conversa dele; sem celular, salva e manda para o WhatsApp do próprio corretor repassar.
 */
export function EnviarSimulacao({ r, p, produto, local, lid, cliente, bloqueado, podeSalvar, salvar, baixarPdf }) {
  const { user } = useAuth();
  const [aberto, setAberto] = useState(false);
  const [nome, setNome] = useState("");
  const [tel, setTel] = useState("");
  const [busy, setBusy] = useState(false);
  if (!r || !p || r.erros?.length) return null;
  const corretor = user?.guerra || user?.name || "";
  const abrir = () => { setNome(cliente?.nome || ""); setTel(cliente?.telefone || ""); setAberto(true); };
  const d = dig(tel);
  const comCel = d.length > 0;
  const celOk = d.length >= 10;
  const erro = comCel && !celOk ? "Celular incompleto: informe DDD e número." : comCel && !nome.trim() ? "Informe o nome do cliente." : "";
  const meuCel = dig(user?.phone);
  const previa = msgSimulacao({ r, p, produto, local, nome, corretor, url: "(link da simulação)" });
  const copiar = async () => { await navigator.clipboard?.writeText(msgSimulacao({ r, p, produto, local, nome: cliente?.nome, corretor })).catch(() => {}); toast.success("Resumo copiado"); };
  const enviar = async () => {
    const win = window.open("about:blank", "_blank");
    setBusy(true);
    try {
      let extra = {};
      if (comCel && !cliente?.id) {
        const { data: ld } = await api.post("/orcamentos/lead-whatsapp", { nome: nome.trim(), telefone: tel, loteamento_id: lid });
        if (ld.id) extra = { lead_id: ld.id, cliente_id: null };
      }
      const o = await salvar({ ...extra, ...(comCel ? { cliente_whatsapp: tel } : {}) });
      if (!o) { win?.close(); return; }
      const { data: lk } = await api.post(`/orcamentos/${o.id}/links`, comCel ? { canal: "whatsapp", para: "cliente", destino: tel } : { canal: "link", para: "cliente", destino: "" });
      const txt = msgSimulacao({ r, p, produto, local, nome: comCel ? nome : "", corretor, url: lk.url });
      const url = waUrl(comCel ? tel : meuCel, txt);
      if (win) win.location.href = url; else window.open(url, "_blank");
      setAberto(false);
      toast.success(comCel ? "Simulação salva e WhatsApp do cliente aberto" : "Simulação salva e enviada para o seu WhatsApp");
      o.ir?.();
    } catch (e) { win?.close(); toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card className="space-y-2 p-4" data-testid="enviar-simulacao">
      <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Enviar ao cliente</h4>
      {bloqueado && <p className="text-xs font-semibold text-red-800" data-testid="enviar-bloqueado">Bloqueado: o desconto passou do limite e precisa da aprovação do gerente.</p>}
      <div className="grid grid-cols-2 gap-2">
        <button type="button" onClick={copiar} disabled={bloqueado} className="flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border text-sm font-semibold disabled:opacity-50" data-testid="enviar-copiar"><Copy className="h-4 w-4" />Copiar resumo</button>
        <button type="button" onClick={baixarPdf} disabled={bloqueado || !baixarPdf} className="flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border text-sm font-semibold disabled:opacity-50" data-testid="enviar-pdf"><FileDown className="h-4 w-4" />Baixar PDF</button>
      </div>
      <button type="button" onClick={abrir} disabled={bloqueado || !podeSalvar} className="flex min-h-[46px] w-full items-center justify-center gap-1.5 rounded-xl bg-[#1fa855] text-sm font-bold text-white disabled:opacity-50" data-testid="enviar-whats"><MessageCircle className="h-4 w-4" />Enviar no WhatsApp</button>
      <Dialog open={aberto} onOpenChange={setAberto}>
        <DialogContent className="max-h-[92vh] max-w-md overflow-y-auto" data-testid="enviar-whats-dialog">
          <DialogHeader><DialogTitle>Enviar no WhatsApp</DialogTitle></DialogHeader>
          <p className="text-xs text-muted-foreground">Preencha o celular do cliente para enviar direto a ele. Deixe em branco para receber a simulação no seu WhatsApp e repassar.</p>
          <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Nome do cliente</label>
          <Input value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Nome" disabled={!!cliente?.id} data-testid="enviar-whats-nome" />
          <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Celular do cliente</label>
          <PhoneInput value={tel} onChange={setTel} testid="enviar-whats-tel" />
          <p className={`text-xs ${erro ? "font-semibold text-amber-800" : "text-muted-foreground"}`} data-testid="enviar-whats-hint">
            {erro || (comCel ? `Abre o WhatsApp de ${nome.trim() || "cliente"} com a simulação.` : meuCel ? "Vai para o seu celular de corretor cadastrado." : "Seu celular não está no cadastro: o WhatsApp abre para você escolher o contato.")}
          </p>
          <div className="rounded-xl bg-[#efeae2] p-2.5 dark:bg-[#0b141a]">
            <p className="mb-1.5 text-[11px] text-muted-foreground">{comCel ? `Prévia da mensagem para ${nome.trim() || "o cliente"}` : "Prévia da mensagem que chega no seu WhatsApp"}</p>
            <div className="ml-5 whitespace-pre-wrap rounded-lg rounded-tr-sm bg-[#d9fdd3] px-2.5 py-2 text-[13px] leading-snug text-[#111b21] shadow-sm dark:bg-[#005c4b] dark:text-[#e9edef]" data-testid="enviar-whats-previa" dangerouslySetInnerHTML={{ __html: negrito(previa) }} />
          </div>
          <button type="button" onClick={enviar} disabled={busy || !!erro} className="min-h-[46px] w-full rounded-xl bg-[#1fa855] text-sm font-bold text-white disabled:opacity-50" data-testid="enviar-whats-ok">{busy ? "Salvando…" : comCel ? "Enviar ao cliente" : "Enviar para o meu WhatsApp"}</button>
          <button type="button" onClick={() => setAberto(false)} className="min-h-[42px] w-full rounded-xl border text-sm font-semibold">Cancelar</button>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
