import { useEffect, useState } from "react";
import { toast } from "sonner";
import { MessageCircle, Phone, FileDown, QrCode, Copy, Mail, Barcode } from "lucide-react";
import { api, errMsg, brl, digits, waNum } from "@/lib/api";
import { PageHead, Card, NativeSelect, Field, Empty } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ST_PARC, dBR } from "@/pages/BoletosAGerar";
import { apresentacao } from "@/components/WhatsAcesso";

const SIT = { "em dia": "text-emerald-700", vencida: "text-red-600", paga: "text-sky-700" };
const Icone = ({ title, onClick, children, testid }) => <Button size="icon" variant="outline" className="justify-center" title={title} aria-label={title} onClick={onClick} data-testid={testid}>{children}</Button>;

function ParcelaImob({ p, cliente, reload }) {
  const [pix, setPix] = useState(null);
  const ativo = ["boleto_gerado", "vencido"].includes(p.status);
  const reg = (canal) => api.post(`/parcelas/${p.id}/envio`, { canal }).then(reload).catch((e) => toast.error(errMsg(e)));
  const copiar = (t, msg) => { navigator.clipboard.writeText(t); toast.success(msg); };
  const getPix = async () => { try { const { data } = await api.get(`/parcelas/${p.id}/pix`); setPix(data); return data; } catch (e) { toast.error(errMsg(e)); } };
  const linha = async () => { try { const { data } = await api.get(`/parcelas/${p.id}/linha-digitavel`); copiar(data.linha, "Linha digitável copiada"); } catch (e) { toast.error(errMsg(e)); } };
  const whats = async () => {
    const px = pix || (await getPix());
    const txt = `Olá, ${cliente.nome.split(" ")[0]}! ${apresentacao()}Segue o boleto da parcela ${p.n}/${p.qtd} (${brl(p.valor)}, vencimento ${dBR(p.vencimento)}): ${p.invoice_url || p.bank_slip_url}${px?.copia_cola ? `\n\nPix copia e cola:\n${px.copia_cola}` : ""}`;
    window.open(`https://wa.me/${waNum(digits(cliente.whatsapp || cliente.telefone))}?text=${encodeURIComponent(txt)}`, "_blank");
    reg("whatsapp");
  };
  return (
    <tr className="border-t" data-testid={`mv-parcela-${p.id}`}>
      <td className="py-2">{p.parte} {p.n}/{p.qtd}</td><td className="tabular">{brl(p.valor)}</td><td>{dBR(p.vencimento)}</td>
      <td>{p.status === "pago" ? `Paga em ${dBR(p.pago_em)}` : ["aguardando_boleto", "solicitado", "aprovado", "erro"].includes(p.status) ? "Aguardando geração de boleto" : ST_PARC[p.status]}</td>
      <td className="py-1">{ativo && <div className="flex flex-wrap justify-end gap-1">
        <Icone title="Boleto (PDF) / 2ª via" onClick={() => window.open(p.bank_slip_url || p.invoice_url, "_blank")} testid={`mv-boleto-${p.id}`}><FileDown className="h-4 w-4" /></Icone>
        <Icone title="QR Code Pix" onClick={getPix} testid={`mv-qr-${p.id}`}><QrCode className="h-4 w-4" /></Icone>
        <Icone title="Copiar Pix copia e cola" onClick={async () => { const d = pix || (await getPix()); d?.copia_cola && copiar(d.copia_cola, "Pix copia e cola copiado"); }} testid={`mv-copia-cola-${p.id}`}><Copy className="h-4 w-4" /></Icone>
        <Icone title="Copiar linha digitável" onClick={linha} testid={`mv-linha-${p.id}`}><Barcode className="h-4 w-4" /></Icone>
        <Icone title="Enviar pelo WhatsApp" onClick={whats} testid={`mv-whats-${p.id}`}><MessageCircle className="h-4 w-4" /></Icone>
        <Icone title="Enviar por e-mail" onClick={() => window.confirm(`Enviar o boleto da parcela ${p.n}/${p.qtd} por e-mail ao cliente?`) && api.post(`/parcelas/${p.id}/envio`, { canal: "email" }).then(() => { toast.success("E-mail enviado"); reload(); }).catch((e) => toast.error(errMsg(e)))} testid={`mv-email-${p.id}`}><Mail className="h-4 w-4" /></Icone>
      </div>}
        <Dialog open={!!pix?.imagem && pix.show !== false} onOpenChange={() => setPix({ ...pix, show: false })}>
          <DialogContent><DialogHeader><DialogTitle>Pix — parcela {p.n}/{p.qtd}</DialogTitle></DialogHeader>
            {pix?.imagem && <img src={`data:image/png;base64,${pix.imagem}`} alt="QR Code Pix" className="mx-auto h-56 w-56" data-testid="mv-qr-img" />}
            <textarea readOnly value={pix?.copia_cola || ""} className="h-24 w-full rounded border p-2 text-xs" data-testid="mv-qr-copia-cola" />
          </DialogContent>
        </Dialog>
      </td>
    </tr>
  );
}

