import { useCallback, useRef } from "react";
import { Text, View } from "react-native";
import { useRouter } from "expo-router";
import { UserPlus } from "lucide-react-native";
import { useAuth } from "@/src/auth";
import { useClienteCriado } from "@/src/hooks";
import { C } from "@/src/theme";
import { Btn, Select } from "@/src/ui";

const dig = (x?: string) => (x || "").replace(/\D/g, "");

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
      <Select label={label} value={value} onChange={onChange} options={opts} placeholder={placeholder} searchable searchPlaceholder="Buscar por nome, CPF ou telefone" testID={testID} />
      {!!value?.startsWith("lead:") && <Text style={{ fontSize: 11, color: "#92400e" }} testID={`${testID}-lead-aviso`}>Lead selecionado: ao emitir a proposta ele vira cliente na hora, com os dados já cadastrados.</Text>}
      {novo && can("pessoas.editar") && <Btn small variant="outline" label="Novo cliente" icon={<UserPlus size={15} color={C.onSurface} />} onPress={abrirNovo} testID={`${testID}-novo`} style={{ alignSelf: "flex-start" }} />}
    </View>
  );
}
