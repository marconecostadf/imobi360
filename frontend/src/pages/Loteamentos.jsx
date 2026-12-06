import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, Plus } from "lucide-react";
import { toast } from "sonner";
import { api, brl, fileUrl, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { LeadsMantidos } from "@/components/RodadaCrm";

const MOTORES = [{ value: "botanico", label: "Botânico (GRUPOCAP)" }, { value: "reserva_vale", label: "Reserva do Vale" }, { value: "unique", label: "Unique (URBA)" }, { value: "casas_vale", label: "Casas do Vale (casas)" }, { value: "padrao", label: "Sem regras (a definir)" }];

function LotCard({ l, subs }) {
  const st = l.stats || {};
  return (
    <Link to={`/loteamentos/${l.id}`} className="tile rise block overflow-hidden rounded-xl border bg-card" data-testid={`loteamento-card-${l.id}`}>
      <div className="relative h-36 bg-gradient-to-br from-emerald-800 to-emerald-950">
        {l.foto_principal_id && <img src={fileUrl(l.foto_principal_id)} alt="" className="h-full w-full object-cover" />}
        <span className="absolute left-3 top-3 rounded-full bg-black/40 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur">{l.organizacao}</span>
      </div>
      <div className="p-4">
        <h3 className="font-display text-lg font-semibold leading-tight">{l.nome}</h3>
        <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground"><MapPin className="h-3 w-3" />{l.cidade}/{l.uf} · {l.loteadora || l.proprietaria || "—"}</p>
        {subs.length > 0 ? (
          <p className="mt-3 text-sm">Subdivisões: {subs.map((s) => s.nome).join(", ")}</p>
        ) : l.tabela_vigente ? (
          <>
            <p className="mt-3 text-sm">a partir de <b className="tabular">{brl(l.minimos?.a_partir_de)}</b></p>
            <div className="mt-2 flex gap-2 text-[11px] font-semibold">
              <span className="st-disponivel rounded-full border px-2 py-0.5">{st.disponivel} disp.</span>
              <span className="st-reservado rounded-full border px-2 py-0.5">{st.reservado} res.</span>
              <span className="st-vendido rounded-full border px-2 py-0.5">{st.vendido} vend.</span>
            </div>
          </>
        ) : <p className="mt-3 text-sm text-muted-foreground">Sem lotes disponíveis no momento.</p>}
      </div>
    </Link>
  );
}

export default function Loteamentos() {
  const { can } = useAuth();
  const [items, setItems] = useState([]);
  const [desat, setDesat] = useState(false);
  const mantidos = new URLSearchParams(window.location.search).get("mantidos");
  const [mant, setMant] = useState(mantidos);
  const [dlg, setDlg] = useState(false);
  const [f, setF] = useState({ nome: "", motor: "padrao", organizacao: "Quadra", parent_id: "" });
  const load = () => api.get("/loteamentos", { params: desat ? { desativados: true } : {} }).then((r) => setItems(r.data));
  useEffect(() => { load(); }, [desat]); // eslint-disable-line
  const roots = items.filter((l) => !l.parent_id);
  const create = async () => {
    try { await api.post("/loteamentos", { ...f, parent_id: f.parent_id || null }); toast.success("Produto salvo com sucesso"); setDlg(false); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div data-testid="loteamentos-page">
      <PageHead title="Produtos" sub="Produtos (empreendimentos parceiros), subdivisões e regras comerciais.">
        {can("loteamentos.gerenciar") && <Button className="rounded-full" onClick={() => setDlg(true)} data-testid="loteamento-new-btn"><Plus className="mr-1 h-4 w-4" /> Novo produto</Button>}
      </PageHead>
      <div className="mb-4 flex gap-2">{[[false, "Produtos ativos"], [true, "Produtos desativados"]].map(([v, t]) => <button key={t} onClick={() => setDesat(v)} className={`rounded-full border px-3 py-1 text-sm font-semibold ${desat === v ? "bg-primary text-white" : "bg-card"}`} data-testid={`produtos-aba-${v ? "desativados" : "ativos"}`}>{t}</button>)}</div>
      {desat && !items.length && <p className="text-sm text-muted-foreground" data-testid="produtos-desativados-vazio">Nenhum produto desativado.</p>}
      {mant && <LeadsMantidos eid={mant} onClose={() => setMant(null)} />}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {roots.map((l) => <LotCard key={l.id} l={l} subs={items.filter((s) => s.parent_id === l.id)} />)}
      </div>
      {roots.filter((r) => items.some((s) => s.parent_id === r.id)).map((r) => (
        <div key={r.id} className="mt-10">
          <h2 className="mb-4 font-display text-xl font-semibold">{r.nome} — subdivisões</h2>
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{items.filter((s) => s.parent_id === r.id).map((s) => <LotCard key={s.id} l={s} subs={[]} />)}</div>
        </div>
      ))}
      <Dialog open={dlg} onOpenChange={setDlg}>
        <DialogContent>
          <DialogHeader><DialogTitle>Novo produto / subdivisão</DialogTitle></DialogHeader>
          <div className="grid gap-4">
            <TextField label="Nome" value={f.nome} onChange={(v) => setF({ ...f, nome: v })} testid="new-lot-nome" />
            <NativeSelect label="Motor de cálculo" value={f.motor} onChange={(v) => setF({ ...f, motor: v })} options={MOTORES} testid="new-lot-motor" />
            <NativeSelect label="Organização" value={f.organizacao} onChange={(v) => setF({ ...f, organizacao: v })} options={["Quadra", "Conjunto", "Condomínio"]} testid="new-lot-org" />
            <NativeSelect label="Subdivisão de" value={f.parent_id} onChange={(v) => setF({ ...f, parent_id: v })} options={roots.filter((r) => items.some((s) => s.parent_id === r.id) || !r.tabela_vigente).map((r) => ({ value: r.id, label: r.nome }))} placeholder="(nenhum — produto principal)" testid="new-lot-parent" />
            <p className="text-xs text-muted-foreground">Para um empreendimento com partes de tabela própria (ex.: Unique One e Unique Two), crie primeiro o produto principal (ex.: Unique) e depois as subdivisões. Também dá para colocar um produto já cadastrado como subdivisão na tela do produto principal.</p>
          </div>
          <DialogFooter><Button onClick={create} disabled={!f.nome} data-testid="new-lot-save">Criar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export { MOTORES };
