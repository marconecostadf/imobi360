import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { Btn, Card, H, Input, Loading, P, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** "Documentos exigidos" do loteamento (só ADMINISTRADOR): Necessário entra no checklist; Obrigatório fica em destaque (não bloqueia a proposta). */
export function DocsExigidos({ lid }: { lid: string }) {
  const [d, setD] = useState<any>(null);
  const [novo, setNovo] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/loteamentos/${lid}/documentos-exigidos`).then(setD).catch((e) => toast.error(errMsg(e))); }, [lid]);
  if (!d) return <Loading />;
  const set = (i: number, k: string, v: any) => setD({ ...d, itens: d.itens.map((x: any, j: number) => (j === i ? { ...x, [k]: v, ...(k === "necessario" && !v ? { obrigatorio: false } : {}) } : x)) });
  const save = async () => {
    setBusy(true);
    try { await api.put(`/loteamentos/${lid}/documentos-exigidos`, { itens: d.itens }); toast.success("Documentos exigidos salvos"); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card testID="docs-exigidos">
      <H>Documentos exigidos</H>
      <P muted>Necessário = entra no checklist. Obrigatório = aparece em destaque no checklist (não bloqueia salvar nem enviar a proposta). Estados civis vazios = vale para todos. Cônjuge = também exige do cônjuge/2º proponente.</P>
      {d.itens.map((x: any, i: number) => (
        <View key={x.id || `novo-${i}`} style={st.item} testID={`docs-exig-${x.id || i}`}>
          <Text style={[s.p, s.bold]}>{x.nome}</Text>
          <Toggle label="Necessário" value={!!x.necessario} onChange={(v) => set(i, "necessario", v)} testID={`docs-exig-necessario-${x.id || i}`} />
          <Toggle label="Obrigatório" value={!!x.obrigatorio} disabled={!x.necessario} onChange={(v) => set(i, "obrigatorio", v)} testID={`docs-exig-obrigatorio-${x.id || i}`} />
          <Toggle label="Cônjuge" value={!!x.conjuge} onChange={(v) => set(i, "conjuge", v)} testID={`docs-exig-conjuge-${x.id || i}`} />
          <View style={st.ecs}>
            {d.estados.map((e: string) => {
              const on = (x.estados || []).includes(e);
              return (
                <Pressable key={e} onPress={() => set(i, "estados", on ? x.estados.filter((y: string) => y !== e) : [...(x.estados || []), e])} style={[st.ec, on && st.ecOn]} testID={`docs-exig-ec-${x.id || i}-${e}`}>
                  <Text style={[st.ecTxt, on && { color: C.brandPrimary }]}>{e}</Text>
                </Pressable>
              );
            })}
          </View>
        </View>
      ))}
      <Input label="Novo documento" value={novo} onChange={setNovo} testID="docs-exig-novo" />
      <View style={s.row}>
        <Btn style={s.flex} variant="outline" label="Adicionar" disabled={!novo.trim()} onPress={() => { setD({ ...d, itens: [...d.itens, { id: "", nome: novo.trim(), necessario: true, obrigatorio: false, estados: [], conjuge: false }] }); setNovo(""); }} testID="docs-exig-add" />
        <Btn style={s.flex} label="Salvar" onPress={save} loading={busy} testID="docs-exig-salvar" />
      </View>
    </Card>
  );
}

const st = StyleSheet.create({
  item: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 10, gap: 2 },
  ecs: { flexDirection: "row", flexWrap: "wrap", gap: 6, paddingTop: 4 },
  ec: { borderWidth: 1, borderColor: C.border, borderRadius: 999, paddingHorizontal: 10, minHeight: 32, justifyContent: "center" },
  ecOn: { borderColor: C.brandPrimary, backgroundColor: "#E8F0FB" },
  ecTxt: { fontFamily: F.bodyMed, fontSize: 12, color: C.onSurface },
});
