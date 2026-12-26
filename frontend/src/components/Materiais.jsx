import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Minus, Plus, Send } from "lucide-react";
import { api, errMsg, fmtDateTime, BASE } from "@/lib/api";
import { getToken } from "@/lib/session";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Selfie } from "@/pages/Chaves";

const authUrl = (p) => `${BASE}/api${p}${p.includes("?") ? "&" : "?"}auth=${getToken()}`;
const abrirWa = (col, id, m, after) => api.post(`/materiais/${col}/${id}/mensagens/${m.id}/abrir`).then((r) => { window.open(r.data.url, "_blank"); after?.(); }).catch((e) => toast.error(errMsg(e)));
const lista = (it) => it.map((i) => `${i.qtd} × ${i.nome}`).join(", ");
const TIPO_ROT = { retornavel: "Retornável", consumivel: "Consumível" };

function Qtds({ opcoes, valor, setValor, testid, vazio = "Nenhum material disponível." }) {
  const por = (o, n) => setValor({ ...valor, [o.id]: Math.max(0, Math.min(o.max, Number(n) || 0)) });
  if (!opcoes.length) return <div data-testid={testid}><Empty>{vazio}</Empty></div>;
  return (
    <div data-testid={testid}>
      <div className="flex justify-between text-xs text-muted-foreground"><span>Material</span><span className="w-36 text-center">Quantidade</span></div>
      <div className="divide-y">
        {opcoes.map((o) => {
          const n = valor[o.id] || 0;
          return (
            <div key={o.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="min-w-0 flex-1 break-words">{o.nome} <span className="block text-xs text-muted-foreground">{o.max > 0 ? `${o.max} ${o.rot || "disponível(is)"}` : "sem estoque na imobiliária"}{o.extra ? ` · ${o.extra}` : ""}</span></span>
              <div className="flex w-36 shrink-0 items-center gap-1">
                <Button type="button" variant="outline" size="icon" className="h-10 w-10 shrink-0" disabled={n <= 0} onClick={() => por(o, n - 1)} aria-label={`Diminuir ${o.nome}`} data-testid={`${testid}-menos-${o.id}`}><Minus className="h-4 w-4" /></Button>
                <input type="number" inputMode="numeric" min={0} max={o.max} placeholder="0" disabled={o.max <= 0} aria-label={`Quantidade de ${o.nome}`} className="h-10 w-full min-w-0 rounded border bg-background px-1 text-center text-base disabled:opacity-50" value={valor[o.id] || ""} onChange={(e) => por(o, e.target.value)} data-testid={`${testid}-qtd-${o.id}`} />
                <Button type="button" variant="outline" size="icon" className="h-10 w-10 shrink-0" disabled={n >= o.max} onClick={() => por(o, n + 1)} aria-label={`Aumentar ${o.nome}`} data-testid={`${testid}-mais-${o.id}`}><Plus className="h-4 w-4" /></Button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function MatRetirar({ resp, onFeito, onCadastrar }) {
  const { user } = useAuth();
  const [ms, setMs] = useState(null); // null = carregando
  const [erro, setErro] = useState("");
  const [q, setQ] = useState({});
  const [cors, setCors] = useState([]);
  const [cid, setCid] = useState("");
  const [evento, setEvento] = useState("");
  const [foto, setFoto] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => { api.get("/materiais").then((r) => { setMs(r.data); setErro(""); }).catch((e) => setErro(errMsg(e))); };
  useEffect(() => { load(); if (resp) api.get("/materiais/pessoas").then((r) => setCors(r.data)).catch(() => {}); }, [resp]);
  const temEstoque = (ms || []).some((m) => m.disponivel > 0);
  const salvar = async () => {
    const itens = Object.entries(q).filter(([, v]) => v > 0).map(([material_id, qtd]) => ({ material_id, qtd }));
    if (!itens.length) return toast.error("Informe a quantidade de ao menos um material (toque no +)");
    if (!foto) return toast.error("Tire a selfie pela câmera");
    const fd = new FormData();
    fd.append("dados", JSON.stringify({ itens, corretor_id: cid || null, local_evento: evento, selfie_origem: "camera" }));
    fd.append("selfie", foto, "selfie.jpg");
    setBusy(true);
    try { const { data } = await api.post("/materiais/retiradas", fd); toast.success("Retirada registrada: aguardando confirmação"); setQ({}); setFoto(null); load(); onFeito(data); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
    return undefined;
  };
  return (
    <Card className="space-y-4 p-4" data-testid="mat-retirar">
      <p className="text-xs font-semibold">1. MATERIAIS E QUANTIDADES</p>
      {erro ? <div className="space-y-2 text-sm text-red-700" data-testid="mat-retirar-erro"><p>Não foi possível carregar os materiais: {erro}</p><Button type="button" size="sm" variant="outline" onClick={load}>Tentar de novo</Button></div>
        : !ms ? <p className="text-sm text-muted-foreground">Carregando materiais…</p>
          : <Qtds opcoes={[...ms].sort((a, b) => (b.disponivel > 0) - (a.disponivel > 0)).map((m) => ({ id: m.id, nome: m.nome, max: m.disponivel, extra: TIPO_ROT[m.tipo] }))} valor={q} setValor={setQ} testid="mat-retirar-itens"
            vazio={`Nenhum material cadastrado.${onCadastrar ? " Cadastre o primeiro para poder registrar a retirada." : " Peça ao responsável para cadastrar."}`} />}
      {ms?.length === 0 && onCadastrar && <Button type="button" variant="outline" onClick={onCadastrar} data-testid="mat-retirar-cadastrar">Cadastrar material</Button>}
      {resp ? <NativeSelect label="2. Quem retira" value={cid} onChange={setCid} options={[{ value: "", label: `Eu (${user.name})` }, ...cors.map((c) => ({ value: c.id, label: c.name }))]} testid="mat-retirar-corretor" />
        : <p className="text-sm">2. Quem retira: <b>{user.name}</b></p>}
      <TextField label="3. Local/plantão ou evento (opcional)" value={evento} onChange={setEvento} placeholder="ex.: Plantão Tenda – Botânico" testid="mat-retirar-evento" />
      <p className="text-xs text-muted-foreground">Materiais não têm prazo de devolução, lembretes nem cobranças. Consumíveis dão baixa no estoque na retirada.</p>
      <Selfie onFoto={setFoto} label="4. SELFIE OBRIGATÓRIA (câmera)" />
      <Button onClick={salvar} disabled={busy || !temEstoque} data-testid="mat-retirar-salvar">Registrar retirada</Button>
    </Card>
  );
}

function Msgs({ col, doc, reload }) {
  return (doc.mensagens || []).map((m) => (
    <div key={m.id} className="flex items-center gap-2 text-xs">
      <span>{m.tipo === "transferencia" ? "Aviso de transferência" : "Confirmação de retirada"} · {m.enviada_em ? `enviada ${fmtDateTime(m.enviada_em)}` : "pronta"}</span>
      <Button size="sm" variant="outline" onClick={() => abrirWa(col, doc.id, m, reload)} data-testid={`mat-msg-${m.id}`}><Send className="mr-1 h-3 w-3" />Enviar pelo WhatsApp</Button>
    </div>
  ));
}

export function MatRetiradaFeita({ r, onClose }) {
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent data-testid="mat-retirada-feita">
        <DialogHeader><DialogTitle>Retirada de materiais – {r.situacao_rotulo}</DialogTitle></DialogHeader>
        <p className="text-sm">{r.corretor_nome} · {lista(r.itens)}{r.local_evento ? ` · ${r.local_evento}` : ""}</p>
        <Msgs col="retiradas" doc={r} />
      </DialogContent>
    </Dialog>
  );
}

function Receber({ t, cfg, onFeito }) {
  const [q, setQ] = useState(Object.fromEntries(t.itens.map((i) => [i.material_id, i.qtd])));
  const [foto, setFoto] = useState(null);
  const [motivo, setMotivo] = useState("");
  const confirmar = async () => {
    if (cfg.selfie_recebimento && !foto) return toast.error("Tire a selfie pela câmera");
    const fd = new FormData();
    fd.append("dados", JSON.stringify({ itens: t.itens.map((i) => ({ material_id: i.material_id, qtd: q[i.material_id] ?? 0 })), selfie_origem: "camera" }));
    if (foto) fd.append("selfie", foto, "selfie.jpg");
    try { const { data } = await api.post(`/materiais/transferencias/${t.id}/receber`, fd); toast.success(data.situacao_rotulo); onFeito(); } catch (e) { toast.error(errMsg(e)); }
    return undefined;
  };
  const recusar = () => api.post(`/materiais/transferencias/${t.id}/recusar`, { motivo }).then(() => { toast.success("Recusada: a posse voltou para quem enviou"); onFeito(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="space-y-2 border-2 border-amber-400 p-3" data-testid={`mat-receber-${t.id}`}>
      <p className="text-sm font-semibold">{t.origem_nome} enviou para você · {fmtDateTime(t.enviada_em)}{t.motivo ? ` · ${t.motivo}` : ""}</p>
      <p className="text-xs">Informe a quantidade recebida de cada item (recebimento parcial gera divergência):</p>
      <Qtds opcoes={t.itens.map((i) => ({ id: i.material_id, nome: i.nome, max: i.qtd, rot: "enviado(s)" }))} valor={q} setValor={setQ} testid={`mat-receber-${t.id}-itens`} />
      {cfg.selfie_recebimento && <Selfie onFoto={setFoto} label="SELFIE NO RECEBIMENTO (câmera)" />}
      <div className="flex flex-wrap items-end gap-2">
        <Button onClick={confirmar} data-testid={`mat-receber-confirmar-${t.id}`}>CONFIRMAR RECEBIMENTO</Button>
        <TextField label="Motivo da recusa" value={motivo} onChange={setMotivo} testid={`mat-recusa-motivo-${t.id}`} />
        <Button variant="outline" className="text-red-700" onClick={recusar} data-testid={`mat-recusar-${t.id}`}>RECUSAR</Button>
      </div>
    </Card>
  );
}

export function MatTransferir({ resp, cfg }) {
  const { user } = useAuth();
  const [pess, setPess] = useState([]);
  const [ori, setOri] = useState("");
  const [tem, setTem] = useState([]);
  const [q, setQ] = useState({});
  const [dest, setDest] = useState("");
  const [motivo, setMotivo] = useState("");
  const [fotoId, setFotoId] = useState(null);
  const [ts, setTs] = useState([]);
  const load = () => { api.get("/materiais/posse", { params: { corretor_id: ori } }).then((r) => setTem(r.data)).catch(() => setTem([])); api.get("/materiais/transferencias").then((r) => setTs(r.data)).catch(() => {}); };
  useEffect(() => { api.get("/materiais/pessoas").then((r) => setPess(r.data)).catch(() => {}); }, []);
  useEffect(load, [ori]); // eslint-disable-line
  const foto = async (f) => { const fd = new FormData(); fd.append("file", f); try { const { data } = await api.post("/materiais/fotos", fd); setFotoId(data.id); } catch (e) { toast.error(errMsg(e)); } };
  const enviar = async () => {
    const itens = Object.entries(q).filter(([, v]) => v > 0).map(([material_id, qtd]) => ({ material_id, qtd }));
    try { await api.post("/materiais/transferencias", { origem_id: ori || null, destino_id: dest, itens, motivo, foto_id: fotoId }); toast.success("Enviado: EM TRÂNSITO – aguardando recebimento"); setQ({}); setMotivo(""); setFotoId(null); load(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const receber = ts.filter((t) => t.situacao === "em_transito" && t.destino_id === user.id);
  return (
    <div className="space-y-4" data-testid="mat-transferir">
      {receber.map((t) => <Receber key={t.id} t={t} cfg={cfg} onFeito={load} />)}
      <Card className="space-y-3 p-4">
        <p className="font-semibold">Enviar material para outro corretor</p>
        {resp && <NativeSelect label="Quem envia" value={ori} onChange={(v) => { setOri(v); setQ({}); }} options={[{ value: "", label: `Eu (${user.name})` }, ...pess.map((p) => ({ value: p.id, label: p.name }))]} testid="mat-transf-origem" />}
        <Qtds opcoes={tem.map((t) => ({ id: t.material_id, nome: t.nome, max: t.qtd, rot: "em posse" }))} valor={q} setValor={setQ} testid="mat-transf-itens" />
        <NativeSelect label="Quem vai receber" value={dest} onChange={setDest} placeholder="Escolha…" options={pess.filter((p) => p.id !== (ori || user.id)).map((p) => ({ value: p.id, label: p.name }))} testid="mat-transf-destino" />
        <TextField label="Motivo/observação (opcional)" value={motivo} onChange={setMotivo} placeholder="ex.: passagem de plantão Tenda" testid="mat-transf-motivo" />
        <label className="block text-xs">Foto do material (opcional) <input type="file" accept="image/*" onChange={(e) => e.target.files[0] && foto(e.target.files[0])} data-testid="mat-transf-foto" />{fotoId && " ✓"}</label>
        <Button onClick={enviar} disabled={!dest} data-testid="mat-transf-enviar">Enviar</Button>
      </Card>
      <Card className="space-y-1 p-4" data-testid="mat-transf-lista"><p className="font-semibold">Transferências</p>
        {ts.length === 0 && <Empty>Nenhuma transferência.</Empty>}
        {ts.map((t) => <div key={t.id} className="border-b py-1 text-sm" data-testid={`mat-transf-${t.id}`}>
          <b>{t.origem_nome} → {t.destino_nome}</b> · {lista(t.itens)} · <span className="font-semibold" data-testid={`mat-transf-sit-${t.id}`}>{t.situacao_rotulo}</span> · {fmtDateTime(t.enviada_em)}
          {t.motivo_recusa && <span className="text-red-700"> · recusa: {t.motivo_recusa}</span>}
          {t.divergencia && <span className="text-orange-700"> · divergência {t.divergencia.situacao}: {lista(t.divergencia.itens)}</span>}
          {t.situacao === "em_transito" && t.origem_id === user.id && <Msgs col="transferencias" doc={t} reload={load} />}
        </div>)}
      </Card>
    </div>
  );
}

export function MatDevolver() {
  const [pess, setPess] = useState([]);
  const [cid, setCid] = useState("");
  const [tem, setTem] = useState([]);
  const [it, setIt] = useState({});
  useEffect(() => { api.get("/materiais/pessoas").then((r) => setPess(r.data)).catch(() => {}); }, []);
  useEffect(() => { setIt({}); if (cid) api.get("/materiais/posse", { params: { corretor_id: cid } }).then((r) => setTem(r.data)).catch(() => setTem([])); else setTem([]); }, [cid]);
  const set = (mid, k, v) => setIt({ ...it, [mid]: { estado: "bom", qtd: 0, observacao: "", ...it[mid], [k]: v } });
  const salvar = async () => {
    const itens = Object.entries(it).filter(([, v]) => v.qtd > 0).map(([material_id, v]) => ({ material_id, ...v }));
    try { await api.post("/materiais/devolucoes", { corretor_id: cid, itens }); toast.success("Devolução registrada"); setCid(""); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="space-y-3 p-4" data-testid="mat-devolver">
      <NativeSelect label="Corretor que devolve" value={cid} onChange={setCid} placeholder="Escolha…" options={pess.map((p) => ({ value: p.id, label: p.name }))} testid="mat-dev-corretor" />
      {cid && tem.length === 0 && <Empty>Nenhum material em posse.</Empty>}
      {tem.map((t) => (
        <div key={t.material_id} className="flex flex-wrap items-center gap-2 text-sm" data-testid={`mat-dev-item-${t.material_id}`}>
          <span className="w-48">{t.nome} <span className="text-xs text-muted-foreground">(em posse: {t.qtd})</span></span>
          <input type="number" min={0} max={t.qtd} className="w-20 rounded border px-2 py-1" value={it[t.material_id]?.qtd || ""} onChange={(e) => set(t.material_id, "qtd", Math.max(0, Math.min(t.qtd, Number(e.target.value) || 0)))} data-testid={`mat-dev-qtd-${t.material_id}`} />
          <select className="rounded border px-2 py-1" value={it[t.material_id]?.estado || "bom"} onChange={(e) => set(t.material_id, "estado", e.target.value)} data-testid={`mat-dev-estado-${t.material_id}`}>
            <option value="bom">Em bom estado</option><option value="avariado">Avariado</option><option value="perdido">Perdido</option></select>
          <input className="flex-1 rounded border px-2 py-1" placeholder="observação" value={it[t.material_id]?.observacao || ""} onChange={(e) => set(t.material_id, "observacao", e.target.value)} data-testid={`mat-dev-obs-${t.material_id}`} />
        </div>
      ))}
      {tem.length > 0 && <Button onClick={salvar} data-testid="mat-dev-salvar">Registrar devolução</Button>}
    </Card>
  );
}

const VAZIO = { nome: "", categoria: "outros", codigo: "", local_guarda: "", qtd_total: 1, valor_unit: "", observacoes: "", tipo: "retornavel", estoque_min: "", foto_id: null };

function MatForm({ m, cfg, onClose, onSaved }) {
  const [f, setF] = useState(m ? { ...VAZIO, ...m, valor_unit: m.valor_unit ?? "", estoque_min: m.estoque_min ?? "" } : VAZIO);
  const foto = async (file) => { const fd = new FormData(); fd.append("file", file); try { const { data } = await api.post("/materiais/fotos", fd); setF({ ...f, foto_id: data.id }); } catch (e) { toast.error(errMsg(e)); } };
  const salvar = async () => {
    const b = { ...f, qtd_total: Number(f.qtd_total), valor_unit: f.valor_unit === "" ? null : Number(f.valor_unit), estoque_min: f.estoque_min === "" ? null : Number(f.estoque_min) };
    try { if (m) await api.put(`/materiais/${m.id}`, b); else await api.post("/materiais", b); toast.success("Material salvo"); onSaved(); } catch (e) { toast.error(errMsg(e)); }
  };
  const T = (k, l, type) => <TextField label={l} type={type} value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} testid={`mat-form-${k}`} />;
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-w-lg" data-testid="mat-form">
        <DialogHeader><DialogTitle>{m ? "Editar material" : "Novo material"}</DialogTitle></DialogHeader>
        <div className="grid gap-2 sm:grid-cols-2">
          {T("nome", "Nome *")}
          <NativeSelect label="Categoria" value={f.categoria} onChange={(v) => setF({ ...f, categoria: v })} options={cfg.categorias.map((c) => ({ value: c, label: c }))} testid="mat-form-categoria" />
          {T("codigo", "Código/patrimônio (opcional)")}{T("local_guarda", "Local de guarda")}
          {T("qtd_total", "Quantidade total *", "number")}{T("valor_unit", "Valor unitário R$ (opcional)", "number")}
          <NativeSelect label="Tipo" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={[{ value: "retornavel", label: "Retornável (fica com quem retirou)" }, { value: "consumivel", label: "Consumível (baixa na retirada)" }]} testid="mat-form-tipo" />
          {T("estoque_min", "Alerta de estoque mínimo (opcional)", "number")}
        </div>
        {T("observacoes", "Observações")}
        <label className="block text-xs">Foto <input type="file" accept="image/*" onChange={(e) => e.target.files[0] && foto(e.target.files[0])} data-testid="mat-form-foto" />{f.foto_id && " ✓"}</label>
        <Button onClick={salvar} data-testid="mat-form-salvar">Salvar</Button>
      </DialogContent>
    </Dialog>
  );
}

export function MatCadastro({ cfg }) {
  const [ms, setMs] = useState([]);
  const [ed, setEd] = useState(undefined);
  const load = () => api.get("/materiais").then((r) => setMs(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-3" data-testid="mat-cadastro">
      <Button onClick={() => setEd(null)} data-testid="mat-novo">Novo material</Button>
      {ms.length === 0 && <Empty>Nenhum material cadastrado.</Empty>}
      {ms.map((m) => (
        <Card key={m.id} className="flex flex-wrap items-center gap-3 p-3" data-testid={`mat-item-${m.id}`}>
          {m.foto_id && <img src={authUrl(`/materiais/fotos/${m.foto_id}`)} alt="" className="h-12 w-12 rounded object-cover" />}
          <div className="flex-1 text-sm"><b>{m.nome}</b> <span className="text-xs text-muted-foreground">{m.categoria} · {TIPO_ROT[m.tipo]}{m.codigo ? ` · ${m.codigo}` : ""}{m.local_guarda ? ` · ${m.local_guarda}` : ""}</span>
            <p className="text-xs" data-testid={`mat-item-contagem-${m.id}`}>Total {m.qtd_total} · na imobiliária <b>{m.disponivel}</b> · com corretores {m.em_posse} · em trânsito {m.em_transito} · baixados {m.baixado_total}{m.abaixo_minimo ? " · ABAIXO DO MÍNIMO" : ""}</p></div>
          <Button size="sm" variant="outline" onClick={() => setEd(m)} data-testid={`mat-editar-${m.id}`}>Editar</Button>
          <Button size="sm" variant="ghost" className="text-red-600" onClick={() => window.confirm("Excluir este material?") && api.delete(`/materiais/${m.id}`).then(load).catch((e) => toast.error(errMsg(e)))} data-testid={`mat-excluir-${m.id}`}>Excluir</Button>
        </Card>
      ))}
      {ed !== undefined && <MatForm m={ed} cfg={cfg} onClose={() => setEd(undefined)} onSaved={() => { setEd(undefined); load(); }} />}
    </div>
  );
}

export function MatPainel({ rev }) {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/materiais/painel").then((r) => setD(r.data)).catch(() => {}); }, [rev]);
  if (!d) return null;
  const B = ({ t, children, testid }) => <Card className="space-y-1 p-3" data-testid={testid}><p className="text-sm font-semibold">{t}</p>{children}</Card>;
  return (
    <div className="grid gap-3 lg:grid-cols-2" data-testid="mat-painel">
      <B t="Estoque disponível na imobiliária" testid="mat-painel-estoque">{d.materiais.map((m) => <p key={m.id} className={`text-xs ${m.abaixo_minimo ? "font-semibold text-red-700" : ""}`}>{m.nome}: {m.disponivel} de {m.qtd_total}{m.abaixo_minimo ? ` (mínimo ${m.estoque_min})` : ""}</p>)}</B>
      <B t="Materiais em posse dos corretores" testid="mat-painel-posse">{d.por_corretor.length === 0 ? <p className="text-xs text-muted-foreground">Nenhum.</p> : d.por_corretor.map((c) => <p key={c.corretor_id} className="text-xs"><b>{c.corretor_nome}</b>: {lista(c.itens)}</p>)}</B>
      <B t={`Transferências em trânsito (${d.em_transito.length})`} testid="mat-painel-transito">{d.em_transito.map((t) => <p key={t.id} className="text-xs">{t.origem_nome} → {t.destino_nome}: {lista(t.itens)} · {fmtDateTime(t.enviada_em)}</p>)}</B>
      <B t={`Divergências (${d.divergencias.length})`} testid="mat-painel-divergencias">{d.divergencias.map((t) => <div key={t.id} className="text-xs">{t.origem_nome} → {t.destino_nome}: faltaram {lista(t.divergencia.itens)}
        {d.responsavel && <span className="ml-1 inline-flex gap-1">{[["origem", "Volta p/ quem enviou"], ["destino", "Encontrado c/ quem recebeu"], ["perdido", "Baixar como perdido"]].map(([a, l]) =>
          <Button key={a} size="sm" variant="outline" className="h-6 px-2 text-[11px]" onClick={() => api.post(`/materiais/transferencias/${t.id}/divergencia`, { acao: a }).then(() => api.get("/materiais/painel").then((r) => setD(r.data))).catch((e) => toast.error(errMsg(e)))} data-testid={`mat-div-${a}-${t.id}`}>{l}</Button>)}</span>}</div>)}</B>
      {d.responsavel && <B t="Avariados / perdidos" testid="mat-painel-baixas">{d.baixas.slice(0, 20).map((m) => <p key={m.id} className="text-xs">{fmtDateTime(m.em)} · {m.tipo_rotulo}: {m.qtd} × {m.material_nome} · {m.responsavel_nome || m.de_nome}{m.valor ? ` · R$ ${m.valor.toFixed(2)}` : ""}</p>)}</B>}
      <B t={`Abaixo do estoque mínimo (${d.abaixo_minimo.length})`} testid="mat-painel-minimo">{d.abaixo_minimo.map((m) => <p key={m.id} className="text-xs text-red-700">{m.nome}: {m.disponivel} (mínimo {m.estoque_min})</p>)}</B>
    </div>
  );
}

export function MatHistorico({ resp }) {
  const { user } = useAuth();
  const [f, setF] = useState({ material_id: "", categoria: "", corretor_id: "", tipo: "", local_evento: "", de: "", ate: "" });
  const [d, setD] = useState({ movimentos: [], tipos: {} });
  const [ms, setMs] = useState([]);
  const [pess, setPess] = useState([]);
  const [cfg, setCfg] = useState({ categorias: [] });
  const [posse, setPosse] = useState(null);
  useEffect(() => { api.get("/materiais").then((r) => setMs(r.data)); api.get("/materiais/config").then((r) => setCfg(r.data)); if (resp) api.get("/materiais/pessoas").then((r) => setPess(r.data)); }, [resp]);
  const load = () => api.get("/materiais/historico", { params: f }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); const c = f.corretor_id || (!resp ? user.id : ""); if (c) api.get("/materiais/posse", { params: { corretor_id: c } }).then((r) => setPosse(r.data)); else setPosse(null); }, [f]); // eslint-disable-line
  const S = (k, l, opts) => <NativeSelect label={l} value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} placeholder="Todos" options={opts} testid={`mat-hist-${k}`} />;
  const mat = ms.find((m) => m.id === f.material_id);
  const corrigir = (m) => { const o = window.prompt("Observação de correção (fica registrada):"); if (o) api.post(`/materiais/historico/${m.id}/correcao`, { observacao: o }).then(load).catch((e) => toast.error(errMsg(e))); };
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  return (
    <div className="space-y-3" data-testid="mat-historico">
      <Card className="grid gap-2 p-3 md:grid-cols-4">
        {S("material_id", "Material", ms.map((m) => ({ value: m.id, label: m.nome })))}
        {S("categoria", "Categoria", cfg.categorias.map((c) => ({ value: c, label: c })))}
        {resp && S("corretor_id", "Corretor", pess.map((p) => ({ value: p.id, label: p.name })))}
        {S("tipo", "Movimentação", Object.entries(d.tipos).map(([value, label]) => ({ value, label })))}
        <TextField label="Local/plantão ou evento" value={f.local_evento} onChange={(v) => setF({ ...f, local_evento: v })} testid="mat-hist-evento" />
        <DateField label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="mat-hist-de" />
        <DateField label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="mat-hist-ate" />
        <div className="flex items-end gap-2"><a href={authUrl(`/materiais/historico/exportar?formato=xlsx&${qs}`)} data-testid="mat-hist-excel"><Button variant="outline" size="sm">Excel</Button></a>
          <a href={authUrl(`/materiais/historico/exportar?formato=pdf&${qs}`)} data-testid="mat-hist-pdf"><Button variant="outline" size="sm">PDF</Button></a></div>
      </Card>
      {mat && <Card className="p-3 text-sm" data-testid="mat-hist-com-quem"><b>{mat.nome}</b> – com quem está hoje: na imobiliária {mat.disponivel}{mat.com_corretores.map((c) => ` · ${c.corretor_nome}: ${c.qtd}`).join("")}{mat.em_transito ? ` · em trânsito ${mat.em_transito}` : ""}</Card>}
      {posse && <Card className="p-3 text-sm" data-testid="mat-hist-posse">Em posse agora: {posse.length ? lista(posse) : "nada"}</Card>}
      <Card className="divide-y p-0" data-testid="mat-hist-lista">
        {d.movimentos.length === 0 && <Empty>Nenhuma movimentação.</Empty>}
        {d.movimentos.map((m) => (
          <div key={m.id} className="flex flex-wrap items-start gap-2 p-2 text-xs" data-testid={`mat-mov-${m.id}`}>
            <span className="w-32 shrink-0 tabular-nums">{fmtDateTime(m.em)}</span>
            <span className="w-44 shrink-0 font-semibold">{m.tipo_rotulo}</span>
            <span className="flex-1">{m.qtd ? `${m.qtd} × ` : ""}{m.material_nome}{m.de_nome ? ` · de ${m.de_nome}` : ""}{m.para_nome ? ` · para ${m.para_nome}` : ""}{m.local_evento ? ` · ${m.local_evento}` : ""}{m.estado ? ` · ${m.estado}` : ""}{m.valor ? ` · R$ ${m.valor.toFixed(2)}` : ""}{m.obs ? ` · ${m.obs}` : ""} · por {m.por}
              {m.foto_id && <a className="ml-1 underline" href={authUrl(`/materiais/fotos/${m.foto_id}`)} target="_blank" rel="noreferrer">foto</a>}</span>
            {user.role === "ADMIN" && m.tipo !== "correcao" && <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]" onClick={() => corrigir(m)} data-testid={`mat-mov-corrigir-${m.id}`}>Observação de correção</Button>}
          </div>
        ))}
      </Card>
    </div>
  );
}

const CARGOS = [["SDR", "SDR"], ["CONTROLADOR_CHAVES", "Controlador de chaves"], ["SUPERVISOR", "Supervisor"], ["GERENTE", "Gerente"], ["GERENTE_ADM", "Gerente Administrativo"]];

export function MatCfg({ controladorCriado, podeSalvar }) {
  const [c, setC] = useState(null);
  const [cats, setCats] = useState("");
  useEffect(() => { api.get("/materiais/config").then((r) => { setC(r.data); setCats(r.data.categorias.join(", ")); }).catch(() => {}); }, []);
  if (!c) return null;
  const salvar = () => api.put("/materiais/config", { ...c, categorias: cats.split(",").map((x) => x.trim()).filter(Boolean) }).then(() => toast.success("Materiais salvos")).catch((e) => toast.error(errMsg(e)));
  return (
    <div className="space-y-3 border-t pt-4" data-testid="mat-cfg"><p className="font-semibold">Materiais (sem prazo, lembretes ou cobranças)</p>
      <TextField label="Categorias (separadas por vírgula)" value={cats} onChange={setCats} testid="mat-cfg-categorias" />
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={c.selfie_recebimento} onCheckedChange={(x) => setC({ ...c, selfie_recebimento: !!x })} data-testid="mat-cfg-selfie" />Selfie no recebimento de transferência</label>
      <div><p className="text-xs font-semibold">Cargos responsáveis pelo controle de materiais</p>
        <div className="flex flex-wrap gap-3">{CARGOS.filter(([v]) => v !== "CONTROLADOR_CHAVES" || controladorCriado).map(([v, l]) => <label key={v} className="flex items-center gap-1 text-sm">
          <Checkbox checked={c.cargos.includes(v)} onCheckedChange={(x) => setC({ ...c, cargos: x ? [...c.cargos, v] : c.cargos.filter((y) => y !== v) })} data-testid={`mat-cfg-cargo-${v}`} />{l}</label>)}</div></div>
      <p className="text-xs font-semibold">Modelos · campos: [nome] [materiais e quantidades] [link de confirmação] [nome da imobiliária] (transferência: [origem])</p>
      {[["confirmacao", "Confirmação de retirada"], ["transferencia", "Aviso de transferência"]].map(([k, l]) => <div key={k}><label className="text-xs">{l}</label>
        <textarea rows={3} className="w-full rounded border p-2 text-sm" value={c.modelos[k]} onChange={(e) => setC({ ...c, modelos: { ...c.modelos, [k]: e.target.value } })} data-testid={`mat-cfg-modelo-${k}`} /></div>)}
      {podeSalvar && <Button onClick={salvar} data-testid="mat-cfg-salvar">Salvar materiais</Button>}
    </div>
  );
}
