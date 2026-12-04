import { useEffect, useState } from "react";
import { Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { FileSpreadsheet } from "lucide-react-native";
import { api, errMsg, uploadMany, openFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Chip, Input, P, Select, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

const CAMPOS = [["nome", "NOME *"], ["telefone", "TELEFONE *"], ["data", "DATA DE CADASTRO"], ["anotacao", "ANOTAÇÃO"], ["termometro", "TERMÔMETRO"]];
const SIT: any = { novo: "Pronta (nova)", existente: "Pronta (já existente)", outro: "Não importada", rejeitada: "Com erro", ignorada: "Ignorada" };
const SIT_FIM: any = { ...SIT, novo: "Importada", existente: "Já existente", rejeitada: "Rejeitada" };
const contador = (r: any) => `${r.prontas} prontas, ${r.com_erro} com erro, ${r.ignoradas} ignoradas`;
type Tel = { pais: string; ddd: string; nove: boolean };

export function ComplementoTel({ tel, setTel, testID = "importar-tel" }: { tel: Tel; setTel: (t: Tel) => void; testID?: string }) {
  const [paises, setPaises] = useState<any[]>([]);
  useEffect(() => { api.get("/importacao/telefone/opcoes").then((r: any) => { setPaises(r.paises); if (!tel.ddd) setTel({ ...tel, ddd: r.ddd_padrao }); }).catch(() => {}); }, []); // eslint-disable-line
  return (
    <View style={{ gap: 6, borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8 }} testID={testID}>
      <Text style={[s.p, s.bold]}>COMPLEMENTO DO TELEFONE</Text>
      <Select label="PAÍS (quando vier sem o código)" value={tel.pais} onChange={(v) => setTel({ ...tel, pais: v || "55" })} options={paises.map((p) => ({ value: p.codigo, label: `${p.nome} +${p.codigo}` }))} allowEmpty={false} testID={`${testID}-pais`} />
      <Input label="DDD PADRÃO (quando vier sem DDD)" keyboardType="number-pad" maxLength={2} value={tel.ddd} onChange={(v) => setTel({ ...tel, ddd: v.replace(/\D/g, "") })} testID={`${testID}-ddd`} />
      <Chip label={`${tel.nove ? "☑" : "☐"} INCLUIR O 9 INICIAL EM CELULARES`} active={tel.nove} onPress={() => setTel({ ...tel, nove: !tel.nove })} testID={`${testID}-nove`} />
    </View>
  );
}

function Linhas({ linhas, ed, setEd, ign, setIgn, revalidar, fim, editavel = true }: any) {
  const [soErros, setSoErros] = useState(false);
  const vis = linhas.filter((x: any) => !soErros || ["rejeitada", "outro"].includes(x.status));
  return (<>
    <Chip label="Mostrar só as linhas com erro" active={soErros} onPress={() => setSoErros(!soErros)} testID="critica-so-erros" />
    {vis.map((x: any) => (
      <View key={x.linha} style={{ borderTopWidth: 1, borderColor: C.border, paddingVertical: 4, gap: 2, backgroundColor: x.status === "rejeitada" ? "#FEF2F2" : undefined }} testID={`importar-linha-${x.linha}`}>
        <Text style={[s.p, s.bold, { color: ["novo", "existente"].includes(x.status) ? C.success : x.status === "ignorada" ? C.onSurface : C.error }]} testID={`importar-linha-${x.linha}-sit`}>
          L{x.linha} · {x.nome || "—"} · {(fim ? SIT_FIM : SIT)[x.status]}{x.motivo && x.status === "outro" ? ` – ${x.motivo}` : ""}</Text>
        <Text style={s.p} testID={`importar-linha-${x.linha}-tel`}>Telefone original: {x.telefone_original ?? x.telefone} → corrigido: {x.telefone_exibir || "—"}</Text>
        {x.ajustes?.length > 0 && x.telefone_exibir && <Text style={{ color: C.success, fontSize: 11 }} testID={`importar-linha-${x.linha}-ajustes`}>✓ Ajustado automaticamente (não é erro): {x.ajustes.join(", ")}</Text>}
        {editavel && (x.erros || []).map((e: any) => (
          <View key={e.campo} style={{ gap: 2 }}>
            <TextInput style={{ borderWidth: 1, borderColor: C.error, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 4, color: C.onSurface }} value={ed[x.linha]?.[e.campo] ?? String(x.bruto?.[e.campo] ?? "")}
              placeholder={e.campo} onChangeText={(v) => setEd({ ...ed, [x.linha]: { ...(ed[x.linha] || {}), [e.campo]: v } })} onEndEditing={() => revalidar()} testID={`critica-${x.linha}-${e.campo}`} />
            <Text style={{ color: C.error, fontSize: 11 }} testID={`critica-${x.linha}-${e.campo}-erro`}>{e.msg}</Text>
          </View>))}
        {editavel && ["rejeitada", "ignorada"].includes(x.status) && <Chip label="Ignorar esta linha" active={ign.includes(x.linha)}
          onPress={() => { const n = ign.includes(x.linha) ? ign.filter((l: number) => l !== x.linha) : [...ign, x.linha]; setIgn(n); revalidar(n); }} testID={`critica-${x.linha}-ignorar`} />}
      </View>))}
  </>);
}

export function ImportarPlanilha({ onDone }: { onDone?: () => void }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [ler, setLer] = useState<any>(null);
  const [aba, setAba] = useState("");
  const [mapa, setMapa] = useState<any>({});
  const [corr, setCorr] = useState("");
  const [cors, setCors] = useState<any[]>([]);
  const [prods, setProds] = useState<any[]>([]);
  const [prod, setProd] = useState("");
  const [tel, setTel] = useState<Tel>({ pais: "55", ddd: "", nove: true });
  const [ed, setEd] = useState<any>({});
  const [ign, setIgn] = useState<number[]>([]);
  const [val, setVal] = useState<any>(null);
  const [fim, setFim] = useState<any>(null);
  const [rej, setRej] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const equipe = can("leads.importar_equipe");
  useEffect(() => { if (open && equipe) api.get("/importacao/corretores").then(setCors).catch(() => {}); }, [open]); // eslint-disable-line
  useEffect(() => { if (open) api.get("/importacao/produtos", corr ? { corretor_id: corr } : {}).then((r: any) => { setProds(r); setProd(""); }).catch((e) => toast.error(errMsg(e))); }, [open, corr]);
  const a = ler?.abas.find((x: any) => x.nome === aba);
  const limpar = () => { setVal(null); setEd({}); setIgn([]); };
  const escolher = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel", "text/csv", "text/comma-separated-values", "*/*"], copyToCacheDirectory: true });
    if (r.canceled) return;
    const f = r.assets[0];
    setBusy(true);
    try { const d = await uploadMany("/importacao/ler", {}, [{ uri: f.uri, name: f.name, mimeType: f.mimeType || undefined }], "arquivo"); setLer(d); setAba(d.abas[0]?.nome || ""); setMapa(d.abas[0]?.sugestao || {}); limpar(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const body = (ignoradas = ign) => ({ tmp_id: ler.tmp_id, aba, mapa, produto_id: prod, corretor_id: corr || null, ...tel, edicoes: ed, ignoradas });
  const run = async (fn: () => Promise<any>) => { setBusy(true); try { await fn(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const validar = (n?: number[]) => run(async () => setVal(await api.post("/importacao/validar", body(Array.isArray(n) ? n : ign))));
  const confirmar = async () => {
    if (val.resumo.com_erro > 0 && !(await confirm("Importar", val.resumo.com_erro === 1 ? "1 linha ainda com erro não será importada. Deseja continuar?" : `${val.resumo.com_erro} linhas ainda com erro não serão importadas. Deseja continuar?`))) return;
    run(async () => { setFim(await api.post("/importacao/confirmar", body())); setEd({}); setIgn([]); onDone?.(); });
  };
  const rejPrevia = (n?: number[]) => run(async () => setRej(await api.post(`/importacoes/${fim.id}/rejeitadas`, { edicoes: ed, ignoradas: Array.isArray(n) ? n : ign })));
  const rejImportar = () => run(async () => { const d = await api.post(`/importacoes/${fim.id}/rejeitadas`, { edicoes: ed, ignoradas: ign, confirmar: true }); setFim(d); setRej(null); setEd({}); setIgn([]); onDone?.(); toast.success(`${d.reimportadas.novos} lead(s) importado(s)`); });
  const fechar = () => { setOpen(false); setLer(null); limpar(); setFim(null); setRej(null); setMapa({}); setCorr(""); };
  const opts = (a?.colunas || []).map((c: string, j: number) => ({ value: String(j), label: c }));
  const r = fim?.resumo;
  return (<>
    <Btn small variant="outline" label="Importar Planilha" icon={<FileSpreadsheet size={16} color={C.onSurface} />} onPress={() => setOpen(true)} testID="crm-importar-btn" />
    <Sheet visible={open} onClose={fechar} title="Importar leads por planilha" testID="importar-dialog">
      {!fim && <>
        <Btn variant="outline" label={ler ? `Arquivo: ${ler.arquivo}` : "Escolher arquivo (.xlsx, .xls, .csv)"} onPress={escolher} loading={busy} testID="importar-arquivo" />
        <CorrigirAnteriores />
        {ler?.abas.length > 1 && <Select label="Aba" value={aba} onChange={(v) => { setAba(v); setMapa(ler.abas.find((x: any) => x.nome === v)?.sugestao || {}); limpar(); }} options={ler.abas.map((x: any) => ({ value: x.nome, label: x.nome }))} testID="importar-aba" />}
        {equipe && <Select label="Corretor de destino" value={corr} onChange={(v) => { setCorr(v); limpar(); }} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="Eu mesmo" testID="importar-corretor" />}
        {a && <>
          <P muted>Cabeçalho na linha {a.cabecalho_linha} · {a.total} linha(s). Prévia: {a.previa.slice(0, 3).map((x: any) => x.join(" | ")).join(" ; ")}</P>
          {CAMPOS.map(([k, l]) => <Select key={k} label={l} value={mapa[k] != null ? String(mapa[k]) : ""} onChange={(v) => { setMapa({ ...mapa, [k]: v === "" ? undefined : Number(v) }); limpar(); }} options={opts} placeholder="(não importar)" testID={`importar-map-${k}`} />)}
          <ComplementoTel tel={tel} setTel={(t) => { setTel(t); setVal(null); }} />
          <Select label="PRODUTO *" value={prod} onChange={(v) => { setProd(v); limpar(); }} options={prods.map((p) => ({ value: p.id, label: p.nome }))} testID="importar-produto" />
          <Btn label="Validar" disabled={busy || !prod || mapa.nome == null || mapa.telefone == null} onPress={() => validar()} testID="importar-validar" />
        </>}
      </>}
      {val && !fim && <>
        <Text style={[s.p, s.bold]} testID="importar-resumo">{val.mensagem}</Text>
        <Text style={[s.p, s.bold]} testID="importar-contador">{contador(val.resumo)}</Text>
        <Linhas linhas={val.linhas} ed={ed} setEd={setEd} ign={ign} setIgn={setIgn} revalidar={validar} />
        <Btn label="CONFIRMAR IMPORTAÇÃO" disabled={busy || (!val.resumo.novos && !val.resumo.existentes)} onPress={confirmar} testID="importar-confirmar" />
      </>}
      {fim && <>
        <Text style={[s.p, s.bold]} testID="importar-resumo">Concluída: {r.novos} importados, {r.existentes} já existentes, {r.erros} com erro</Text>
        <Text style={s.p} testID="importar-relatorio-contagem">Telefones corrigidos automaticamente: {r.tel_corrigidos ?? 0} · Campos editados: {r.editados ?? 0} · Ignoradas: {r.ignoradas ?? 0} · Rejeitadas: {r.rejeitadas ?? 0}</Text>
        {(fim.edicoes_log || []).map((e: any, i: number) => <Text key={i} style={[s.p, { fontSize: 11 }]}>Linha {e.linha} · {e.campo}: “{e.original || "—"}” → “{e.corrigido}” · {e.por}</Text>)}
        {rej ? <>
          <Text style={[s.p, s.bold]} testID="rejeitadas-contador">Rejeitadas: {contador(rej.resumo)}</Text>
          <Linhas linhas={rej.linhas} ed={ed} setEd={setEd} ign={ign} setIgn={setIgn} revalidar={rejPrevia} />
          <Btn label="Importar as corrigidas" disabled={busy || (!rej.resumo.novos && !rej.resumo.existentes)} onPress={rejImportar} testID="rejeitadas-importar" />
        </> : <Linhas linhas={fim.linhas} ed={{}} setEd={() => {}} ign={[]} setIgn={() => {}} revalidar={() => {}} fim editavel={false} />}
        {!fim.desfeita && (r.rejeitadas ?? 0) > 0 && !rej && <Btn variant="outline" label="Corrigir e importar as rejeitadas" onPress={() => rejPrevia()} testID="importar-corrigir-rejeitadas" />}
        <Btn variant="outline" label="Baixar relatório" onPress={() => openFile(`/importacoes/${fim.id}/relatorio`)} testID="importar-baixar-relatorio" />
        {!fim.desfeita && <Btn variant="danger" label="DESFAZER IMPORTAÇÃO" onPress={async () => { if (!(await confirm("Desfazer importação", "Só os leads sem movimentação serão removidos."))) return; run(async () => { const d = await api.post(`/importacoes/${fim.id}/desfazer`); toast.success(`${d.removidos} removido(s)`); setFim({ ...fim, desfeita: d }); onDone?.(); }); }} testID="importar-desfazer" />}
      </>}
    </Sheet>
  </>);
}

const ST_ANT: any = { corrigir: "Será corrigido", invalido: "Continua inválido", conflito: "Igual a outro lead – não altera", ignorado: "Ignorado" };

export function CorrigirAnteriores() {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [tel, setTel] = useState<Tel>({ pais: "55", ddd: "", nove: true });
  const [corr, setCorr] = useState("");
  const [cors, setCors] = useState<any[]>([]);
  const [prev, setPrev] = useState<any>(null);
  const [ed, setEd] = useState<any>({});
  const [ign, setIgn] = useState<string[]>([]);
  const [fim, setFim] = useState<any>(null);
  const gestor = can("leads.corrigir_tel_equipe");
  useEffect(() => { if (open && gestor) api.get("/importacao/corretores").then(setCors).catch(() => {}); }, [open]); // eslint-disable-line
  const body = (ignorar = ign) => ({ corretor_id: corr || null, ...tel, edicoes: ed, ignorar });
  const previa = async (n?: string[]) => { try { setFim(null); setPrev(await api.post("/importacao/telefones-anteriores/previa", body(Array.isArray(n) ? n : ign))); } catch (e) { toast.error(errMsg(e)); } };
  const aplicar = async () => {
    if (!(await confirm("Corrigir telefones", `Corrigir ${prev.contagem.corrigir} telefone(s)? A correção fica no histórico de cada lead.`))) return;
    try { const d = await api.post("/importacao/telefones-anteriores/aplicar", body()); setFim(d); setPrev(null); toast.success(`${d.corrigidos} telefone(s) corrigido(s)`); } catch (e) { toast.error(errMsg(e)); }
  };
  return (<>
    <Btn small variant="outline" label="Corrigir telefones de importações anteriores" onPress={() => setOpen(true)} testID="corrigir-anteriores-btn" />
    <Sheet visible={open} onClose={() => { setOpen(false); setPrev(null); setFim(null); setEd({}); setIgn([]); }} title="Corrigir telefones de importações anteriores" testID="corrigir-anteriores-dialog">
      {gestor && <Select label="Corretor" value={corr} onChange={(v) => { setCorr(v); setPrev(null); }} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="Meus leads" testID="corrigir-anteriores-corretor" />}
      <ComplementoTel tel={tel} setTel={(t) => { setTel(t); setPrev(null); }} testID="corrigir-anteriores-tel" />
      <Btn label="Ver prévia (original × corrigido)" onPress={() => previa()} testID="corrigir-anteriores-previa" />
      {prev && <>
        <Text style={[s.p, s.bold]} testID="corrigir-anteriores-contagem">{prev.contagem.corrigir} a corrigir · {prev.contagem.ok} já corretos · {prev.contagem.invalido} inválidos · {prev.contagem.conflito} iguais a outro lead · {prev.contagem.ignorado} ignorados</Text>
        {prev.linhas.map((x: any) => (
          <View key={x.lead_id} style={{ borderTopWidth: 1, borderColor: C.border, paddingVertical: 4, gap: 2 }} testID={`corrigir-anteriores-${x.lead_id}`}>
            <Text style={s.p}>{x.nome}: {x.original} → {x.exibir || "—"} · {ST_ANT[x.status]}{x.conflito ? ` (${x.conflito.nome})` : ""}</Text>
            {x.status === "invalido" && <><TextInput style={{ borderWidth: 1, borderColor: C.error, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 4, color: C.onSurface }} value={ed[x.lead_id] ?? x.original}
              onChangeText={(v) => setEd({ ...ed, [x.lead_id]: v })} onEndEditing={() => previa()} testID={`corrigir-anteriores-${x.lead_id}-input`} /><Text style={{ color: C.error, fontSize: 11 }}>{x.erro}</Text></>}
            <Chip label="Ignorar" active={ign.includes(x.lead_id)} onPress={() => { const n = ign.includes(x.lead_id) ? ign.filter((i) => i !== x.lead_id) : [...ign, x.lead_id]; setIgn(n); previa(n); }} testID={`corrigir-anteriores-${x.lead_id}-ignorar`} />
          </View>))}
        <Btn label="Confirmar correção" disabled={!prev.contagem.corrigir} onPress={aplicar} testID="corrigir-anteriores-aplicar" />
      </>}
      {fim && <View testID="corrigir-anteriores-resultado">
        <Text style={[s.p, s.bold]}>{fim.corrigidos} telefone(s) corrigido(s) e registrado(s) no histórico.</Text>
        {fim.conflitos.map((x: any) => <Text key={x.lead_id} style={s.p} testID={`corrigir-anteriores-conflito-${x.lead_id}`}>Não alterado: {x.nome} {x.original} → {x.exibir} = {x.conflito.nome}</Text>)}
      </View>}
    </Sheet>
  </>);
}
