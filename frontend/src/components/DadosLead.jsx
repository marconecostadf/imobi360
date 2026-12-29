import { useRef, useState } from "react";
import { Lock } from "lucide-react";
import { api, maskPhone } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Field, NativeSelect, TextField } from "@/components/Kit";
import { useOrigens } from "@/components/OrigensCfg";

/** Nome, interesse (produto) e origem do lead, corrigidos na própria tela de distribuir/redistribuir/transferir. Só com 1 lead.
 *  Nada é salvo aqui: `mudancas()` vai junto no envio, e o servidor grava só se a distribuição passar. */
export function useDadosLead() {
  const [base, setBase] = useState(null);
  const [f, setF] = useState({});
  const [ints, setInts] = useState([]);
  const n = useRef(0);
  const carregar = async (ids) => {
    const k = ++n.current;
    setBase(null);
    if (ids.length !== 1) return;
    try {
      const [l, i] = await Promise.all([api.get(`/leads/${ids[0]}`), api.get("/interesses")]);
      if (k !== n.current) return;
      setInts(i.data); setF({ nome: l.data.nome || "", interesse_id: l.data.interesse?.id || "", origem: l.data.origem || "" }); setBase(l.data);
    } catch { /* sem os dados, a distribuição segue como antes */ }
  };
  const mudancas = () => {
    if (!base) return null;
    const m = {};
    if (f.nome.trim() !== (base.nome || "")) m.nome = f.nome;
    if (f.interesse_id && f.interesse_id !== (base.interesse?.id || "")) m.interesse_id = f.interesse_id;
    if (f.origem && f.origem !== (base.origem || "")) m.origem = f.origem;
    return Object.keys(m).length ? m : null;
  };
  const mudouInteresse = base && f.interesse_id && f.interesse_id !== base.interesse?.id;
  const produtoId = !base ? null : mudouInteresse ? ints.find((i) => i.id === f.interesse_id)?.produto_id || "imoveis" : base.produto?.id;
  return { base, f, setF, ints, carregar, mudancas, produtoId, ok: !base || !!f.nome.trim() };
}

export function DadosLead({ dl, onInteresse }) {
  const { user } = useAuth();
  const { base, f, setF, ints } = dl;
  const origens = useOrigens(base?.origem);
  if (!base) return null;
  const podeOrigem = ["GERENTE", "DIRETOR", "ADMIN"].includes(user?.role);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  return (
    <div className="grid gap-3 rounded-lg border p-3 sm:grid-cols-2" data-testid="dados-lead">
      <p className="text-xs text-muted-foreground sm:col-span-2" data-testid="dados-lead-resumo">{maskPhone(base.telefone)} · {base.corretor_nome ? <>hoje com <b>{base.corretor_nome}</b></> : "sem corretor"}</p>
      <TextField className="sm:col-span-2" label="Nome" value={f.nome} onChange={(v) => s("nome")(v.toUpperCase())} testid="dados-lead-nome" />
      <NativeSelect label="Interesse" value={f.interesse_id} onChange={(v) => { if (!v) return; s("interesse_id")(v); onInteresse?.(v); }} placeholder="Selecione…"
        options={ints.filter((i) => i.ativo || i.id === base.interesse?.id).map((i) => ({ value: i.id, label: i.nome }))} testid="dados-lead-interesse" />
      {podeOrigem ? <NativeSelect label="Origem" value={f.origem} onChange={(v) => { if (v) s("origem")(v); }} options={origens} testid="dados-lead-origem" />
        : <Field label="Origem"><p className="flex min-h-9 items-center gap-1 text-sm" data-testid="dados-lead-origem-bloqueada"><Lock className="h-4 w-4 shrink-0" />{base.origem || "—"} <span className="text-[11px] text-muted-foreground">(só Gerente, Diretor e Administrador alteram)</span></p></Field>}
    </div>
  );
}
