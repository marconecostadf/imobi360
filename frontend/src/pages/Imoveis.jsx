import { useEffect, useState } from "react";
import { nomeMarca } from "@/components/Marca";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Upload, Star, FileText, Trash2, CheckCircle2, Circle, AlertTriangle, MessageCircle, Copy, X, Camera } from "lucide-react";
import { api, errMsg, brl, fileUrl, maskCEP, viaCep, digits, fmtDate, waNum } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty, TextField, NativeSelect, Field } from "@/components/Kit";
import { BuscaCliente, clienteOpts } from "@/components/ClienteSelect";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DateField } from "@/components/Inputs";
import { ChavesImovel } from "@/components/ChavesCfg";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { ComissaoImovel, ProprietarioRapido, EnderecoFields, usePaises } from "@/components/Rodada11b";
import { LinkCadastroBtn } from "@/components/LinkCadastro";
import { TerceirosBox, Selos, Cronometro } from "@/components/ImovelTerceiros";

const ST = { disponivel: "Disponível", reservado: "Reservado", vendido: "Vendido", suspenso: "Suspenso", aguardando_autorizacao: "Aguardando autorização" };
const stCls = { disponivel: "st-disponivel", reservado: "st-reservado", vendido: "st-vendido", suspenso: "st-indisponivel", aguardando_autorizacao: "st-reservado" };
const DOCS = ["Certidão de matrícula", "Certidão de ônus", "Contrato de exclusividade", "Boleto do financiamento"];
const COND = [["cond_nome", "Condomínio"], ["cond_valor", "Valor do condomínio", "number"], ["cond_portaria", "Portaria"], ["cond_lazer", "Lazer"]];
const CASA = [["quartos", "Quartos", "number"], ["suites", "Suítes", "number"], ["banheiros", "Banheiros", "number"], ["vagas", "Vagas", "number"], ["area_construida", "Área construída (m²)", "number"]];
const APTO = [["andar", "Andar", "number"], ["elevador", "Elevador (sim/não)"]];
const LOTE = [["area", "Área (m²)", "number"], ["frente", "Frente (m)", "number"], ["fundo", "Fundo (m)", "number"], ["posicao", "Esquina/meio"], ["topografia", "Topografia"]];
const SALA = [["area_util", "Área útil (m²)", "number"], ["banheiros", "Banheiros", "number"], ["vagas", "Vagas", "number"], ["galeria", "Shopping/galeria"]];
const CHACARA = [["area_m2", "Área (m²)", "number"], ["area_ha", "Área (ha)", "number"], ["agua", "Água"], ["energia", "Energia"], ["benfeitorias", "Benfeitorias"]];
export function camposTipo(t = "") {
  const s = String(t || "").toLowerCase();
  let f = [];
  if (s.includes("condom")) f = f.concat(COND);
  if (s.startsWith("casa") || s.startsWith("apart")) f = f.concat(CASA);
  if (s.startsWith("apart")) f = f.concat(APTO);
  if (s.startsWith("lote")) f = f.concat(LOTE);
  if (s.startsWith("sala") || s.startsWith("loja")) f = f.concat(SALA);
  if (s.startsWith("chác") || s.startsWith("chac")) f = f.concat(CHACARA);
  return f;
}
const END = [["cep", "CEP"], ["logradouro", "Logradouro"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"], ["quadra", "Quadra"], ["lote", "Lote"], ["conjunto", "Conjunto"], ["condominio", "Condomínio"], ["bloco", "Bloco"], ["unidade", "Unidade"]];
const QUIT = [["valor_venda", "Valor de venda"], ["iptu", "IPTU"], ["condominio", "Condomínio"]];
const AGIO = [["valor_agio", "Valor do ágio"], ["valor_parcela", "Valor da parcela"], ["valor_pago", "Valor pago até a captação"], ["saldo_devedor", "Saldo devedor"], ["parcelas_pagas", "Parcelas pagas"], ["parcelas_restantes", "Parcelas restantes"], ["credor", "Banco/loteadora credora", "text"], ["indice", "Índice de correção", "text"], ["condominio", "Condomínio"], ["iptu", "IPTU"]];

function Grid({ defs, obj, set, prefix }) {
  return <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{defs.map(([k, l, t]) => <TextField key={k} label={l} type={t === "text" ? "text" : t || "text"} value={obj?.[k]} onChange={(v) => set(k, v)} testid={`${prefix}-${k}`} />)}</div>;
}

function Form({ i, setI, tipos, pessoas, setPessoas, users, gestor, reload }) {
  const paises = usePaises();
  const s = (k) => (v) => setI({ ...i, [k]: v });
  const sub = (k) => (f, v) => setI({ ...i, [k]: { ...(i[k] || {}), [f]: v } });
  const setEnd = async (f, v) => {
    if (f === "cep") v = maskCEP(v);
    setI((x) => ({ ...x, endereco: { ...(x.endereco || {}), [f]: v } }));
    if (f === "cep" && digits(v).length === 8) { const r = await viaCep(v).catch(() => null); if (r) setI((x) => ({ ...x, endereco: { ...x.endereco, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } })); }
  };
  const sit = i.situacao || {};
  const total = sit.tipo === "agio" ? Number(sit.valor_agio || 0) + Number(sit.saldo_devedor || 0) : Number(sit.valor_venda || 0);
  const props = i.proprietarios || [];
  return (
    <div className="space-y-6">
      <Card className="grid gap-4 sm:grid-cols-3">
        <TextField className="sm:col-span-2" label="Título" value={i.titulo} onChange={s("titulo")} testid="imovel-titulo" />
        <NativeSelect label="Tipo" value={i.tipo} onChange={s("tipo")} options={tipos} testid="imovel-tipo" />
        <NativeSelect label="Status" value={i.status} onChange={s("status")} options={Object.entries(ST).map(([value, label]) => ({ value, label }))} testid="imovel-status" />
        <Field label="Descrição" className="sm:col-span-2"><Textarea value={i.descricao || ""} onChange={(e) => s("descricao")(e.target.value)} data-testid="imovel-descricao" /></Field>
      </Card>
      {camposTipo(i.tipo).length > 0 && <Card><h3 className="mb-3 font-display font-semibold">Características — {i.tipo}</h3><Grid defs={camposTipo(i.tipo)} obj={i.dados} set={sub("dados")} prefix="dados" /></Card>}
      <Card><h3 className="mb-3 font-display font-semibold">Endereço</h3>
        <EnderecoFields v={i.endereco || {}} set={(e) => setI((x) => ({ ...x, endereco: e }))} paises={paises} testid="imovel-end" />
        <div className="mt-3"><Grid defs={END.slice(7)} obj={i.endereco} set={setEnd} prefix="imovel-end" /></div></Card>
      <Card>
        <div className="mb-3 flex items-center gap-3"><h3 className="font-display font-semibold">Situação</h3>
          {["quitado", "agio"].map((t) => <button key={t} onClick={() => sub("situacao")("tipo", t)} data-testid={`situacao-${t}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${(sit.tipo || "quitado") === t ? "bg-primary text-white" : ""}`}>{t === "agio" ? "Ágio" : "Quitado"}</button>)}
        </div>
        <Grid defs={(sit.tipo === "agio" ? AGIO : QUIT).map(([k, l, t]) => [k, l, t || "number"])} obj={sit} set={sub("situacao")} prefix="sit" />
        <p className="mt-3 text-sm">Valor total do negócio{sit.tipo === "agio" ? " (ágio + saldo devedor)" : ""}: <b className="tabular" data-testid="imovel-valor-total">{brl(total)}</b></p>
      </Card>
      <Card>
        <h3 className="mb-3 font-display font-semibold">Proprietário(s)</h3>
        {props.map((p, k) => (
          <div key={k} className="mb-2 flex items-end gap-2">
            <Field className="flex-1" label="Pessoa"><BuscaCliente value={p.pessoa_id} onChange={(v) => s("proprietarios")(props.map((x, j) => (j === k ? { ...x, pessoa_id: v } : x)))} opcoes={clienteOpts(pessoas)} testid={`prop-pessoa-${k}`} /></Field>
            {p.cadastro_incompleto && <span className="mb-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900" data-testid={`prop-incompleto-${k}`}>Cadastro incompleto</span>}
            <TextField className="w-28" label="%" type="number" value={p.pct} onChange={(v) => s("proprietarios")(props.map((x, j) => (j === k ? { ...x, pct: v } : x)))} testid={`prop-pct-${k}`} />
            <button className="pb-2" onClick={() => s("proprietarios")(props.filter((_, j) => j !== k))}><X className="h-4 w-4" /></button>
          </div>
        ))}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => s("proprietarios")([...props, { pessoa_id: "", pct: props.length ? 0 : 100 }])} data-testid="prop-add"><Plus className="h-3 w-3" /> proprietário</Button>
          <ProprietarioRapido onCriado={(p) => { setPessoas((ps) => (ps.some((x) => x.id === p.id) ? ps : [...ps, { id: p.id, nome: p.nome }])); setI((x) => { const pr = (x.proprietarios || []).filter((y) => y.pessoa_id); return { ...x, proprietarios: [...pr, { pessoa_id: p.id, nome: p.nome, pct: pr.length ? 0 : 100, cadastro_incompleto: p.cadastro_incompleto }] }; }); }} />
        </div>
        <p className="mt-1 text-xs text-muted-foreground">Escolha da base de pessoas ou use o cadastro rápido. A soma deve ser 100%.</p>
        {props.filter((p) => p.cadastro_incompleto && i.id).map((p) => (
          <div key={p.pessoa_id} className="mt-2 flex flex-wrap items-center gap-2 rounded-lg bg-amber-50 p-2 text-sm" data-testid={`prop-completar-${p.pessoa_id}`}>
            <span><b>{p.nome}</b>: cadastro incompleto</span>
            <Button size="sm" variant="outline" asChild><Link to={`/proprietarios/${p.pessoa_id}`} data-testid={`prop-completar-btn-${p.pessoa_id}`}>Completar cadastro do proprietário</Link></Button>
            <LinkCadastroBtn pessoaId={p.pessoa_id} tipo="proprietario" testid={`prop-link-${p.pessoa_id}`} />
          </div>))}
      </Card>
      <ComissaoImovel i={i} setI={setI} podeDividir={i.pode_dividir} reload={reload} />
      {gestor && i.id && <Card><GestaoBox i={i} users={users} /></Card>}
    </div>
  );
}

function GestaoBox({ i, users }) {
  const [cap, setCap] = useState(i.captador_id);
  const [vend, setVend] = useState(i.vendedor_id || "");
  const save = async () => { try { await api.post(`/imoveis/${i.id}/gestao`, { captador_id: cap, vendedor_id: vend }); toast.success("Gestão salva"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="grid items-end gap-3 sm:grid-cols-3">
      <NativeSelect label="Captador (transferir)" value={cap} onChange={setCap} options={users.filter((u) => u.active).map((u) => ({ value: u.id, label: u.name }))} testid="gestao-captador" />
      <NativeSelect label="Vendedor" value={vend} onChange={setVend} options={users.filter((u) => u.active).map((u) => ({ value: u.id, label: u.name }))} placeholder="(nenhum)" testid="gestao-vendedor" />
      <Button onClick={save} data-testid="gestao-save">Salvar captador/vendedor</Button>
    </div>
  );
}

function Docs({ i, reload }) {
  const [tipo, setTipo] = useState(DOCS[0]);
  const [val, setVal] = useState("");
  const [busy, setBusy] = useState(false);
  const up = async (f) => {
    const fd = new FormData(); fd.append("tipo", tipo); fd.append("validade", val); fd.append("ler_ia", tipo === "Boleto do financiamento" ? "true" : "false"); fd.append("file", f);
    setBusy(true);
    try {
      const { data } = await api.post(`/imoveis/${i.id}/documentos`, fd);
      if (data.extraido) {
        const sit = { ...(i.situacao || {}), tipo: "agio", valor_parcela: data.extraido.valor || i.situacao?.valor_parcela, credor: data.extraido.credor || i.situacao?.credor };
        await api.put(`/imoveis/${i.id}`, { ...i, situacao: sit });
        toast.success(`IA leu o boleto: parcela ${brl(data.extraido.valor)} · ${data.extraido.credor || ""}`);
      } else toast.success("Documento anexado");
      reload();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const hoje = new Date().toISOString().slice(0, 10);
  return (
    <Card>
      <div className="mb-4 grid gap-2 sm:grid-cols-2">
        {DOCS.map((d) => { const ok = (i.documentos || []).some((x) => x.tipo === d); return <p key={d} className="flex items-center gap-2 text-sm">{ok ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className="h-4 w-4 text-slate-300" />}{d}</p>; })}
      </div>
      {(i.documentos || []).map((d) => {
        const venc = d.validade && d.validade <= new Date(Date.now() + 15 * 864e5).toISOString().slice(0, 10);
        return (
          <div key={d.id} className="mb-2 flex items-center justify-between rounded-lg border px-3 py-2 text-sm">
            <a href={fileUrl(d.id)} target="_blank" rel="noreferrer" className="flex items-center gap-2 hover:underline"><FileText className="h-4 w-4" />{d.tipo} · {d.filename}</a>
            <span className="flex items-center gap-2">{d.validade && <span className={`text-xs ${venc ? "font-semibold text-red-600" : "text-muted-foreground"}`} data-testid={`doc-validade-${d.tipo}`}>{venc && <AlertTriangle className="mr-1 inline h-3 w-3" />}{d.validade < hoje ? "vencido" : "vence"} {fmtDate(d.validade)}</span>}
              {i.pode_editar && <button onClick={async () => { await api.delete(`/imoveis/${i.id}/documentos/${d.id}`); reload(); }}><Trash2 className="h-4 w-4 text-muted-foreground" /></button>}</span>
          </div>
        );
      })}
      {i.pode_editar && (
        <div className="mt-4 flex flex-wrap items-end gap-2">
          <NativeSelect className="w-60" label="Tipo" value={tipo} onChange={setTipo} options={DOCS} placeholder="Tipo" testid="imovel-doc-tipo" />
          {["Certidão de ônus", "Contrato de exclusividade"].includes(tipo) && <DateField label="Validade" value={val} onChange={setVal} min={new Date().toISOString().slice(0, 10)} testid="imovel-doc-validade" />}
          <label className={`inline-flex h-9 cursor-pointer items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-white ${busy ? "opacity-60" : ""}`}><Upload className="h-4 w-4" />{busy ? "Enviando…" : tipo === "Boleto do financiamento" ? "Enviar (IA lê o boleto)" : "Enviar"}
            <input type="file" accept="image/*,application/pdf" capture="environment" className="hidden" disabled={busy} onChange={(e) => e.target.files[0] && up(e.target.files[0])} data-testid="imovel-doc-upload" /></label>
        </div>
      )}
    </Card>
  );
}

function Galeria({ i, reload }) {
  const up = async (files) => { for (const f of files) { const fd = new FormData(); fd.append("file", f); await api.post(`/imoveis/${i.id}/fotos`, fd).catch((e) => toast.error(errMsg(e))); } reload(); };
  return (
    <Card>
      {i.pode_editar && <label title="Enviar fotos" aria-label="Enviar fotos" className="mb-4 inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-md bg-primary text-white"><Camera className="h-4 w-4" /><input type="file" multiple accept="image/*" className="hidden" onChange={(e) => up([...e.target.files])} data-testid="imovel-foto-upload" /></label>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {(i.fotos || []).map((f) => (
          <div key={f} className="group relative overflow-hidden rounded-lg border">
            <img src={fileUrl(f)} alt="" className="h-32 w-full object-cover" />
            {i.foto_principal_id === f && <span className="absolute left-1 top-1 rounded bg-amber-500 px-1.5 text-[10px] font-bold text-white">PRINCIPAL</span>}
            {i.pode_editar && <button className="absolute right-1 top-1 rounded bg-white/90 p-1 opacity-0 group-hover:opacity-100" onClick={async () => { await api.put(`/imoveis/${i.id}/foto-principal/${f}`); reload(); }}><Star className="h-3 w-3" /></button>}
          </div>
        ))}
      </div>
    </Card>
  );
}

function Envio({ i }) {
  const { user } = useAuth();
  const [pessoas, setPessoas] = useState([]);
  const [cid, setCid] = useState("");
  useEffect(() => { api.get("/people", { params: { tipo: "cliente" } }).then((r) => setPessoas(r.data)); }, []);
  const cli = pessoas.find((p) => p.id === cid);
  const link = `${window.location.origin}/p/i/${i.id}?c=${user.id}`;
  const msg = `Olá, ${cli?.nome?.split(" ")[0] || "tudo bem"}! Sou ${user.primeiro_nome}, ${user.cargo} da ${nomeMarca()}. Separei este imóvel que pode te interessar (${i.tipo?.toLowerCase()}): ${i.titulo}, por ${brl(i.valor_negocio || i.comissao_calc?.valor_negocio)}. Veja fotos e detalhes: ${link}`;
  const reg = (canal) => cid && api.post(`/people/${cid}/historico`, { tipo: "card", descricao: `Imóvel ${i.titulo} enviado via ${canal}` });
  return (
    <Card className="max-w-2xl space-y-3">
      {i.publicacao !== "aprovado" && <p className="text-sm text-amber-700">A página pública fica disponível após a aprovação da publicação.</p>}
      <Field label="Cliente"><BuscaCliente value={cid} onChange={setCid} opcoes={clienteOpts(pessoas)} vazio="(sem cliente)" testid="imovel-card-cliente" /></Field>
      <Textarea rows={5} readOnly value={msg} data-testid="imovel-card-msg" />
      <div className="flex gap-2">
        <Button className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => { window.open(`https://wa.me/${cli?.whatsapp ? waNum(cli.whatsapp) : ""}?text=${encodeURIComponent(msg)}`, "_blank"); reg("WhatsApp"); }} data-testid="imovel-card-whatsapp"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</Button>
        <Button variant="outline" onClick={() => { navigator.clipboard.writeText(msg); toast.success("Copiado"); reg("cópia"); }}><Copy className="mr-1 h-4 w-4" />Copiar</Button>
      </div>
    </Card>
  );
}

function Detalhe({ id }) {
  const nav = useNavigate();
  const { can, user } = useAuth();
  const [i, setI] = useState(null);
  const [tipos, setTipos] = useState([]);
  const [pessoas, setPessoas] = useState([]);
  const [users, setUsers] = useState([]);
  const [dec, setDec] = useState(null);
  const [motivo, setMotivo] = useState("");
  const isNew = id === "novo";
  const gestor = ["ADMIN", "GERENTE"].includes(user.role);
  const load = () => (isNew ? setI({ titulo: "", tipo: "", status: "disponivel", situacao: { tipo: "quitado" }, comissao: { modo: "pct" }, proprietarios: [], pode_editar: true }) : api.get(`/imoveis/${id}`).then((r) => setI(r.data)));
  useEffect(() => {
    load();
    api.get("/settings/general").then((r) => setTipos(r.data.imovel_tipos || []));
    api.get("/people", { params: { tipo: "proprietario" } }).then((r) => setPessoas(r.data));
    api.get("/users/options").then((r) => setUsers(r.data));
  }, [id]); // eslint-disable-line
  if (!i) return null;
  const save = async () => {
    try {
      if (isNew) { const { data } = await api.post("/imoveis", i); toast.success(data.publicacao === "pendente" ? "Imóvel cadastrado — aguardando aprovação do gerente" : "Imóvel cadastrado"); nav(`/imoveis/${data.id}`, { replace: true }); }
      else { await api.put(`/imoveis/${id}`, i); toast.success(["ajuste", "recusado"].includes(i.publicacao) && i.captador_id === user.id ? "Imóvel salvo e reenviado para aprovação do gerente" : "Imóvel salvo"); load(); }
    } catch (e) { toast.error(errMsg(e)); }
  };
  const decidir = async (decisao) => { try { await api.post(`/imoveis/${id}/publicacao`, { decisao, motivo }); toast.success({ aprovar: "Imóvel aprovado — disponível na carteira", devolver: "Devolvido ao captador para ajuste", recusar: "Imóvel recusado" }[decisao]); setDec(null); setMotivo(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div data-testid="imovel-detail-page">
      <PageHead title={isNew ? "Captar imóvel" : i.titulo} sub={isNew ? "Você ficará como captador." : `Captador: ${i.captador_name}${i.vendedor_name ? ` · Vendedor: ${i.vendedor_name}` : ""} · ${i.publicacao_label || i.publicacao}`}>
        {!isNew && i.publicacao === "pendente" && can("imoveis.aprovar") && <>
          <Button className="rounded-full" onClick={() => decidir("aprovar")} data-testid="imovel-aprovar-btn">Aprovar</Button>
          <Button variant="outline" className="rounded-full" onClick={() => setDec("devolver")} data-testid="imovel-devolver-btn">Devolver para ajuste</Button>
          <Button variant="outline" className="rounded-full text-red-600" onClick={() => setDec("recusar")} data-testid="imovel-recusar-btn">Recusar</Button>
        </>}
        {i.pode_editar && <Button className="rounded-full" onClick={save} data-testid="imovel-save-btn">{!isNew && ["ajuste", "recusado"].includes(i.publicacao) && i.captador_id === user.id ? "Salvar e reenviar" : "Salvar"}</Button>}
      </PageHead>
      {!isNew && (can("chaves.retirar") || can("chaves.controle")) && <div className="mb-4"><ChavesImovel imovelId={id} /></div>}
      {!isNew && i.publicacao !== "aprovado" && (
        <div className={`mb-4 rounded-lg p-3 text-sm ${i.publicacao === "pendente" ? "bg-amber-50 text-amber-900" : "bg-red-50 text-red-800"}`} data-testid="imovel-publicacao-aviso">
          <b>{i.publicacao_label}</b>{i.publicacao_motivo && <> — motivo: {i.publicacao_motivo} ({i.publicacao_por})</>}
          {i.publicacao === "pendente" && <span> · aguardando {i.gerente_nome || "o gerente master"}</span>}
          {["ajuste", "recusado"].includes(i.publicacao) && i.captador_id === user.id && <span> · corrija e salve para reenviar à aprovação.</span>}
        </div>
      )}
      <Dialog open={!!dec} onOpenChange={() => setDec(null)}>
        <DialogContent data-testid="imovel-decisao-dialog">
          <DialogHeader><DialogTitle>{dec === "devolver" ? "Devolver para ajuste" : "Recusar imóvel"}</DialogTitle></DialogHeader>
          <TextField label="Motivo" value={motivo} onChange={setMotivo} testid="imovel-decisao-motivo" />
          <DialogFooter><Button disabled={!motivo.trim()} onClick={() => decidir(dec)} data-testid="imovel-decisao-confirmar">Confirmar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      {!isNew && <div className="mb-4"><TerceirosBox i={i} reload={load} /></div>}
      {isNew ? <Form i={i} setI={setI} tipos={tipos} pessoas={pessoas} setPessoas={setPessoas} users={users} gestor={gestor} reload={load} /> : (
        <Tabs defaultValue="dados">
          <TabsList className="mb-4"><TabsTrigger value="dados">Dados</TabsTrigger><TabsTrigger value="docs" data-testid="tab-imovel-docs">Documentos</TabsTrigger><TabsTrigger value="fotos" data-testid="tab-imovel-fotos">Fotos</TabsTrigger><TabsTrigger value="envio" data-testid="tab-imovel-envio">Card de envio</TabsTrigger></TabsList>
          <TabsContent value="dados"><Form i={i} setI={setI} tipos={tipos} pessoas={pessoas} setPessoas={setPessoas} users={users} gestor={gestor} reload={load} /></TabsContent>
          <TabsContent value="docs"><Docs i={i} reload={load} /></TabsContent>
          <TabsContent value="fotos"><Galeria i={i} reload={load} /></TabsContent>
          <TabsContent value="envio"><Envio i={i} /></TabsContent>
        </Tabs>
      )}
    </div>
  );
}

const PUB = { pendente: "Aguardando aprovação", ajuste: "Devolvido para ajuste", recusado: "Recusado" };

export default function Imoveis() {
  const { id } = useParams();
  const { can } = useAuth();
  const [items, setItems] = useState([]);
  const [st, setSt] = useState("");
  const [cod, setCod] = useState(() => new URLSearchParams(window.location.search).get("codigo") || "");
  const [aba, setAba] = useState(() => new URLSearchParams(window.location.search).get("aba") || "carteira");
  const [nAprovar, setNAprovar] = useState(0);
  const aprova = can("imoveis.aprovar");
  useEffect(() => { !id && api.get("/imoveis", { params: { status: st || undefined, escopo: aba, codigo: cod || undefined } }).then((r) => setItems(r.data)).catch((e) => { toast.error(errMsg(e)); setItems([]); }); }, [id, st, aba, cod]);
  useEffect(() => { !id && aprova && api.get("/imoveis", { params: { escopo: "aprovar" } }).then((r) => setNAprovar(r.data.length)).catch(() => {}); }, [id, aprova, items]);
  if (id) return <Detalhe id={id} />;
  const abas = [["carteira", "Carteira"], ["meus", "Meus imóveis"], ...(aprova ? [["aprovar", `Imóveis a aprovar${nAprovar ? ` (${nAprovar})` : ""}`]] : [])];
  return (
    <div data-testid="imoveis-page">
      <PageHead title="Imóveis de terceiros" sub="Carteira captada pela equipe — todos os corretores podem vender.">
        {can("imoveis.editar") && <Button asChild className="rounded-full" data-testid="imovel-new-btn"><Link to="/imoveis/novo"><Plus className="mr-1 h-4 w-4" />Captar imóvel</Link></Button>}
      </PageHead>
      <div className="mb-3 flex flex-wrap gap-1 border-b">
        {abas.map(([k, l]) => <button key={k} onClick={() => { setAba(k); setSt(""); }} data-testid={`imoveis-aba-${k}`} className={`-mb-px border-b-2 px-4 py-2 text-sm font-semibold ${aba === k ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"}`}>{l}</button>)}
      </div>
      {aba !== "aprovar" && <div className="mb-4 flex flex-wrap gap-2">
        <input value={cod} onChange={(e) => setCod(e.target.value)} placeholder="Buscar pelo código" className="h-8 rounded-full border px-3 text-xs" data-testid="imoveis-busca-codigo" />
        {[["", "Todos"], ...Object.entries(ST)].map(([k, l]) => <button key={k} onClick={() => setSt(k)} data-testid={`imoveis-filter-${k || "todos"}`} className={`${k ? stCls[k] : ""} rounded-full border px-3 py-1 text-xs font-semibold ${st === k ? "ring-2 ring-offset-1" : ""}`}>{l}</button>)}
      </div>}
      {items.length === 0 ? <Empty>{cod ? `Nenhum imóvel com o código "${cod}".` : aba === "aprovar" ? "Nenhum imóvel aguardando aprovação." : aba === "meus" ? "Você ainda não captou imóveis." : "Nenhum imóvel na carteira."}</Empty> : (
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((i) => (
            <Link key={i.id} to={`/imoveis/${i.id}`} className="tile rise overflow-hidden rounded-xl border bg-card" data-testid={`imovel-card-${i.id}`}>
              <div className="relative h-40 bg-gradient-to-br from-emerald-800 to-emerald-950">
                {i.foto_principal_id && <img src={fileUrl(i.foto_principal_id)} alt="" className="h-full w-full object-cover" />}
                <span className="absolute left-3 top-3 rounded-full border bg-white px-2 py-0.5 text-[11px] font-bold text-slate-800 shadow-sm" data-testid={`imovel-status-${i.id}`}>{ST[i.status]}</span>
                {i.publicacao !== "aprovado" && <span className={`absolute right-3 top-3 rounded-full px-2 py-0.5 text-[10px] font-bold text-white ${i.publicacao === "pendente" ? "bg-amber-500" : "bg-red-600"}`} data-testid={`imovel-pub-${i.id}`}>{PUB[i.publicacao] || i.publicacao}</span>}
              </div>
              <div className="p-4">
                <p className="flex flex-wrap items-center gap-2 text-xs uppercase text-muted-foreground"><span className="font-mono font-bold text-foreground" data-testid={`imovel-codigo-${i.id}`}>{i.codigo}</span>{i.tipo}<Cronometro x={i.exclusividade} /></p>
                <Selos i={i} />
                <h3 className="font-display text-lg font-semibold">{i.titulo}</h3>
                <p className="text-xs text-muted-foreground">{i.endereco?.bairro} {i.endereco?.cidade && `· ${i.endereco.cidade}${i.endereco.uf ? `/${i.endereco.uf}` : ""}`}</p>
                <p className="mt-2 tabular font-semibold">{brl(i.valor_negocio)}{i.situacao?.tipo === "agio" && <span className="ml-1 text-xs font-normal text-muted-foreground">(ágio + saldo)</span>}</p>
                <p className="text-xs text-muted-foreground">Captador: {i.captador_name} · comissão {brl(i.comissao_calc?.total)}</p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
