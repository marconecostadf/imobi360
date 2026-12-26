import { useEffect, useState } from "react";
import { Linking, Pressable, Text, TextInput, View } from "react-native";
import { Minus, Plus } from "lucide-react-native";
import { api, errMsg, uploadMany, openFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { takePhoto } from "@/src/pick";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Empty, Input, P, Select, Sheet, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** Espelha frontend/src/components/Materiais.jsx */
const lista = (it: any[]) => it.map((i) => `${i.qtd} × ${i.nome}`).join(", ");
const TIPO_ROT: any = { retornavel: "Retornável", consumivel: "Consumível" };
const abrirWa = (col: string, id: string, m: any, after?: () => void) => api.post(`/materiais/${col}/${id}/mensagens/${m.id}/abrir`).then((d: any) => { Linking.openURL(d.url); after?.(); }).catch((e) => toast.error(errMsg(e)));

function Qtds({ opcoes, valor, setValor, testID, vazio = "Nenhum material disponível." }: { opcoes: any[]; valor: any; setValor: (v: any) => void; testID: string; vazio?: string }) {
  const por = (o: any, n: any) => setValor({ ...valor, [o.id]: Math.max(0, Math.min(o.max, Number(n) || 0)) });
  const passo = (o: any, delta: number) => {
    const n = valor[o.id] || 0, off = delta < 0 ? n <= 0 : n >= o.max, Icone = delta < 0 ? Minus : Plus;
    return (
      <Pressable disabled={off} onPress={() => por(o, n + delta)} accessibilityRole="button" accessibilityLabel={`${delta < 0 ? "Diminuir" : "Aumentar"} ${o.nome}`} testID={`${testID}-${delta < 0 ? "menos" : "mais"}-${o.id}`}
        style={({ pressed }) => [s.iconBtn, { borderWidth: 1, borderColor: C.borderStrong, borderRadius: 10 }, off && s.disabled, pressed && s.pressed]}><Icone size={18} color={C.onSurface} /></Pressable>
    );
  };
  if (!opcoes.length) return <Empty testID={testID}>{vazio}</Empty>;
  return (
    <View style={{ gap: 10 }} testID={testID}>
      <View style={[s.row, { justifyContent: "space-between" }]}><P muted>Material</P><P muted style={{ width: 156, textAlign: "center" }}>Quantidade</P></View>
      {opcoes.map((o) => (
        <View key={o.id} style={s.row}>
          <View style={s.flex}><Text style={[s.p, s.bold]}>{o.nome}</Text><P muted>{o.max > 0 ? `${o.max} ${o.rot || "disponível(is)"}` : "sem estoque na imobiliária"}{o.extra ? ` · ${o.extra}` : ""}</P></View>
          <View style={[s.row, { width: 156 }]}>
            {passo(o, -1)}
            <TextInput keyboardType="number-pad" editable={o.max > 0} placeholder="0" placeholderTextColor={C.muted} accessibilityLabel={`Quantidade de ${o.nome}`} value={valor[o.id] ? String(valor[o.id]) : ""} onChangeText={(t) => por(o, t)} testID={`${testID}-qtd-${o.id}`}
              style={{ flex: 1, minWidth: 0, minHeight: 44, borderWidth: 1, borderColor: C.border, borderRadius: 10, paddingHorizontal: 4, textAlign: "center", fontSize: 16, color: C.onSurface, backgroundColor: C.surfaceSecondary }} />
            {passo(o, 1)}
          </View>
        </View>
      ))}
    </View>
  );
}

const itensDe = (q: any) => Object.entries(q).filter(([, v]: any) => v > 0).map(([material_id, qtd]) => ({ material_id, qtd }));

export function MatRetirar({ resp, onFeito, onCadastrar }: { resp: boolean; onFeito: (r: any) => void; onCadastrar?: () => void }) {
  const { user } = useAuth();
  const [ms, setMs] = useState<any[] | null>(null); // null = carregando
  const [erro, setErro] = useState("");
  const [q, setQ] = useState<any>({});
  const [cors, setCors] = useState<any[]>([]);
  const [cid, setCid] = useState("");
  const [evento, setEvento] = useState("");
  const [foto, setFoto] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const load = () => { api.get("/materiais").then((d) => { setMs(d); setErro(""); }).catch((e) => setErro(errMsg(e))); };
  useEffect(() => { load(); if (resp) api.get("/materiais/pessoas").then(setCors).catch(() => {}); }, [resp]);
  const temEstoque = (ms || []).some((m) => m.disponivel > 0);
  const salvar = async () => {
    const itens = itensDe(q);
    if (!itens.length) return toast.error("Informe a quantidade de ao menos um material (toque no +)");
    if (!foto) return toast.error("Tire a selfie pela câmera");
    setBusy(true);
    try { const d = await uploadMany("/materiais/retiradas", { dados: JSON.stringify({ itens, corretor_id: cid || null, local_evento: evento, selfie_origem: "camera" }) }, [{ ...foto, name: "selfie.jpg" }], "selfie"); toast.success("Retirada registrada: aguardando confirmação"); setQ({}); setFoto(null); load(); onFeito(d); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card testID="mat-retirar">
      <Text style={s.bold}>1. Materiais e quantidades</Text>
      {erro ? <><P style={{ color: C.error }} testID="mat-retirar-erro">Não foi possível carregar os materiais: {erro}</P><Btn small variant="outline" label="Tentar de novo" onPress={load} /></>
        : !ms ? <P muted>Carregando materiais…</P>
          : <Qtds opcoes={[...ms].sort((a, b) => Number(b.disponivel > 0) - Number(a.disponivel > 0)).map((m) => ({ id: m.id, nome: m.nome, max: m.disponivel, extra: TIPO_ROT[m.tipo] }))} valor={q} setValor={setQ} testID="mat-retirar-itens"
            vazio={`Nenhum material cadastrado.${onCadastrar ? " Cadastre o primeiro para poder registrar a retirada." : " Peça ao responsável para cadastrar."}`} />}
      {ms?.length === 0 && onCadastrar && <Btn variant="outline" label="Cadastrar material" onPress={onCadastrar} testID="mat-retirar-cadastrar" />}
      {resp ? <Select label="2. Quem retira" value={cid} onChange={setCid} placeholder={`Eu (${user?.name})`} searchable options={cors.map((c) => ({ value: c.id, label: c.name }))} testID="mat-retirar-corretor" /> : <P>2. Quem retira: {user?.name}</P>}
      <Input label="3. Local/plantão ou evento (opcional)" value={evento} onChange={setEvento} testID="mat-retirar-evento" />
      <P muted>Sem prazo de devolução, lembretes ou cobranças. Consumíveis dão baixa no estoque.</P>
      <Btn variant="outline" label={foto ? "Selfie tirada ✓ (tirar outra)" : "4. Tirar selfie (câmera)"} onPress={async () => { try { const p = await takePhoto(); if (p) setFoto(p); } catch (e) { toast.error(errMsg(e)); } }} testID="mat-retirar-selfie" />
      <Btn label="Registrar retirada" onPress={salvar} loading={busy} disabled={!temEstoque} testID="mat-retirar-salvar" />
    </Card>
  );
}

export function MatMsgs({ col, doc, reload }: { col: string; doc: any; reload?: () => void }) {
  return <>{(doc.mensagens || []).map((m: any) => <Btn key={m.id} small variant="outline" label={`Enviar pelo WhatsApp (${m.tipo === "transferencia" ? "aviso" : "confirmação"}${m.enviada_em ? " · enviada" : ""})`} onPress={() => abrirWa(col, doc.id, m, reload)} testID={`mat-msg-${m.id}`} />)}</>;
}

function Receber({ t, cfg, onFeito }: { t: any; cfg: any; onFeito: () => void }) {
  const [q, setQ] = useState<any>(Object.fromEntries(t.itens.map((i: any) => [i.material_id, i.qtd])));
  const [foto, setFoto] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const confirmar = async () => {
    if (cfg.selfie_recebimento && !foto) return toast.error("Tire a selfie pela câmera");
    try {
      const d = await uploadMany(`/materiais/transferencias/${t.id}/receber`, { dados: JSON.stringify({ itens: t.itens.map((i: any) => ({ material_id: i.material_id, qtd: q[i.material_id] ?? 0 })), selfie_origem: "camera" }) }, foto ? [{ ...foto, name: "selfie.jpg" }] : [], "selfie");
      toast.success(d.situacao_rotulo); onFeito();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card style={{ borderColor: "#F59E0B", borderWidth: 2 }} testID={`mat-receber-${t.id}`}>
      <Text style={s.bold}>{t.origem_nome} enviou para você{t.motivo ? ` · ${t.motivo}` : ""}</Text>
      <P muted>Quantidade recebida de cada item (parcial gera divergência):</P>
      <Qtds opcoes={t.itens.map((i: any) => ({ id: i.material_id, nome: i.nome, max: i.qtd, rot: "enviado(s)" }))} valor={q} setValor={setQ} testID={`mat-receber-${t.id}-itens`} />
      {cfg.selfie_recebimento && <Btn variant="outline" label={foto ? "Selfie ✓" : "Tirar selfie (câmera)"} onPress={async () => { const p = await takePhoto(); if (p) setFoto(p); }} testID={`mat-receber-selfie-${t.id}`} />}
      <Btn label="CONFIRMAR RECEBIMENTO" onPress={confirmar} testID={`mat-receber-confirmar-${t.id}`} />
      <Input label="Motivo da recusa" value={motivo} onChange={setMotivo} testID={`mat-recusa-motivo-${t.id}`} />
      <Btn variant="outline" label="RECUSAR" onPress={() => api.post(`/materiais/transferencias/${t.id}/recusar`, { motivo }).then(() => { toast.success("Recusada: a posse voltou para quem enviou"); onFeito(); }).catch((e) => toast.error(errMsg(e)))} testID={`mat-recusar-${t.id}`} />
    </Card>
  );
}

export function MatTransferir({ resp, cfg }: { resp: boolean; cfg: any }) {
  const { user } = useAuth();
  const [pess, setPess] = useState<any[]>([]);
  const [ori, setOri] = useState("");
  const [tem, setTem] = useState<any[]>([]);
  const [q, setQ] = useState<any>({});
  const [dest, setDest] = useState("");
  const [motivo, setMotivo] = useState("");
  const [ts, setTs] = useState<any[]>([]);
  const load = () => { api.get("/materiais/posse", { corretor_id: ori }).then(setTem).catch(() => setTem([])); api.get("/materiais/transferencias").then(setTs).catch(() => {}); };
  useEffect(() => { api.get("/materiais/pessoas").then(setPess).catch(() => {}); }, []);
  useEffect(load, [ori]); // eslint-disable-line
  const enviar = () => api.post("/materiais/transferencias", { origem_id: ori || null, destino_id: dest, itens: itensDe(q), motivo }).then(() => { toast.success("Enviado: EM TRÂNSITO"); setQ({}); setMotivo(""); load(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <View style={{ gap: 10 }} testID="mat-transferir">
      {ts.filter((t) => t.situacao === "em_transito" && t.destino_id === user?.id).map((t) => <Receber key={t.id} t={t} cfg={cfg} onFeito={load} />)}
      <Card>
        <Text style={s.bold}>Enviar material para outro corretor</Text>
        {resp && <Select label="Quem envia" value={ori} onChange={(v) => { setOri(v); setQ({}); }} placeholder={`Eu (${user?.name})`} searchable options={pess.map((p) => ({ value: p.id, label: p.name }))} testID="mat-transf-origem" />}
        <Qtds opcoes={tem.map((t) => ({ id: t.material_id, nome: t.nome, max: t.qtd, rot: "em posse" }))} valor={q} setValor={setQ} testID="mat-transf-itens" />
        <Select label="Quem vai receber" value={dest} onChange={setDest} searchable options={pess.filter((p) => p.id !== (ori || user?.id)).map((p) => ({ value: p.id, label: p.name }))} testID="mat-transf-destino" />
        <Input label="Motivo/observação (opcional)" value={motivo} onChange={setMotivo} testID="mat-transf-motivo" />
        <Btn label="Enviar" onPress={enviar} disabled={!dest} testID="mat-transf-enviar" />
      </Card>
      <Card testID="mat-transf-lista"><Text style={s.bold}>Transferências</Text>
        {ts.length === 0 && <Empty>Nenhuma transferência.</Empty>}
        {ts.map((t) => <View key={t.id} testID={`mat-transf-${t.id}`}><P>{t.origem_nome} → {t.destino_nome}: {lista(t.itens)} · {t.situacao_rotulo}{t.divergencia ? ` · divergência ${t.divergencia.situacao}` : ""}</P>
          {t.situacao === "em_transito" && t.origem_id === user?.id && <MatMsgs col="transferencias" doc={t} reload={load} />}</View>)}
      </Card>
    </View>
  );
}

export function MatDevolver() {
  const [pess, setPess] = useState<any[]>([]);
  const [cid, setCid] = useState("");
  const [tem, setTem] = useState<any[]>([]);
  const [it, setIt] = useState<any>({});
  useEffect(() => { api.get("/materiais/pessoas").then(setPess).catch(() => {}); }, []);
  useEffect(() => { setIt({}); if (cid) api.get("/materiais/posse", { corretor_id: cid }).then(setTem).catch(() => setTem([])); else setTem([]); }, [cid]);
  const set = (mid: string, k: string, v: any) => setIt({ ...it, [mid]: { estado: "bom", qtd: 0, observacao: "", ...it[mid], [k]: v } });
  const salvar = () => api.post("/materiais/devolucoes", { corretor_id: cid, itens: Object.entries(it).filter(([, v]: any) => v.qtd > 0).map(([material_id, v]: any) => ({ material_id, ...v })) })
    .then(() => { toast.success("Devolução registrada"); setCid(""); }).catch((e) => toast.error(errMsg(e)));
  return (
    <Card testID="mat-devolver">
      <Select label="Corretor que devolve" value={cid} onChange={setCid} searchable options={pess.map((p) => ({ value: p.id, label: p.name }))} testID="mat-dev-corretor" />
      {tem.map((t) => (
        <View key={t.material_id} style={{ gap: 4 }} testID={`mat-dev-item-${t.material_id}`}>
          <Qtds opcoes={[{ id: t.material_id, nome: t.nome, max: t.qtd, rot: "em posse" }]} valor={{ [t.material_id]: it[t.material_id]?.qtd }} setValor={(v) => set(t.material_id, "qtd", v[t.material_id])} testID={`mat-dev-${t.material_id}`} />
          <View style={s.row}>{[["bom", "Bom estado"], ["avariado", "Avariado"], ["perdido", "Perdido"]].map(([e, l]) => <Chip key={e} label={l} active={(it[t.material_id]?.estado || "bom") === e} onPress={() => set(t.material_id, "estado", e)} testID={`mat-dev-estado-${t.material_id}-${e}`} />)}</View>
        </View>
      ))}
      {tem.length > 0 && <Btn label="Registrar devolução" onPress={salvar} testID="mat-dev-salvar" />}
    </Card>
  );
}

export function MatCadastro({ cfg }: { cfg: any }) {
  const [ms, setMs] = useState<any[]>([]);
  const [f, setF] = useState<any>(null);
  const load = () => api.get("/materiais").then(setMs).catch(() => {});
  useEffect(() => { load(); }, []);
  const salvar = () => {
    const b = { ...f, qtd_total: Number(f.qtd_total), valor_unit: f.valor_unit ? Number(f.valor_unit) : null, estoque_min: f.estoque_min ? Number(f.estoque_min) : null };
    (f.id ? api.put(`/materiais/${f.id}`, b) : api.post("/materiais", b)).then(() => { toast.success("Material salvo"); setF(null); load(); }).catch((e) => toast.error(errMsg(e)));
  };
  return (
    <View style={{ gap: 8 }} testID="mat-cadastro">
      <Btn label="Novo material" onPress={() => setF({ nome: "", categoria: "outros", codigo: "", local_guarda: "", qtd_total: "1", valor_unit: "", observacoes: "", tipo: "retornavel", estoque_min: "" })} testID="mat-novo" />
      {ms.map((m) => <Card key={m.id} testID={`mat-item-${m.id}`}><Text style={s.bold}>{m.nome}</Text><P muted>{m.categoria} · {TIPO_ROT[m.tipo]} · total {m.qtd_total} · na imobiliária {m.disponivel} · com corretores {m.em_posse} · baixados {m.baixado_total}{m.abaixo_minimo ? " · ABAIXO DO MÍNIMO" : ""}</P>
        <Btn small variant="outline" label="Editar" onPress={() => setF({ ...m, qtd_total: String(m.qtd_total), valor_unit: m.valor_unit ? String(m.valor_unit) : "", estoque_min: m.estoque_min ? String(m.estoque_min) : "" })} testID={`mat-editar-${m.id}`} /></Card>)}
      <Sheet visible={!!f} onClose={() => setF(null)} title={f?.id ? "Editar material" : "Novo material"} testID="mat-form">{f && <>
        {[["nome", "Nome *"], ["codigo", "Código/patrimônio"], ["local_guarda", "Local de guarda"], ["qtd_total", "Quantidade total *"], ["valor_unit", "Valor unitário (opcional)"], ["estoque_min", "Estoque mínimo (opcional)"], ["observacoes", "Observações"]].map(([k, l]) =>
          <Input key={k} label={l} value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} keyboardType={["qtd_total", "valor_unit", "estoque_min"].includes(k) ? "numeric" : "default"} testID={`mat-form-${k}`} />)}
        <Select label="Categoria" value={f.categoria} onChange={(v) => setF({ ...f, categoria: v })} allowEmpty={false} options={cfg.categorias.map((c: string) => ({ value: c, label: c }))} testID="mat-form-categoria" />
        <Toggle label="Consumível (baixa no estoque na retirada)" value={f.tipo === "consumivel"} onChange={(v: boolean) => setF({ ...f, tipo: v ? "consumivel" : "retornavel" })} testID="mat-form-tipo" />
        <Btn label="Salvar" onPress={salvar} testID="mat-form-salvar" /></>}</Sheet>
    </View>
  );
}

export function MatPainel({ rev }: { rev: number }) {
  const [d, setD] = useState<any>(null);
  const load = () => api.get("/materiais/painel").then(setD).catch(() => {});
  useEffect(() => { load(); }, [rev]); // eslint-disable-line
  if (!d) return null;
  return (
    <View style={{ gap: 8 }} testID="mat-painel">
      <Card testID="mat-painel-estoque"><Text style={s.bold}>Estoque disponível</Text>{d.materiais.map((m: any) => <P key={m.id}>{m.nome}: {m.disponivel} de {m.qtd_total}{m.abaixo_minimo ? ` (abaixo do mínimo ${m.estoque_min})` : ""}</P>)}</Card>
      <Card testID="mat-painel-posse"><Text style={s.bold}>Em posse dos corretores</Text>{d.por_corretor.map((c: any) => <P key={c.corretor_id}>{c.corretor_nome}: {lista(c.itens)}</P>)}</Card>
      <Card testID="mat-painel-transito"><Text style={s.bold}>Em trânsito ({d.em_transito.length})</Text>{d.em_transito.map((t: any) => <P key={t.id}>{t.origem_nome} → {t.destino_nome}: {lista(t.itens)}</P>)}</Card>
      <Card testID="mat-painel-divergencias"><Text style={s.bold}>Divergências ({d.divergencias.length})</Text>{d.divergencias.map((t: any) => <View key={t.id}><P>{t.origem_nome} → {t.destino_nome}: faltaram {lista(t.divergencia.itens)}</P>
        {d.responsavel && <View style={[s.row, { flexWrap: "wrap" }]}>{[["origem", "Volta p/ quem enviou"], ["destino", "Fica c/ quem recebeu"], ["perdido", "Perdido"]].map(([a, l]) => <Chip key={a} label={l} onPress={() => api.post(`/materiais/transferencias/${t.id}/divergencia`, { acao: a }).then(load).catch((e) => toast.error(errMsg(e)))} testID={`mat-div-${a}-${t.id}`} />)}</View>}</View>)}</Card>
      {d.responsavel && <Card testID="mat-painel-baixas"><Text style={s.bold}>Avariados / perdidos</Text>{d.baixas.slice(0, 15).map((m: any) => <P key={m.id} muted>{fmtDateTime(m.em)} · {m.tipo_rotulo}: {m.qtd} × {m.material_nome}{m.valor ? ` · R$ ${m.valor.toFixed(2)}` : ""}</P>)}</Card>}
    </View>
  );
}

export function MatHistorico({ resp }: { resp: boolean }) {
  const [ms, setMs] = useState<any[]>([]);
  const [pess, setPess] = useState<any[]>([]);
  const [f, setF] = useState<any>({ material_id: "", corretor_id: "" });
  const [d, setD] = useState<any>({ movimentos: [] });
  useEffect(() => { api.get("/materiais").then(setMs).catch(() => {}); if (resp) api.get("/materiais/pessoas").then(setPess).catch(() => {}); }, [resp]);
  useEffect(() => { api.get("/materiais/historico", f).then(setD).catch(() => {}); }, [f]);
  const mat = ms.find((m) => m.id === f.material_id);
  const qs = Object.entries(f).filter(([, v]) => v).map(([k, v]) => `${k}=${v}`).join("&");
  return (
    <View style={{ gap: 8 }} testID="mat-historico">
      <Select label="Material" value={f.material_id} onChange={(v) => setF({ ...f, material_id: v })} searchable options={ms.map((m) => ({ value: m.id, label: m.nome }))} testID="mat-hist-material_id" />
      {resp && <Select label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} searchable options={pess.map((p) => ({ value: p.id, label: p.name }))} testID="mat-hist-corretor_id" />}
      {mat && <Card testID="mat-hist-com-quem"><P>Com quem está hoje: na imobiliária {mat.disponivel}{mat.com_corretores.map((c: any) => ` · ${c.corretor_nome}: ${c.qtd}`).join("")}</P></Card>}
      <View style={s.row}><Btn small variant="outline" label="Excel" onPress={() => openFile(`/materiais/historico/exportar?formato=xlsx&${qs}`)} testID="mat-hist-excel" />
        <Btn small variant="outline" label="PDF" onPress={() => openFile(`/materiais/historico/exportar?formato=pdf&${qs}`)} testID="mat-hist-pdf" /></View>
      {d.movimentos.length === 0 && <Empty>Nenhuma movimentação.</Empty>}
      {d.movimentos.map((m: any) => <Card key={m.id} testID={`mat-mov-${m.id}`}><Text style={s.bold}>{m.tipo_rotulo} · {fmtDateTime(m.em)}</Text>
        <P muted>{m.qtd ? `${m.qtd} × ` : ""}{m.material_nome}{m.de_nome ? ` · de ${m.de_nome}` : ""}{m.para_nome ? ` · para ${m.para_nome}` : ""}{m.local_evento ? ` · ${m.local_evento}` : ""}{m.estado ? ` · ${m.estado}` : ""}{m.obs ? ` · ${m.obs}` : ""} · por {m.por}</P></Card>)}
    </View>
  );
}
