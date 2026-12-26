import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { FileDown, Phone, MessageCircle } from "lucide-react";
import { BASE, maskPhone, fmtDate, waNum } from "@/lib/api";
import { getToken } from "@/lib/session";
import { PublicHeader, PublicFooter, usePublicMarca } from "@/components/PublicMarca";

export default function PublicOrc() {
  const { token } = useParams();
  const [d, setD] = useState(null);
  usePublicMarca(d && !d.vencido ? (d.simulacao ? "Sua simulação por valor" : `Sua simulação QD ${d.quadra} LT ${d.lote}`) : "Sua simulação");
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch(`${BASE}/api/public/orc/${token}`).then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then((x) => {
      setD(x);
      if (!x.vencido) {
        const t = getToken?.();
        fetch(`${BASE}/api/public/orc/${token}/aberto`, { method: "POST", headers: t ? { Authorization: `Bearer ${t}` } : {} }).catch(() => {});
      }
    }).catch((s) => setErr(s === 409 ? "Simulação em atualização – fale com seu corretor" : "Link inválido"));
  }, [token]);
  const tel = d?.corretor?.telefone?.replace(/\D/g, "");
  const Contato = () => d?.corretor && (
    <div className="mt-6 rounded-2xl border bg-white p-5" data-testid="pub-orc-corretor">
      <p className="text-xs uppercase tracking-wide text-stone-500">Seu corretor</p>
      <p className="font-display text-xl font-bold">{d.corretor.nome}</p>
      {tel && <div className="mt-3 flex gap-2">
        <a href={`tel:+55${tel}`} className="flex items-center gap-1 rounded-full border px-4 py-2 text-sm font-semibold"><Phone className="h-4 w-4" />{maskPhone(tel)}</a>
        <a href={`https://wa.me/${waNum(tel)}`} className="flex items-center gap-1 rounded-full bg-[#1fa855] px-4 py-2 text-sm font-semibold text-white" data-testid="pub-orc-whats"><MessageCircle className="h-4 w-4" />WhatsApp</a>
      </div>}
    </div>
  );
  return (
    <div className="min-h-screen bg-[#f4f1ea] px-5 py-10">
      <div className="mx-auto max-w-lg">
        <PublicHeader className="-mx-5 -mt-10 mb-6" />
        {err && <h1 className="mt-3 font-display text-3xl font-bold" data-testid="pub-orc-invalido">{err}</h1>}
        {d?.vencido && <><h1 className="mt-3 font-display text-3xl font-bold" data-testid="pub-orc-vencido">Simulação vencida – fale com seu corretor</h1><Contato /></>}
        {d && !d.vencido && (
          <div data-testid="pub-orc-page">
            <h1 className="mt-3 font-display text-3xl font-bold sm:text-4xl">{d.cliente ? `Olá, ${d.cliente}!` : "Olá!"}</h1>
            <p className="mt-2 text-stone-600">{d.simulacao ? <>Sua <b data-testid="public-orc-simulacao">SIMULAÇÃO POR VALOR – sem lote definido</b> ({Number(d.valor_simulacao || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}) no <b>{d.loteamento}</b>.</> : <>Sua simulação do {d.organizacao || "lote"} {d.quadra}, lote {d.lote} no <b>{d.loteamento}</b>.</>} Válido até {fmtDate(d.validade)}.</p>
            <a href={`${BASE}${d.pdf}`} download={d.pdf_nome} target="_blank" rel="noreferrer" title="Ver simulação (PDF)" aria-label="Ver simulação (PDF)" className="mx-auto mt-6 flex h-14 w-14 items-center justify-center rounded-full bg-[#0D5C3A] text-white transition-transform hover:scale-[1.05]" data-testid="pub-orc-pdf"><FileDown className="h-6 w-6" /></a>
            <Contato />
          </div>
        )}
      </div>
      <PublicFooter />
    </div>
  );
}
