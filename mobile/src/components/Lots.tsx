import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { ArrowDownRight, ArrowUpRight, BellRing, FileSignature, Hourglass, Timer } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { brl, fmtDate, hoursLeft } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Input, Select, Sheet } from "@/src/ui";
import { toast } from "@/src/toast";

export function ResBadge({ r, color = C.warning }: { r: any; color?: string }) {
  if (!r) return null;
  const [Icon, txt] = r.status === "pendente" ? [Hourglass, "aguardando gerente"] : r.tipo === "contrato" ? [FileSignature, "contrato emitido"] : [Timer, `vence em ${Math.max(hoursLeft(r.expires_at), 0)}h`];
  return <View style={st.res}><Icon size={12} color={color} /><Text style={[st.resTxt, { color }]}>{txt as string}</Text></View>;
}

export function PrecoBadge({ l }: { l: any }) {
  if (!(l.preco_tabela_id && l.preco_tabela_id === l.tabela_id && l.preco_anterior != null)) return null;
  const up = l.valor_final > l.preco_anterior;
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  const c = up ? C.error : C.success;
  return <View style={st.res} testID={`preco-alterado-${l.quadra}-${l.lote}`}><Icon size={12} color={c} /><Text style={[st.resTxt, { color: c }]}>antes {brl(l.preco_anterior)}</Text></View>;
}

export function AvisoTabela({ lid, org, autoOpen }: { lid: string; org: string; autoOpen?: boolean }) {
  const [a, setA] = useState<any>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    setA(null);
    if (lid) api.get("/avisos-tabela", { loteamento_id: lid }).then((d) => { setA(d); if (autoOpen && d) setOpen(true); }).catch(() => {});
  }, [lid, autoOpen]);
  if (!a || (!a.resumo.mudou && !a.resumo.saiu && (a.versao === 1 || !a.resumo.novos))) return null;
  const r = a.resumo;
  return (
    <>
      <View style={st.banner} testID="aviso-tabela-banner">
        <View style={st.bannerRow}><BellRing size={16} color={C.onAccentSoft} />
          <Text style={st.bannerTxt}>Tabela v{a.versao} em vigor desde {fmtDate(a.vigencia_inicio)}: <Text style={st.b} testID="aviso-tabela-mudou">{r.mudou}</Text> lote(s) mudaram de preço{r.novos ? `, ${r.novos} novo(s)` : ""}{r.saiu ? `, ${r.saiu} saíram` : ""}.</Text>
        </View>
        <Btn small variant="outline" label="Ver mudanças" onPress={() => setOpen(true)} testID="aviso-tabela-ver-btn" />
      </View>
      <Sheet visible={open} onClose={() => setOpen(false)} title={`O que mudou na tabela v${a.versao}`} testID="aviso-tabela-dialog">
        {a.mudou.length ? a.mudou.map((m: any) => {
          const [q, l] = m.lote.split("|");
          const up = m.para > m.de;
          return (
            <View key={m.lote} style={st.row} testID={`aviso-row-${q}-${l}`}>
              <Text style={st.cell}>{org} {q} / Lote {l}</Text>
              <View style={{ alignItems: "flex-end" }}>
                <Text style={st.old}>{brl(m.de)}</Text>
                <Text style={st.b}>{brl(m.para)}</Text>
                <Text style={[st.resTxt, { color: up ? C.error : C.success }]}>{up ? "▲" : "▼"} {(((m.para - m.de) / (m.de || 1)) * 100).toFixed(1).replace(".", ",")}%</Text>
              </View>
            </View>
          );
        }) : <Text style={st.cell}>Nenhum lote mudou de preço nesta tabela.</Text>}
        {a.novos.length > 0 && <Text style={st.cell}><Text style={st.b}>Novos: </Text>{a.novos.map((k: string) => k.replace("|", "/")).join(", ")}</Text>}
        {a.saiu.length > 0 && <Text style={st.cell}><Text style={st.b}>Saíram da tabela: </Text>{a.saiu.map((k: string) => k.replace("|", "/")).join(", ")}</Text>}
      </Sheet>
    </>
  );
}

export function ReservarSheet({ lot, open, onClose, clientes }: { lot: any; open: boolean; onClose: (ok: boolean) => void; clientes: any[] }) {
  const [cid, setCid] = useState("");
  const [obs, setObs] = useState("");
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try {
      const d = await api.post("/reservas", { lote_id: lot.id, cliente_id: cid, observacao: obs });
      toast.success(d.tipo === "extra" ? "Limite atingido: reserva extra enviada para aprovação do gerente" : "Lote reservado");
      setCid(""); setObs("");
      onClose(true);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Sheet visible={open} onClose={() => onClose(false)} title={`Reservar ${lot?.quadra} / Lote ${lot?.lote}`} testID="reservar-dialog">
      <Select label="Cliente" value={cid} onChange={setCid} options={clientes.map((c) => ({ value: c.id, label: c.nome }))} testID="reservar-cliente-select" />
      <Input label="Observação" value={obs} onChange={setObs} testID="reservar-obs-input" />
      <Btn label="Confirmar reserva" onPress={go} disabled={!cid} loading={busy} testID="reservar-confirm-btn" />
    </Sheet>
  );
}

const st = StyleSheet.create({
  res: { flexDirection: "row", alignItems: "center", gap: 3, marginTop: 3 },
  resTxt: { fontFamily: F.bodyBold, fontSize: 10.5 },
  banner: { backgroundColor: C.accentSoft, borderColor: C.accent, borderWidth: 1, borderRadius: 16, padding: 12, gap: 10 },
  bannerRow: { flexDirection: "row", gap: 8, alignItems: "flex-start" },
  bannerTxt: { flex: 1, fontFamily: F.body, fontSize: 13, color: C.onAccentSoft, lineHeight: 19 },
  b: { fontFamily: F.bodyBold, color: C.onSurface },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 8 },
  cell: { fontFamily: F.body, fontSize: 14, color: C.onSurfaceSecondary, flexShrink: 1 },
  old: { fontFamily: F.body, fontSize: 12, color: C.muted, textDecorationLine: "line-through" },
});

