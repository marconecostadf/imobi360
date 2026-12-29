import { useRef, useState } from "react";
import { View } from "react-native";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { maskPhone } from "@/src/format";
import { Input, P, Select } from "@/src/ui";
import { useOrigens } from "@/src/components/EquipeCfg";

/** Espelha frontend/src/components/DadosLead.jsx: nome, interesse (produto) e origem na tela de distribuir/transferir (1 lead).
 *  Nada é salvo aqui: `mudancas()` vai junto no envio. */
export function useDadosLead() {
  const [base, setBase] = useState<any>(null);
  const [f, setF] = useState<any>({});
  const [ints, setInts] = useState<any[]>([]);
  const n = useRef(0);
  const carregar = async (ids: string[]) => {
    const k = ++n.current;
    setBase(null);
    if (ids.length !== 1) return;
    try {
      const [l, i] = await Promise.all([api.get(`/leads/${ids[0]}`), api.get("/interesses")]);
      if (k !== n.current) return;
      setInts(i); setF({ nome: l.nome || "", interesse_id: l.interesse?.id || "", origem: l.origem || "" }); setBase(l);
    } catch { /* sem os dados, a distribuição segue como antes */ }
  };
  const mudancas = () => {
    if (!base) return null;
    const m: any = {};
    if (f.nome.trim() !== (base.nome || "")) m.nome = f.nome;
    if (f.interesse_id && f.interesse_id !== (base.interesse?.id || "")) m.interesse_id = f.interesse_id;
    if (f.origem && f.origem !== (base.origem || "")) m.origem = f.origem;
    return Object.keys(m).length ? m : null;
  };
  const mudouInteresse = base && f.interesse_id && f.interesse_id !== base.interesse?.id;
  const produtoId = !base ? null : mudouInteresse ? ints.find((i) => i.id === f.interesse_id)?.produto_id || "imoveis" : base.produto?.id;
  return { base, f, setF, ints, carregar, mudancas, produtoId, ok: !base || !!f.nome.trim() };
}

export function DadosLead({ dl }: { dl: ReturnType<typeof useDadosLead> }) {
  const { user } = useAuth();
  const { base, f, setF, ints } = dl;
  const origens = useOrigens(base?.origem);
  if (!base) return null;
  const podeOrigem = ["GERENTE", "DIRETOR", "ADMIN"].includes(user?.role || "");
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  return (
    <View style={{ gap: 8 }} testID="dados-lead">
      <P muted testID="dados-lead-resumo">{maskPhone(base.telefone)} · {base.corretor_nome ? `hoje com ${base.corretor_nome}` : "sem corretor"}</P>
      <Input label="Nome" value={f.nome} onChange={(v) => sv("nome")(v.toUpperCase())} autoCapitalize="characters" testID="dados-lead-nome" />
      <Select label="Interesse" value={f.interesse_id} onChange={(v) => { if (v) sv("interesse_id")(v); }} placeholder="Selecione…"
        options={ints.filter((i) => i.ativo || i.id === base.interesse?.id).map((i) => ({ value: i.id, label: i.nome }))} testID="dados-lead-interesse" />
      {podeOrigem ? <Select label="Origem" value={f.origem} onChange={(v) => { if (v) sv("origem")(v); }} options={origens} testID="dados-lead-origem" />
        : <P testID="dados-lead-origem-bloqueada">🔒 Origem: {base.origem || "—"} (só Gerente, Diretor e Administrador alteram)</P>}
    </View>
  );
}
