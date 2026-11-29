import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";

const CHAVE = "aval_opcoes_cache";
// opções vêm do servidor e ficam guardadas no aparelho (funciona sem internet)
export function useAvalOpcoes() {
  const [o, setO] = useState(() => { try { return JSON.parse(localStorage.getItem(CHAVE) || "null"); } catch { return null; } });
  useEffect(() => { api.get("/avaliacao/opcoes").then((r) => { setO(r.data); localStorage.setItem(CHAVE, JSON.stringify(r.data)); }).catch(() => {}); }, []);
  return o;
}

const visiveis = (campos, det) => campos.filter((c) => !c.k.startsWith("sb_") && c.k !== "closet" || det.e_suite);
export const pctDetalhe = (campos, det = {}) => { const v = visiveis(campos, det).filter((c) => c.t !== "c"); return v.length ? Math.round((100 * v.filter((c) => det[c.k] !== undefined && det[c.k] !== "").length) / v.length) : 0; };

function CampoDet({ c, v, set, tid }) {
  if (c.t === "c") return <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-5 w-5" checked={!!v} onChange={(e) => set(e.target.checked)} data-testid={tid} />{c.l}</label>;
  if (c.t === "l") return <label className="block text-xs font-semibold text-muted-foreground">{c.l}<select className="mt-1 h-10 w-full rounded-md border bg-card px-2 text-sm text-foreground" value={v || ""} onChange={(e) => set(e.target.value)} data-testid={tid}><option value="">—</option>{c.o.map((x) => <option key={x}>{x}</option>)}</select></label>;
  return <label className="block text-xs font-semibold text-muted-foreground">{c.l}<input type={c.t === "n" ? "number" : "text"} inputMode={c.t === "n" ? "decimal" : undefined} className="mt-1 h-10 w-full rounded-md border bg-card px-2 text-sm text-foreground" value={v ?? ""} onChange={(e) => set(e.target.value)} data-testid={tid} /></label>;
}

export function Grade({ campos, det = {}, set, testid }) {
  return <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{visiveis(campos, det).map((c) => <CampoDet key={c.k} c={c} v={det[c.k]} set={(v) => set({ ...det, [c.k]: v })} tid={`${testid}-${c.k}`} />)}</div>;
}

// botão DETALHAR (▼) da linha do ambiente
export function DetalharAmbiente({ k, det, set, testid }) {
  const o = useAvalOpcoes();
  const [open, setOpen] = useState(false);
  if (!o) return null;
  const campos = [...o.comum, ...(o.por_comodo[k] || [])];
  const pct = pctDetalhe(campos, det);
  return (
    <div className="w-full">
      <button type="button" onClick={() => setOpen(!open)} className="inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold" data-testid={`${testid}-detalhar`}>
        {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}DETALHAR <span className={pct ? "text-emerald-700" : "text-muted-foreground"} data-testid={`${testid}-pct`}>Detalhes {pct}%</span></button>
      {open && <div className="mt-2 space-y-2 rounded-lg border bg-secondary/40 p-3" data-testid={`${testid}-painel`}>
        <Grade campos={campos} det={det || {}} set={set} testid={testid} />
        <input className="h-10 w-full rounded-md border px-2 text-sm" placeholder="Observação deste ambiente" value={(det || {}).obs || ""} onChange={(e) => set({ ...(det || {}), obs: e.target.value })} data-testid={`${testid}-obs`} />
      </div>}
    </div>);
}

export function ItensGerais({ d, mudar, Fotos, zoom }) {
  const o = useAvalOpcoes();
  if (!o) return null;
  const g = d.gerais || {};
  const pr = d.problemas || {};
  const ap = /apart/i.test(d.tipo || "") || g.andar || g.condominio;
  const campos = o.gerais.filter((c) => ap || !["andar", "elevador", "condominio", "portaria", "areas_comuns"].includes(c.k));
  return (
    <div className="space-y-3" data-testid="ficha-itens-gerais">
      <Grade campos={campos} det={g} set={(v) => mudar({ gerais: v })} testid="ficha-gerais" />
      <div className="rounded-lg border-2 border-red-200 p-3" data-testid="ficha-problemas"><p className="mb-2 text-sm font-bold text-red-700">PROBLEMAS ENCONTRADOS</p>
        <div className="flex flex-wrap gap-3">{o.problemas.map(([k, l]) => <label key={k} className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-5 w-5" checked={!!pr[k]} onChange={(e) => mudar({ problemas: { ...pr, [k]: e.target.checked } })} data-testid={`ficha-problema-${k}`} />{l}</label>)}</div>
        <input className="mt-2 h-10 w-full rounded-md border px-2 text-sm" placeholder="Observação dos problemas" value={pr.obs || ""} onChange={(e) => mudar({ problemas: { ...pr, obs: e.target.value } })} data-testid="ficha-problemas-obs" />
        <div className="mt-2"><Fotos lista={pr.fotos} set={(fotos) => mudar({ problemas: { ...pr, fotos } })} zoom={zoom} testid="ficha-problemas" /></div>
      </div>
    </div>);
}

// Configurações → Avaliação → Opções
export function OpcoesAvaliacaoCfg() {
  const o = useAvalOpcoes();
  const [ls, setLs] = useState(null);
  useEffect(() => { if (o && !ls) setLs(Object.fromEntries(Object.entries(o.listas).map(([k, v]) => [k, v.join("\n")]))); }, [o]); // eslint-disable-line
  if (!o || !ls) return null;
  const NOMES = { piso: "Piso", parede: "Parede", teto: "Teto/forro", esquadria: "Esquadrias/janelas", estado: "Estado do ambiente", bancada_banho: "Bancada (banheiro)", bancada_coz: "Bancada (cozinha/gourmet)" };
  const salvar = () => api.put("/avaliacao/opcoes", { listas: Object.fromEntries(Object.entries(ls).map(([k, v]) => [k, v.split("\n")])) }).then((r) => { localStorage.setItem(CHAVE, JSON.stringify({ ...o, listas: r.data })); toast.success("Opções salvas"); }).catch((e) => toast.error(errMsg(e)));
  return (
    <div className="space-y-3" data-testid="aval-opcoes-cfg">
      <p className="text-sm text-muted-foreground">Uma opção por linha. As listas aparecem no DETALHAR dos ambientes da ficha de avaliação.</p>
      <div className="grid gap-3 md:grid-cols-3">{Object.keys(NOMES).map((k) => <label key={k} className="text-xs font-semibold">{NOMES[k]}<textarea rows={8} disabled={!o.pode_editar} className="mt-1 w-full rounded-md border p-2 text-sm" value={ls[k]} onChange={(e) => setLs({ ...ls, [k]: e.target.value })} data-testid={`aval-opcoes-${k}`} /></label>)}</div>
      {o.pode_editar && <button type="button" className="rounded-full bg-primary px-4 py-2 text-sm font-semibold text-white" onClick={salvar} data-testid="aval-opcoes-salvar">Salvar opções</button>}
    </div>);
}