function Detalhe({ id, onClose }) {
  const [v, setV] = useState(null);
  const load = () => api.get(`/vendas/${id}`).then((r) => setV(r.data));
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  if (!v) return null;
  const c = v.cliente;
  const fone = digits(c.whatsapp || c.telefone);
  const grupo = (g) => v.parcelas.filter((p) => p.grupo === g);
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-4xl overflow-y-auto" data-testid="mv-detalhe">
        <DialogHeader><DialogTitle>Venda #{v.numero} — {v.loteamento.nome} {v.loteamento.organizacao} {v.lote.quadra} · Lote {v.lote.lote}</DialogTitle></DialogHeader>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <b>{c.nome}</b>
          {fone && <a href={`https://wa.me/${waNum(fone)}`} target="_blank" rel="noreferrer" title="WhatsApp" aria-label="WhatsApp" className="rounded-full bg-[#1fa855] p-1.5 text-white" data-testid="mv-cliente-whatsapp"><MessageCircle className="h-4 w-4" /></a>}
          {fone && <a href={`tel:+55${fone}`} title="Ligar" aria-label="Ligar" className="rounded-full border p-1.5" data-testid="mv-cliente-ligar"><Phone className="h-4 w-4" /></a>}
          <span className="text-muted-foreground">{c.doc_numero} · {c.email} · vendida em {dBR(v.venda_em)} · {brl(v.lote.valor_final)}</span>
        </div>
        <h4 className="mt-3 font-semibold">Parcelas da imobiliária</h4>
        <table className="w-full text-sm"><tbody>{grupo("imobiliaria").map((p) => <ParcelaImob key={p.id} p={p} cliente={c} reload={load} />)}</tbody></table>
        <h4 className="mt-3 font-semibold">Parcelas da loteadora (consulta)</h4>
        <table className="w-full text-sm" data-testid="mv-loteadora"><tbody>{grupo("loteadora").map((p) => <tr key={p.id} className="border-t"><td className="py-1">{p.parte} {p.n}/{p.qtd}</td><td>{brl(p.valor)}</td><td>{dBR(p.vencimento)}</td></tr>)}</tbody></table>
        <h4 className="mt-3 font-semibold">Plano de pagamento</h4>
        {grupo("plano").map((p) => <p key={p.id} className="text-sm">{p.qtd} × {brl(p.valor)} ({p.parte}, início {dBR(p.vencimento)})</p>)}
        <h4 className="mt-3 font-semibold">Documentos</h4>
        <p className="text-sm">{(v.documentos || []).map((d) => d.nome).join(" · ") || "—"}</p>
        <h4 className="mt-3 font-semibold">Histórico</h4>
        <div className="text-xs text-muted-foreground">{[...(v.historico || []), ...v.parcelas.flatMap((p) => (p.historico || []).map((h) => ({ ...h, acao: `Parcela ${p.n} (${p.parte}): ${h.acao}` })))].sort((a, b) => (a.data < b.data ? -1 : 1)).map((h, i) => <p key={i}>{new Date(h.data).toLocaleString("pt-BR")} · {h.acao} · {h.usuario}</p>)}</div>
      </DialogContent>
    </Dialog>
  );
}

