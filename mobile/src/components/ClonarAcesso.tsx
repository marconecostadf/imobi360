import { useState } from "react";
import { Text } from "react-native";
import { api, errMsg } from "@/src/api";
import { Btn, Chip, Chips, Input, P, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Sempre LEVANDO: origem = usuário/perfil onde o botão está; destino escolhido aqui.
export function LevarAcessoSheet({ origem, users, url, onClose, onDone }: { origem: any; users: any[]; url: string; onClose: () => void; onDone?: () => void }) {
  const [sel, setSel] = useState<string[]>([]);
  const [q, setQ] = useState("");
  if (!origem) return null;
  const alvos = users.filter((u) => u.id !== origem.id && !["ADMIN", "GERENTE_ADM"].includes(u.role) && !u.pending && (!q || u.name.toLowerCase().includes(q.toLowerCase())));
  const go = async () => {
    if (!(await confirm("Clonar acesso", `Levar os acessos de "${origem.nome}" para ${sel.length} usuário(s)? As permissões atuais deles serão substituídas.`))) return;
    try { const r: any = await api.post(url, { destino_ids: sel }); toast.success(`Acesso levado para ${(r?.data ?? r).alterados} usuário(s)`); onDone?.(); onClose(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Sheet visible onClose={onClose} title={`Clonar acesso de ${origem.nome} → para…`} testID="levar-acesso-dialog">
      <P muted>Copia os acessos e licenças de {origem.nome} PARA os usuários escolhidos. Nada é trazido para {origem.nome}.</P>
      <Input label="Buscar usuário" value={q} onChange={setQ} testID="levar-acesso-busca" />
      <Chips>{alvos.map((u) => <Chip key={u.id} label={u.name} active={sel.includes(u.id)} onPress={() => setSel(sel.includes(u.id) ? sel.filter((x) => x !== u.id) : [...sel, u.id])} testID={`levar-acesso-destino-${u.id}`} />)}</Chips>
      <Btn label={`Levar acesso (${sel.length})`} disabled={!sel.length} onPress={go} testID="levar-acesso-confirmar" />
    </Sheet>
  );
}

export function ClonarPerfilSheet({ origem, nome, onClose, onDone }: { origem: string; nome: string; onClose: () => void; onDone?: () => void }) {
  const [n, setN] = useState("");
  const go = async () => {
    try { await api.post("/perfis-acesso/clonar", { origem, nome: n }); toast.success(`Perfil "${n}" criado com os acessos de ${nome}`); onDone?.(); onClose(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Sheet visible onClose={onClose} title={`Clonar perfil ${nome} → perfil novo`} testID="perfil-clonar-dialog">
      <Text style={s.p}>Os acessos de {nome} serão levados para o novo perfil. {nome} não muda.</Text>
      <Input label="Nome do novo perfil" value={n} onChange={setN} testID="perfil-clonar-nome" />
      <Btn label="Criar perfil" disabled={n.trim().length < 3} onPress={go} testID="perfil-clonar-confirmar" />
    </Sheet>
  );
}
