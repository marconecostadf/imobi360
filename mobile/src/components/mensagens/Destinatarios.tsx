import { useMemo, useState } from "react";
import { Text, TextInput, View } from "react-native";
import { C } from "@/src/theme";
import { Chip, Select, s } from "@/src/ui";
import { PERFIS, toggle } from "./consts";
import { st } from "./styles";

export type Listas = { pessoas: { id: string; nome: string; busca?: string }[]; usuarios: any[]; loteamentos: any[]; etapas: any[]; motivos: string[]; cidades: string[] };

const norm = (x: string) => (x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const FILTROS_CLI: [string, string][] = [["produto", "Produto de interesse"], ["situacao_crm", "Situação no CRM"], ["corretor_id", "Corretor responsável"], ["cidade", "Cidade"], ["motivo_encerramento", "Lead encerrado por motivo"], ["loteamento_comprado", "Comprou o loteamento"]];

/** Destinatários: todos, específicos (busca + seleção) ou filtros (perfil/equipe; filtros de clientes escolhidos de listas). */
export function Destinatarios({ m, setM, listas, proprio }: { m: any; setM: (m: any) => void; listas: Listas; proprio: boolean }) {
  const d = m.destinatarios || {};
  const sd = (k: string, v: any) => setM({ ...m, destinatarios: { ...d, [k]: v } });
  const eq = m.publico === "equipe";
  const [q, setQ] = useState("");
  const lista = useMemo(() => {
    const t = norm(q), dq = q.replace(/\D/g, "");
    return listas.pessoas.filter((o) => !q || norm(o.nome).includes(t) || (!!dq && (o.busca || "").includes(dq)));
  }, [listas.pessoas, q]);
  const opts: Record<string, { value: string; label: string }[]> = {
    produto: listas.loteamentos.map((l) => ({ value: l.id, label: l.nome })), loteamento_comprado: listas.loteamentos.map((l) => ({ value: l.id, label: l.nome })),
    situacao_crm: listas.etapas.map((e) => ({ value: e.id, label: e.nome })), motivo_encerramento: listas.motivos.map((x) => ({ value: x, label: x })),
    corretor_id: listas.usuarios.filter((u) => u.role !== "ADMIN").map((u) => ({ value: u.id, label: u.name })), cidade: listas.cidades.map((c) => ({ value: c, label: c })),
  };
  const f = d.filtros || {};
  return (
    <View style={st.gap}>
      <Select label="Enviar para" value={d.modo} allowEmpty={false} onChange={(v) => setM({ ...m, destinatarios: { modo: v } })} testID="msg-dest-modo"
        options={[{ value: "todos", label: eq ? "Todos os corretores" : "Todos os clientes" }, { value: "especificos", label: eq ? "Corretores específicos" : "Clientes específicos" }, { value: "filtro", label: eq ? "Por perfil / equipe" : "Por filtros" }]} />
      {d.modo === "especificos" && (
        <View style={st.gap} testID="msg-dest-ids">
          <TextInput placeholder={eq ? "Buscar pelo nome…" : "Buscar por nome, CPF ou telefone"} placeholderTextColor={C.muted} value={q} onChangeText={setQ} style={[s.input]} testID="msg-dest-busca" />
          <Text style={[s.p, s.muted]}>{(d.ids || []).length} selecionado(s)</Text>
          <View style={st.wrap}>{lista.slice(0, 60).map((o) => <Chip key={o.id} label={o.nome} active={(d.ids || []).includes(o.id)} onPress={() => sd("ids", toggle(d.ids, o.id))} testID={`msg-dest-id-${o.id}`} />)}</View>
          {lista.length > 60 && <Text style={[s.p, s.muted]}>Mostrando 60 de {lista.length}; refine a busca.</Text>}
        </View>
      )}
      {d.modo === "filtro" && eq && (
        <View style={st.gap}>
          <Text style={s.label}>Perfis</Text>
          <View style={st.wrap} testID="msg-dest-perfis">{PERFIS.map((p) => <Chip key={p} label={p} active={(d.perfis || []).includes(p)} onPress={() => sd("perfis", toggle(d.perfis, p))} testID={`msg-dest-perfil-${p}`} />)}</View>
          <Select label="Equipe de (gerente / supervisor)" value={d.equipe_de || ""} placeholder="Qualquer equipe" onChange={(v) => sd("equipe_de", v || undefined)} testID="msg-dest-equipe"
            options={listas.usuarios.filter((u) => ["GERENTE", "SUPERVISOR"].includes(u.role)).map((u) => ({ value: u.id, label: `${u.name} · ${u.role}` }))} />
        </View>
      )}
      {d.modo === "filtro" && !eq && FILTROS_CLI.filter(([k]) => !(proprio && k === "corretor_id")).map(([k, l]) => (
        <Select key={k} label={l} value={f[k] || ""} placeholder="Todos" options={opts[k]} onChange={(v) => sd("filtros", { ...f, [k]: v })} testID={`msg-filtro-${k}`} />
      ))}
      {!eq && <Text style={[s.p, s.muted]}>Só recebem os clientes que aceitam receber mensagens promocionais.</Text>}
    </View>
  );
}
