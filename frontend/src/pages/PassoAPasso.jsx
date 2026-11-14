import { useEffect, useState } from "react";
import { Smartphone, Download, LogIn, KeyRound, ClipboardList, Hourglass, Bell, Fingerprint, FileDown } from "lucide-react";
import { api, BASE } from "@/lib/api";
import { PublicHeader, PublicFooter } from "@/components/PublicMarca";

const ICONES = [Smartphone, Download, LogIn, KeyRound, ClipboardList, Hourglass, Bell, Fingerprint];

export default function PassoAPasso() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/public/passo-a-passo").then((r) => setD(r.data)); }, []);
  return (
    <div className="flex min-h-screen flex-col bg-[#f6f5f0]" data-testid="passo-a-passo-page">
      <PublicHeader />
      <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-8">
        <h1 className="font-display text-3xl font-bold">Primeiro acesso à Central de Vendas</h1>
        <p className="mt-2 text-sm text-muted-foreground">Siga os passos abaixo no seu celular.</p>
        <a href={`${BASE}/api/public/passo-a-passo.pdf`} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-2 rounded-full border bg-white px-4 py-2 text-sm font-semibold" data-testid="passo-pdf-btn"><FileDown className="h-4 w-4" />Baixar em PDF</a>
        <ol className="mt-6 space-y-3">
          {(d?.passos || []).map((p, i) => {
            const I = ICONES[i] || Smartphone;
            return (
              <li key={i} className="flex gap-4 rounded-2xl border bg-white p-4" data-testid={`passo-${i + 1}`}>
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-800"><I className="h-7 w-7" /></div>
                <div><p className="text-xs font-bold uppercase tracking-wide text-amber-700">Passo {i + 1}</p><p className="font-semibold">{p.titulo}</p><p className="text-sm text-muted-foreground">{p.texto}</p></div>
              </li>
            );
          })}
        </ol>
        {d?.link_sistema && <a href="/login" className="mt-6 inline-block rounded-full bg-primary px-6 py-3 font-semibold text-white" data-testid="passo-abrir-sistema">Abrir a Central de Vendas</a>}
      </main>
      <PublicFooter />
    </div>
  );
}
