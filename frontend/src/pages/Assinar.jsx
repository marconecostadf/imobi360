import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { CheckCircle2, Circle, FileDown } from "lucide-react";
import { api, errMsg, BASE, brl, fmtDateTime } from "@/lib/api";
import { Logo, MarcaTxt } from "@/components/Marca";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { usePublicMarca } from "@/components/PublicMarca";

export function Pad({ onChange }) {
  const ref = useRef(null);
  const drawing = useRef(false);
  useEffect(() => {
    const c = ref.current;
    const r = c.getBoundingClientRect();
    c.width = r.width * 2; c.height = r.height * 2;
    const ctx = c.getContext("2d");
    ctx.scale(2, 2); ctx.lineWidth = 2.2; ctx.lineCap = "round"; ctx.strokeStyle = "#0f172a";
  }, []);
  const pos = (e) => { const r = ref.current.getBoundingClientRect(); const t = e.touches?.[0] || e; return [t.clientX - r.left, t.clientY - r.top]; };
  const start = (e) => { e.preventDefault(); drawing.current = true; const ctx = ref.current.getContext("2d"); ctx.beginPath(); ctx.moveTo(...pos(e)); };
  const move = (e) => { if (!drawing.current) return; e.preventDefault(); const ctx = ref.current.getContext("2d"); ctx.lineTo(...pos(e)); ctx.stroke(); };
  const end = () => { if (drawing.current) { drawing.current = false; onChange(ref.current.toDataURL("image/png")); } };
  const clear = () => { const c = ref.current; c.getContext("2d").clearRect(0, 0, c.width, c.height); onChange(null); };
  return (
    <div>
      <canvas ref={ref} data-testid="signature-pad" className="h-44 w-full touch-none rounded-xl border-2 border-dashed bg-white"
        onMouseDown={start} onMouseMove={move} onMouseUp={end} onMouseLeave={end} onTouchStart={start} onTouchMove={move} onTouchEnd={end} />
      <button onClick={clear} className="mt-1 text-xs text-muted-foreground hover:underline" data-testid="signature-clear">limpar</button>
    </div>
  );
}

export default function Assinar() {
  const { token } = useParams();
  const [d, setD] = useState(null);
  usePublicMarca("Documentos para assinatura");
  const [img, setImg] = useState(null);
  const [aceite, setAceite] = useState(false);
  const [busy, setBusy] = useState(false);
  const url = `/public/assinatura/${token}`;
  const load = () => api.get(url).then((r) => setD(r.data)).catch(() => setD(false));
  useEffect(() => { load(); }, [token]); // eslint-disable-line
  const send = async () => {
    setBusy(true);
    try { await api.post(url, { imagem: img, aceite }); } catch (e) { setBusy(false); return toast.error(errMsg(e)); }
    setBusy(false);
    toast.success("Assinatura registrada. Obrigado!");
    load();
  };
  if (d === null) return <div className="grid h-screen place-items-center text-muted-foreground">Carregando…</div>;
  if (d === false) return <div className="grid h-screen place-items-center text-muted-foreground" data-testid="assinar-invalido">Link inválido.</div>;
  return (
    <div className="min-h-screen bg-background px-4 py-10" data-testid="assinar-page">
      <div className="mx-auto max-w-2xl space-y-6">
        <div className="flex items-center gap-3" data-testid="assinar-marca"><Logo className="h-10 max-w-[140px]" fallback={<span className="font-display text-lg font-bold" data-testid="assinar-marca-nome"><MarcaTxt up={false} /></span>} testid="assinar-logo" /><div><p className="text-lg font-bold tracking-wide" data-testid="assinar-marca-nome"><MarcaTxt /></p><p className="text-xs text-muted-foreground">Assinatura eletrônica</p></div></div>
        <div className="rounded-2xl border bg-card p-6">
          <h1 className="font-display text-3xl font-bold">Proposta nº {d.numero}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{d.loteamento} · {d.organizacao} {d.lote.quadra} · Lote {d.lote.lote} · {d.cliente}</p>
          <p className="mt-3 text-sm">Valor: <b className="tabular">{brl(d.valor)}</b> · Entrada: <b className="tabular">{brl(d.entrada)}</b></p>
          <div className="mt-4 flex flex-wrap gap-2">
            {d.documentos.map((n, i) => <a key={n} href={`${BASE}/api${url}/doc/${i}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm hover:bg-secondary" data-testid={`assinar-doc-${i}`}><FileDown className="h-4 w-4" />{n}</a>)}
          </div>
        </div>
        <div className="rounded-2xl border bg-card p-6">
          <h2 className="mb-3 font-display text-lg font-semibold">Status das assinaturas</h2>
          {d.assinaturas.map((a) => <p key={a.rotulo} className="flex items-center gap-2 py-1 text-sm">{a.signed_at ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className="h-4 w-4 text-slate-300" />}{a.rotulo}: {a.nome} {a.signed_at && <span className="text-xs text-muted-foreground">({fmtDateTime(a.signed_at)})</span>}</p>)}
        </div>
        {d.status === "cancelada" ? <p className="text-center text-sm text-red-600" data-testid="assinar-finalizada">Esta proposta foi cancelada.</p> : d.status === "aprovada" ? <p className="rounded-xl bg-emerald-50 p-4 text-center text-sm text-emerald-800" data-testid="assinar-finalizada">Esta proposta já foi aprovada pela loteadora e não aceita novas assinaturas.</p> : d.eu.signed_at ? (
          <p className="rounded-xl bg-emerald-50 p-4 text-center text-sm text-emerald-800" data-testid="assinar-concluido">Você ({d.eu.rotulo}) já assinou este documento.</p>
        ) : (
          <div className="space-y-4 rounded-2xl border bg-card p-6">
            <h2 className="font-display text-lg font-semibold">Assinar como {d.eu.rotulo}: {d.eu.nome}</h2>
            <Pad onChange={setImg} />
            <label className="flex items-start gap-2 text-sm"><Checkbox checked={aceite} onCheckedChange={setAceite} data-testid="assinar-aceite" />Li os documentos e concordo em assiná-los eletronicamente. Data, hora e IP serão registrados.</label>
            <Button className="h-11 w-full rounded-full" disabled={!img || !aceite || busy} onClick={send} data-testid="assinar-btn">{busy ? "Enviando…" : "Assinar"}</Button>
          </div>
        )}
      </div>
    </div>
  );
}
