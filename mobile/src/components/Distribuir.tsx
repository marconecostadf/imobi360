import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { Btn, Chip, Chips, Input, Select, confirm } from "@/src/ui";
import { toast } from "@/src/toast";
import { DadosLead, useDadosLead } from "@/src/components/DadosLead";

// Espelha frontend/src/components/Distribuir.jsx: roleta (inclui a Roleta do Plantão) ou atribuição direta a um corretor.
export const nomeRoleta = (r: any) => `${r.nome}${r.tipo === "plantao" ? " (Roleta do Plantão)" : ""}`;
export const distribuicaoOk = (v: any) => v.modo === "auto" || (v.modo === "roleta" && !!v.roleta_id) || (v.modo === "direto" && !!v.corretor_id);

export function EscolhaDistribuicao({ value, onChange, auto = false }: { value: any; onChange: (v: any) => void; auto?: boolean }) {
  const [rs, setRs] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [busca, setBusca] = useState("");
  useEffect(() => {
    api.get("/roletas").then((r: any[]) => setRs(r.filter((x) => x.status === "ativa"))).catch(() => {});
    api.get("/leads-corretores").then(setCors).catch(() => {});
  }, []);
  const modos = [...(auto ? [["auto", "Automático"]] : []), ["roleta", "Roleta"], ["direto", "Corretor direto"]];
  const lista = cors.filter((c) => c.name.toLowerCase().includes(busca.trim().toLowerCase()));
  return (
    <View style={{ gap: 8 }} testID="distribuicao-escolha">
      <Chips>{modos.map(([k, l]) => <Chip key={k} label={l} active={value.modo === k} onPress={() => onChange({ ...value, modo: k })} testID={`distribuicao-modo-${k}`} />)}</Chips>
      {value.modo === "roleta" && <Select label="Roleta" value={value.roleta_id || ""} onChange={(v) => onChange({ ...value, roleta_id: v })} placeholder="Escolha a roleta…"
        options={rs.map((r) => ({ value: r.id, label: nomeRoleta(r) }))} testID="distribuicao-roleta-select" />}
      {value.modo === "direto" && <>
        <Input label="Buscar corretor pelo nome" value={busca} onChange={setBusca} testID="distribuicao-busca" />
        <View style={st.lista} testID="distribuicao-corretores">
          {lista.slice(0, 40).map((c) => (
            <Pressable key={c.id} onPress={() => onChange({ ...value, corretor_id: c.id })} style={[st.item, value.corretor_id === c.id && st.on]} testID={`distribuicao-corretor-${c.id}`}>
              <Text style={[st.t, value.corretor_id === c.id && { color: C.brandPrimary }]}>{c.name}</Text>
            </Pressable>
          ))}
          {!lista.length && <Text style={st.sub}>Nenhum corretor encontrado.</Text>}
        </View>
        <Text style={st.sub}>Vai direto para o corretor, sem passar pela roleta (não altera a ordem do rodízio).</Text>
      </>}
    </View>
  );
}

/** Bloco de distribuição de 1 ou vários leads (somente quem tem "leads.distribuir"). */
export function DistribuirBox({ ids, onDone, testID = "distribuir-box", rev = "" }: { ids: string[]; onDone: () => void; testID?: string; rev?: string }) {
  const { can } = useAuth();
  const [v, setV] = useState<any>({ modo: "roleta" });
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState(false);
  const dl = useDadosLead();
  const pode = can("leads.distribuir");
  const chave = ids.join(",");
  useEffect(() => { if (pode) dl.carregar(ids); }, [chave, rev, pode]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!pode) return null;
  const enviar = async (confirmar = false): Promise<void> => {
    setBusy(true);
    const dados = dl.mudancas();
    try {
      if (v.modo === "roleta") {
        const d = await api.post("/leads/enviar-roleta", { lead_ids: ids, roleta_id: v.roleta_id, motivo, dados });
        const of = d.enviados.filter((x: any) => x.ofertado_a);
        toast.success(ids.length === 1 ? (of.length ? `Ofertado a ${of[0].ofertado_a} (${d.roleta})` : `Lead aguardando distribuição na roleta ${d.roleta}`) : `${ids.length} lead(s) enviados à roleta ${d.roleta}`);
      } else {
        const d = await api.post("/leads/atribuir", { lead_ids: ids, corretor_id: v.corretor_id, confirmar_excecao: confirmar, motivo, dados });
        toast.success(`${d.atribuidos} lead(s) atribuído(s) direto ao corretor`);
      }
      setV({ modo: "roleta" }); setMotivo(""); dl.carregar(ids); onDone();
    } catch (e: any) {
      if (e?.status === 409 && e?.detail?.code === "produto_nao_atendido") {
        setBusy(false);
        if (await confirm("Atenção", `${e.detail.message}. Atribuir mesmo assim? A exceção ficará registrada com o seu nome.`)) return enviar(true);
      } else toast.error(errMsg(e));
    } finally { setBusy(false); }
  };
  return (
    <View style={{ gap: 8 }} testID={testID}>
      <Text style={st.h}>{dl.base?.corretor_id ? "Redistribuir" : "Distribuir"} {ids.length === 1 ? "lead" : `${ids.length} lead(s)`}</Text>
      <DadosLead dl={dl} />
      <EscolhaDistribuicao value={v} onChange={setV} />
      <Input value={motivo} onChange={setMotivo} placeholder="Motivo (opcional)" testID="distribuir-motivo" />
      <Btn label={v.modo === "direto" ? "Atribuir" : "Enviar para a roleta"} onPress={() => enviar(false)} loading={busy} disabled={!ids.length || !distribuicaoOk(v) || !dl.ok} testID="distribuir-confirmar" />
    </View>
  );
}

const st = StyleSheet.create({
  lista: { borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 4, gap: 2 },
  item: { paddingVertical: 9, paddingHorizontal: 10, borderRadius: 8 },
  on: { backgroundColor: "#ECFDF5" },
  t: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  h: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
});
