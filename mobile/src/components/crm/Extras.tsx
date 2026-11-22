import { useEffect, useState } from "react";
import { waNum } from "@/src/format";
import { Linking, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Card, DateInput, H, Input, Select, Sheet, TimeInput, Toggle, confirm, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { toast } from "@/src/toast";

/** "Configurar CRM" (ADMINISTRADOR): colunas + prazo de follow-up (dias), motivos de encerramento e antecedências. */
export function ConfigCRM({ cfg, onClose }: { cfg: any; onClose: (ok: boolean) => void }) {
  const [c, setC] = useState<any>({ ...cfg, motivosTxt: (cfg.motivos || []).join("\n"), descTxt: (cfg.motivos_descarte || []).join("\n") });
  const [busy, setBusy] = useState(false);
  const save = async (confirmar = false): Promise<void> => {
    setBusy(true);
    try {
      const { motivosTxt, descTxt, tipos_imovel, ...rest } = c;
      await api.put("/crm/config", { ...rest, confirmar, motivos: motivosTxt.split("\n").map((x: string) => x.trim()).filter(Boolean), motivos_descarte: descTxt.split("\n").map((x: string) => x.trim()).filter(Boolean), visita_horas_antes: Number(c.visita_horas_antes) || 0, antecipar_plantao_dias: Number(c.antecipar_plantao_dias) || 0, atraso_gerente_dias: Number(c.atraso_gerente_dias) || 0 });
      toast.success("Configuração do CRM salva"); onClose(true);
    } catch (e: any) { const d = e?.detail || e?.data?.detail; if (d?.code === "confirmar_migracao") { setBusy(false); if (await confirm("Migrar leads", d.message)) return save(true); return; } toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const setCol = (i: number, nome: string) => setC({ ...c, colunas: c.colunas.map((x: any, j: number) => (j === i ? { ...x, nome } : x)) });
  return (
    <Sheet visible onClose={() => onClose(false)} title="Configurar CRM" testID="crm-config-dialog">
      <Text style={s.label}>Colunas e prazo de follow-up (dias)</Text>
      <Text style={[s.p, s.muted]} testID="crm-cfg-fileiras-dica">Para remover, ordenar ou mudar a cor das colunas, use Configurações → Fileiras do Kanban (os leads são migrados automaticamente).</Text>
      {c.colunas.map((col: any, i: number) => (
        <View key={col.id || i} style={s.row}>
          <View style={{ flex: 2 }}><Input value={col.nome} onChange={(v) => setCol(i, v)} testID={`crm-cfg-coluna-${i}`} /></View>
          <View style={s.flex}><Input value={String(c.prazos?.[col.id] ?? "")} keyboardType="numeric" placeholder="dias" onChange={(v) => setC({ ...c, prazos: { ...c.prazos, [col.id]: v } })} testID={`crm-cfg-prazo-${col.id || i}`} /></View>
        </View>
      ))}
      <Btn small variant="outline" label="Adicionar coluna" onPress={() => setC({ ...c, colunas: [...c.colunas, { id: "", nome: "Nova coluna" }] })} testID="crm-cfg-add-coluna" />
      <Input label="Motivos de encerramento (um por linha)" value={c.motivosTxt} onChange={(v) => setC({ ...c, motivosTxt: v })} multiline testID="crm-cfg-motivos" />
      <Input label="Motivos de descarte (um por linha)" value={c.descTxt} onChange={(v) => setC({ ...c, descTxt: v })} multiline testID="crm-cfg-motivos-descarte" />
      <Input label="Lembrete de visita no dia anterior (hora)" value={c.visita_dia_anterior_hora} onChange={(v) => setC({ ...c, visita_dia_anterior_hora: v })} testID="crm-cfg-vespera" />
      <Input label="Lembrete de visita (horas antes)" keyboardType="numeric" value={String(c.visita_horas_antes ?? "")} onChange={(v) => setC({ ...c, visita_horas_antes: v })} testID="crm-cfg-horas" />
      <Input label="Antecipar follow-ups no plantão (até X dias)" keyboardType="numeric" value={String(c.antecipar_plantao_dias ?? "")} onChange={(v) => setC({ ...c, antecipar_plantao_dias: v })} testID="crm-cfg-antecipar" />
      <Input label="Avisar gerente após X dias de atraso" keyboardType="numeric" value={String(c.atraso_gerente_dias ?? "")} onChange={(v) => setC({ ...c, atraso_gerente_dias: v })} testID="crm-cfg-atraso" />
      <Toggle label="Enviar resumo do dia automaticamente" value={c.resumo_ativo !== false} onChange={(v) => setC({ ...c, resumo_ativo: v })} testID="crm-cfg-resumo-ativo" />
      <TimeInput label="Horário do resumo do dia (push)" value={c.resumo_hora || "08:00"} onChange={(v) => setC({ ...c, resumo_hora: v })} testID="crm-cfg-resumo-hora" />
      <Btn label="Salvar" onPress={() => save()} loading={busy} testID="crm-cfg-salvar" />
    </Sheet>
  );
}

function SaidasPainel({ f }: any) {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { api.get("/crm/saidas-painel", { ...(f.de ? { de: f.de } : {}), ...(f.ate ? { ate: f.ate } : {}) }).then(setRows).catch(() => {}); }, [f.de, f.ate]);
  if (!rows.length) return null;
  return (
    <Card testID="saidas-painel">
      <H>Encerrados x descartados por corretor</H>
      {rows.map((r) => <Text key={r.corretor_nome} style={s.p}><Text style={s.bold}>{r.corretor_nome}</Text> · encerrados {r.encerrados} · descartados {r.descartados}</Text>)}
    </Card>
  );
}

/** Lista de encerrados com painel por corretor e reativação (corretor ou roleta; aviso de perfil/produto com confirmação). */
export function Encerrados({ d, cfg, corretores, reload, filtro, setFiltro }: any) {
  const { can } = useAuth();
  const [re, setRe] = useState<any>(null);
  const reativar = async (body: any) => {
    try {
      const r: any = await api.post(`/crm/leads/${re.id}/reativar`, body);
      toast.success(r.roleta ? `Reativado e enviado à roleta ${r.roleta}` : "Lead reativado"); setRe(null); reload();
    } catch (e: any) {
      if (e?.status === 409 && e?.detail?.code === "produto_nao_atendido") { setRe({ ...re, aviso: e.detail.message, body }); return; }
      toast.error(errMsg(e));
    }
  };
  const corOpts = corretores.map((c: any) => ({ value: c.id, label: c.name }));
  return (
    <View style={{ gap: 12 }} testID="crm-encerrados">
      <Select label="Motivo" value={filtro.motivo} onChange={(v) => setFiltro({ ...filtro, motivo: v })} options={cfg.motivos} placeholder="Todos" testID="enc-filtro-motivo" />
      {can("leads.gerenciar") && <Select label="Corretor" value={filtro.corretor_id} onChange={(v) => setFiltro({ ...filtro, corretor_id: v })} options={corOpts} placeholder="Todos" testID="enc-filtro-corretor" />}
      <View style={s.grid2}>
        <DateInput style={s.half} label="De" value={filtro.de || ""} onChange={(v) => setFiltro({ ...filtro, de: v })} testID="enc-de" />
        <DateInput style={s.half} label="Até" value={filtro.ate || ""} onChange={(v) => setFiltro({ ...filtro, ate: v })} testID="enc-ate" />
      </View>
      <LimparFiltros testID="enc-limpar-filtros" ativo={Object.values(filtro).some(Boolean)} onPress={() => setFiltro({ motivo: "", corretor_id: "", de: "", ate: "" })} />
      <SaidasPainel f={filtro} />
      {d.painel?.length > 0 && (
        <Card testID="enc-painel">
          <H>Por corretor</H>
          {d.painel.map((r: any) => <Text key={r.corretor_nome} style={s.p}><Text style={s.bold}>{r.corretor_nome}</Text> · {r.total} · {Object.entries(r.motivos).map(([m, n]) => `${m}: ${n}`).join(" · ")}</Text>)}
        </Card>
      )}
      {d.leads.length === 0 ? <Text style={[s.p, s.muted]}>Nenhum lead encerrado.</Text> : d.leads.map((ld: any) => (
        <Card key={ld.id} testID={`enc-lead-${ld.id}`}>
          <Text style={[s.p, s.bold]}>{ld.nome} · {ld.produto?.nome}</Text>
          <Text style={[s.p, s.muted]}>{ld.encerrado?.motivo}{ld.encerrado?.texto ? ` — ${ld.encerrado.texto}` : ""} · corretor {ld.encerrado?.corretor_nome || "-"} · encerrado por {ld.encerrado?.por_nome}</Text>
          {can("leads.gerenciar") && <Btn small variant="outline" label="Reativar" onPress={() => setRe(ld)} testID={`enc-reativar-${ld.id}`} />}
        </Card>
      ))}
      {!!re && (
        <Sheet visible onClose={() => setRe(null)} title={`Reativar ${re.nome}`} testID="enc-reativar-dialog">
          {re.aviso ? (
            <>
              <Text style={[s.p, { color: C.warning }]} testID="enc-reativar-aviso">{re.aviso}. Atribuir mesmo assim?</Text>
              <View style={s.row}>
                <Btn style={s.flex} variant="outline" label="Cancelar" onPress={() => setRe({ ...re, aviso: null })} testID="enc-reativar-aviso-cancelar" />
                <Btn style={s.flex} label="Atribuir mesmo assim" onPress={() => reativar({ ...re.body, confirmar_excecao: true })} testID="enc-reativar-aviso-confirmar" />
              </View>
            </>
          ) : (
            <>
              <Select label="Atribuir ao corretor" value={re._c || ""} onChange={(v) => setRe({ ...re, _c: v })} options={corOpts} testID="enc-reativar-corretor" />
              <View style={s.row}>
                <Btn style={s.flex} variant="outline" label="Enviar à roleta" onPress={() => reativar({ roleta: true })} testID="enc-reativar-roleta" />
                <Btn style={s.flex} label="Atribuir" disabled={!re._c} onPress={() => reativar({ corretor_id: re._c })} testID="enc-reativar-atribuir" />
              </View>
            </>
          )}
        </Sheet>
      )}
    </View>
  );
}

export const ligar = (tel: string) => Linking.openURL(`tel:${tel}`);
export const whats = (tel: string) => Linking.openURL(`https://wa.me/${waNum(tel)}`);
