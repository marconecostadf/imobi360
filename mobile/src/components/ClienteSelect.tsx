import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/src/api";
import { Pressable, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import { Search, UserPlus, X } from "lucide-react-native";
import { useAuth } from "@/src/auth";
import { useClienteCriado } from "@/src/hooks";
import { C } from "@/src/theme";
import { Btn, Label, s as ui } from "@/src/ui";

const dig = (x?: string) => (x || "").replace(/\D/g, "");
const norm = (x?: string) => (x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
export const MAX_SUGESTOES = 10;
type Opt = { value: string; label: string; search?: string };

/**
 * Campo de busca de cliente: ao digitar, abre logo abaixo uma lista com até 10 clientes
 * encontrados para tocar e selecionar. Espelha BuscaCliente do frontend.
 */
export function BuscaCliente({ label, value, onChange, options, placeholder = "Buscar por nome, CPF ou telefone", vazio, testID = "busca-cliente", style }: { label?: string; value?: string | null; onChange: (v: string) => void; options: Opt[]; placeholder?: string; vazio?: string; testID?: string; style?: any }) {
  const [q, setQ] = useState("");
  const [aberto, setAberto] = useState(false);
  const atual = options.find((o) => o.value === value);
  const d = /[a-z]/i.test(q) ? "" : dig(q);
  // CPF vem mascarado na lista (LGPD): a busca por dígitos também pergunta ao servidor.
  const [ids, setIds] = useState<Set<string>>(new Set());
  useEffect(() => {
    if (d.length < 3) { setIds(new Set()); return undefined; }
    const t = setTimeout(() => api.get("/people", { q: d }).then((r: any[]) => setIds(new Set(r.map((p) => p.id)))).catch(() => {}), 250);
    return () => clearTimeout(t);
  }, [d]);
  const achados = useMemo(() => {
    if (!q) return options;
    const t = norm(q);
    return options.filter((o) => norm(o.label).includes(t) || (d.length >= 3 && ((o.search || "").includes(d) || ids.has(o.value))));
  }, [options, q, d, ids]);
  const lista = achados.slice(0, MAX_SUGESTOES);
  const fechar = () => { setAberto(false); setQ(""); };
  const escolher = (o: Opt) => { onChange(o.value); fechar(); };
  return (
    <View style={[ui.field, style]}>
      {!!label && <Label>{label}</Label>}
      <View style={ui.search}>
        <Search size={16} color={C.muted} />
        <TextInput testID={`${testID}-busca`} style={ui.searchInput} placeholderTextColor={C.muted} autoCorrect={false}
          placeholder={atual ? placeholder : vazio ? `${vazio} · ${placeholder}` : placeholder}
          value={aberto ? q : atual?.label || ""} onFocus={() => setAberto(true)} onBlur={() => setTimeout(fechar, 250)}
          onChangeText={(t) => { setQ(t); setAberto(true); }} />
        {!!value && <Pressable hitSlop={10} onPress={() => { onChange(""); fechar(); }} testID={`${testID}-limpar`}><X size={16} color={C.muted} /></Pressable>}
      </View>
      {aberto && (
        <View testID={`${testID}-lista`} style={{ marginTop: 4, borderWidth: 1, borderColor: C.border, borderRadius: 12, backgroundColor: C.surface, overflow: "hidden" }}>
          {!lista.length && <Text style={[ui.optTxt, { padding: 12, color: C.muted }]}>Nenhum cliente encontrado</Text>}
          {lista.map((o, i) => (
            <Pressable key={o.value} testID={`${testID}-opt-${i}`} onPress={() => escolher(o)} style={({ pressed }) => [{ paddingHorizontal: 12, paddingVertical: 10, borderTopWidth: i ? 1 : 0, borderTopColor: C.divider }, pressed && ui.optPressed]}>
              <Text style={[ui.optTxt, o.value === value && ui.optSel]} numberOfLines={1}>{o.label}</Text>
            </Pressable>
          ))}
          {achados.length > lista.length && <Text style={{ fontSize: 11, color: C.muted, padding: 8 }} testID={`${testID}-mais`}>Mostrando {lista.length} de {achados.length}. Digite mais do nome para refinar.</Text>}
        </View>
      )}
    </View>
  );
}

/** Opções de cliente: "Nome – CPF ***.456.789-** – (61) 9****-1234" (rotulo do backend), busca por nome, CPF ou telefone. */
export const clienteOpts = (clientes: any[], prefixo = "", valor = (c: any) => c.id) =>
  clientes.map((c) => ({ value: valor(c), label: `${prefixo}${c.rotulo || c.nome}`, search: `${dig(c.doc_numero)} ${dig(c.whatsapp)} ${dig(c.telefone)}` }));

type P = { value?: string | null; onChange: (v: string) => void; clientes: any[]; leads?: any[]; label?: string; testID?: string; placeholder?: string; novo?: boolean; style?: any };

/** Espelha frontend/src/components/ClienteSelect.jsx; "Novo cliente" abre o cadastro e volta com o cliente selecionado. */
export function ClienteSelect({ value, onChange, clientes, leads, label = "Cliente", testID = "cliente-select", placeholder = "Selecione…", novo = true, style }: P) {
  const { can } = useAuth();
  const router = useRouter();
  const esperando = useRef(false);
  useClienteCriado(useCallback((id: string) => { if (esperando.current) { esperando.current = false; onChange(id); } }, [onChange]));
  const abrirNovo = () => { esperando.current = true; router.push("/pessoa/novo?tipo=cliente&retorno=1" as any); };
  const opts = leads ? [...clienteOpts(clientes, "[Cliente] "), ...clienteOpts(leads.map((l) => ({ ...l, whatsapp: l.telefone })), "[Lead] ", (l) => `lead:${l.id}`)] : clienteOpts(clientes);
  return (
    <View style={[{ gap: 6 }, style]}>
      <BuscaCliente label={label} value={value} onChange={onChange} options={opts} vazio={placeholder === "Selecione…" ? undefined : placeholder} testID={testID} />
      {!!value?.startsWith("lead:") && <Text style={{ fontSize: 11, color: "#92400e" }} testID={`${testID}-lead-aviso`}>Lead selecionado: ao emitir a proposta ele vira cliente na hora, com os dados já cadastrados.</Text>}
      {novo && can("pessoas.editar") && <Btn small variant="outline" label="Novo cliente" icon={<UserPlus size={15} color={C.onSurface} />} onPress={abrirNovo} testID={`${testID}-novo`} style={{ alignSelf: "flex-start" }} />}
    </View>
  );
}
