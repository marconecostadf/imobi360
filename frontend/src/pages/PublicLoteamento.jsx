import { useEffect, useState } from "react";
import { MarcaTxt } from "@/components/Marca";
import { useParams, useSearchParams } from "react-router-dom";
import { MapPin, MessageCircle } from "lucide-react";
import { BASE, brl, publicFileUrl, waNum } from "@/lib/api";
import { PublicFooter, usePublicMarca } from "@/components/PublicMarca";

export default function PublicLoteamento() {
  const { id } = useParams();
  const [sp] = useSearchParams();
  const [d, setD] = useState(null);
  usePublicMarca(d?.loteamento?.nome);
  useEffect(() => { fetch(`${BASE}/api/public/loteamentos/${id}?c=${sp.get("c") || ""}`).then((r) => r.json()).then(setD); }, [id, sp]);
  if (!d?.loteamento) return <div className="grid h-screen place-items-center text-muted-foreground">Carregando…</div>;
  const l = d.loteamento;
  const c = d.corretor;
  const fotos = d.arquivos.filter((a) => a.content_type?.startsWith("image/"));
  const ph = (c?.phone || "").replace(/\D/g, "");
  return (
    <div className="min-h-screen bg-background" data-testid="public-loteamento-page">
      <div className="relative h-[46vh] bg-emerald-900">
        {l.foto_principal_id && <img src={publicFileUrl(l.foto_principal_id)} alt={l.nome} className="h-full w-full object-cover" />}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20" />
        <div className="absolute bottom-8 left-6 right-6 mx-auto max-w-5xl text-white">
          <p className="text-xs font-bold tracking-[0.3em] text-amber-400"><MarcaTxt /></p>
          <h1 className="font-display text-4xl font-bold sm:text-5xl lg:text-6xl">{l.nome}</h1>
          <p className="mt-2 flex items-center gap-1 text-sm text-white/80"><MapPin className="h-4 w-4" />{l.endereco || `${l.cidade}/${l.uf}`}</p>
        </div>
      </div>
      <div className="mx-auto grid max-w-5xl gap-10 px-6 py-10 lg:grid-cols-[1.5fr_1fr]">
        <div className="space-y-6">
          <p className="text-base leading-relaxed">{l.descricao || l.descricao_curta}</p>
          {l.diferenciais && <div><h2 className="mb-2 font-display text-lg font-semibold">Diferenciais</h2><p className="whitespace-pre-line text-sm text-muted-foreground">{l.diferenciais}</p></div>}
          {l.infraestrutura && <div><h2 className="mb-2 font-display text-lg font-semibold">Infraestrutura</h2><p className="whitespace-pre-line text-sm text-muted-foreground">{l.infraestrutura}</p></div>}
          {fotos.length > 0 && <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{fotos.map((f) => <img key={f.id} src={publicFileUrl(f.id)} alt="" className="h-40 w-full rounded-lg object-cover" />)}</div>}
          {l.lat && l.lng && <iframe title="mapa" className="h-72 w-full rounded-xl border" src={`https://maps.google.com/maps?q=${l.lat},${l.lng}&z=15&output=embed`} />}
        </div>
        <aside className="space-y-4">
          <div className="rounded-2xl border bg-card p-6">
            <h2 className="font-display text-lg font-semibold">Condições</h2>
            {d.minimos ? (
              <div className="mt-3 space-y-2 text-sm">
                <p>Lotes a partir de <b className="tabular">{brl(d.minimos.a_partir_de)}</b></p>
                <p>Entrada a partir de <b className="tabular">{brl(d.minimos.entrada_minima)}</b></p>
                {d.minimos.parcela_minima && <p>Parcelas a partir de <b className="tabular">{brl(d.minimos.parcela_minima)}</b></p>}
                <p className="text-xs text-muted-foreground">{d.stats.disponivel} lotes disponíveis. Valores sujeitos à tabela vigente.</p>
              </div>
            ) : <p className="mt-3 text-sm text-muted-foreground">Sem lotes disponíveis no momento.</p>}
          </div>
          {c && (
            <div className="rounded-2xl bg-[#0B3B27] p-6 text-white">
              <p className="text-xs uppercase tracking-widest text-amber-400">Seu corretor</p>
              <p className="mt-1 font-display text-xl font-bold">{c.name}</p>
              {c.creci && <p className="text-xs text-white/70">CRECI {c.creci}</p>}
              {ph && <a href={`https://wa.me/${waNum(ph)}`} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-2 rounded-full bg-[#1fa855] px-4 py-2 text-sm font-semibold" data-testid="public-whatsapp-btn"><MessageCircle className="h-4 w-4" /> Falar no WhatsApp</a>}
            </div>
          )}
        </aside>
      </div>
      <PublicFooter />
    </div>
  );
}