export default function MinhasVendas() {
  const [f, setF] = useState({});
  const [gs, setGs] = useState(null);
  const [aberta, setAberta] = useState(null);
  useEffect(() => { api.get("/minhas-vendas", { params: f }).then((r) => setGs(r.data)); }, [JSON.stringify(f)]); // eslint-disable-line
  return (
    <div data-testid="minhas-vendas-page">
      <PageHead title="Minhas Vendas" sub="Propostas aprovadas/emitidas, agrupadas por produto. Boletos, Pix e envio ao cliente das parcelas da imobiliária." />
      <Card className="mb-4 grid gap-3 sm:grid-cols-3">
        <Field label="De"><DateInput value={f.de || ""} onChange={(v) => setF({ ...f, de: v })} testid="mv-filtro-de" /></Field>
        <Field label="Até"><DateInput value={f.ate || ""} onChange={(v) => setF({ ...f, ate: v })} testid="mv-filtro-ate" /></Field>
        <NativeSelect label="Status" value={f.status || ""} onChange={(v) => setF({ ...f, status: v })} placeholder="Todos" options={[{ value: "emitida", label: "Venda – proposta emitida" }, { value: "assinada", label: "Assinada" }, { value: "aprovada", label: "Aprovada pela loteadora" }, { value: "cancelada", label: "Cancelada" }]} testid="mv-filtro-status" />
      </Card>
      {gs && (!gs.length ? <Empty>Nenhuma venda.</Empty> : gs.map((g) => (
        <Card key={g.produto} className="mb-4" data-testid={`mv-produto-${g.produto}`}>
          <p className="mb-2 font-display font-semibold">{g.produto} <span className="text-sm font-normal text-muted-foreground" data-testid={`mv-total-${g.produto}`}>· {g.qtd} venda(s) · {brl(g.valor)}</span></p>
          {g.vendas.map((v) => {
            const fone = digits(v.cliente.whatsapp || v.cliente.telefone);
            return (
              <div key={v.id} className="flex flex-wrap items-center gap-3 border-t py-2 text-sm" data-testid={`mv-venda-${v.numero}`}>
                <button className="font-semibold text-primary hover:underline" onClick={() => setAberta(v.id)} data-testid={`mv-abrir-${v.numero}`}>#{v.numero}</button>
                <span>{v.cliente.nome}</span>
                {fone && <a href={`https://wa.me/${waNum(fone)}`} target="_blank" rel="noreferrer" title="WhatsApp" aria-label="WhatsApp" className="rounded-full bg-[#1fa855] p-1 text-white" data-testid={`mv-whats-cliente-${v.numero}`}><MessageCircle className="h-3.5 w-3.5" /></a>}
                {fone && <a href={`tel:+55${fone}`} title="Ligar" aria-label="Ligar" className="rounded-full border p-1"><Phone className="h-3.5 w-3.5" /></a>}
                <span className="text-muted-foreground">Q{v.lote.quadra} L{v.lote.lote} · {dBR(v.venda_em)} · {brl(v.lote.valor_final)}</span>
                <span className={`ml-auto text-xs font-semibold ${SIT[v.situacao]}`}>Parcelas da imobiliária: {v.situacao}</span>
              </div>
            );
          })}
        </Card>
      )))}
      {aberta && <Detalhe id={aberta} onClose={() => setAberta(null)} />}
    </div>
  );
}
