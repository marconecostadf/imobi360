import { useEffect, useState } from "react";
import { MarcaTxt } from "@/components/Marca";
import { useParams, useSearchParams } from "react-router-dom";
import { MapPin, MessageCircle } from "lucide-react";
import { BASE, brl, publicFileUrl, waNum } from "@/lib/api";
import { camposTipo } from "@/pages/Imoveis";
import { PublicFooter, usePublicMarca } from "@/components/PublicMarca";

export default function PublicImovel() {
  const { id } = useParams();
  const [sp] = useSearchParams();
  const [d, setD] = useState(null);
  usePublicMarca(d?.imovel?.titulo || d?.imovel?.tipo);
  useEffect(() => { fetch(`${BASE}/api/public/imoveis/${id}?c=${sp.get("c") || ""}`).then((r) => (r.ok ? r.json() : false)).then(setD); }, [id, sp]);
  if (d === null) return <div className="grid h-screen place-items-center text-muted-foreground">Carregando…</div>;
  if (!d) return <div className="grid h-screen place-items-center text-muted-foreground">Imóvel indisponível.</div>;
  const i = d.imovel, c = d.corretor, ph = (c?.phone || "").replace(/\D/g, "");
  return (
    <div className="min-h-screen bg-background" data-testid="public-imovel-page">
      <div className="relative h-[42vh] bg-emerald-900">
        {i.foto_principal_id && <img src={publicFileUrl(i.foto_principal_id)} alt={i.titulo} className="h-full w-full object-cover" />}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20" />
        <div className="absolute bottom-8 left-6 right-6 mx-auto max-w-5xl text-white">
          <p className="text-xs font-bold tracking-[0.3em] text-amber-400"><MarcaTxt /> · {i.tipo?.toUpperCase()}</p>
          <h1 className="font-display text-4xl font-bold sm:text-5xl">{i.titulo}</h1>
          <p className="mt-2 flex items-center gap-1 text-sm text-white/80"><MapPin className="h-4 w-4" />{[i.endereco.condominio, i.endereco.bairro, i.endereco.cidade].filter(Boolean).join(" · ")}</p>
        </div>
      </div>
      <div className="mx-auto grid max-w-5xl gap-10 px-6 py-10 lg:grid-cols-[1.5fr_1fr]">
        <div className="space-y-6">
          <p className="whitespace-pre-line">{i.descricao}</p>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{camposTipo(i.tipo).filter(([k]) => i.dados?.[k]).map(([k, l]) => <div key={k} className="rounded-lg bg-secondary p-3"><p className="text-[10px] uppercase text-muted-foreground">{l}</p><p className="font-semibold">{i.dados[k]}</p></div>)}</div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{(i.fotos || []).map((f) => <img key={f} src={publicFileUrl(f)} alt="" className="h-40 w-full rounded-lg object-cover" />)}</div>
        </div>
        <aside className="space-y-4">
          <div className="rounded-2xl border bg-card p-6">
            <p className="text-xs uppercase text-muted-foreground">{i.situacao?.tipo === "agio" ? "Valor total (ágio + saldo devedor)" : "Valor"}</p>
            <p className="font-display text-3xl font-bold tabular">{brl(d.valor_negocio)}</p>
            {i.situacao?.tipo === "agio" && <p className="mt-2 text-sm text-muted-foreground">Ágio {brl(i.situacao.valor_agio)} · parcela {brl(i.situacao.valor_parcela)}</p>}
          </div>
          {c && <div className="rounded-2xl bg-[#0B3B27] p-6 text-white"><p className="text-xs uppercase tracking-widest text-amber-400">Seu corretor</p><p className="mt-1 font-display text-xl font-bold">{c.name}</p>{c.creci && <p className="text-xs text-white/70">CRECI {c.creci}</p>}
            {ph && <a href={`https://wa.me/${waNum(ph)}`} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-2 rounded-full bg-[#1fa855] px-4 py-2 text-sm font-semibold"><MessageCircle className="h-4 w-4" />WhatsApp</a>}</div>}
        </aside>
      </div>
      <PublicFooter />
    </div>
  );
}
