import RegrasComissao from "@/components/RegrasComissao";
import { MarcaTxt } from "@/components/Marca";
import { useEffect, useState, useRef } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { ProdutoAcoes } from "@/components/RodadaCrm";
import { toast } from "sonner";
import { toPng } from "html-to-image";
import { Upload, Trash2, Star, MessageCircle, Copy, ImageDown, FileText, Download, Film } from "lucide-react";
import { api, errMsg, fileUrl, fileDownloadUrl, brl, waNum } from "@/lib/api";
import VisualizadorArquivos, { ehImagem, ehVideo } from "@/components/VisualizadorArquivos";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field } from "@/components/Kit";
import { ClienteSelect } from "@/components/ClienteSelect";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { PromocaoCard } from "@/components/PromocaoCard";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import RuleEditor, { RegrasHistorico } from "@/components/RuleEditor";
import { MOTORES } from "@/pages/Loteamentos";
import DocsExigidos from "@/components/DocsExigidos";
import { pegarGps } from "@/lib/gps";
import { useConferirPonto } from "@/components/ConferirPonto";
import { useConfirmarMigracao } from "@/components/MigrarSubdivisao";
import LocaisProduto, { compartilharWhats } from "@/components/LocaisProduto";
import { avisarEspelhoMudou } from "@/lib/espelho";
import { SiteProduto } from "@/components/SiteAdmin";

const PASTAS = ["Fotos e vídeos", "Mapa/implantação", "Tabelas de preços", "Modelos de proposta", "Formulários em branco", "Memorial", "Book de vendas", "Regulamento"];
const DADOS = [["nome", "Nome"], ["loteadora", "Loteadora"], ["proprietaria", "Proprietária (na proposta)"], ["coligada", "Coligada"], ["cidade", "Cidade"], ["uf", "UF"], ["endereco", "Endereço"], ["lat", "Latitude"], ["lng", "Longitude"], ["area_total", "Área total"], ["qtd_quadras", "Quadras/Conjuntos"], ["qtd_lotes", "Lotes"], ["registro", "Registro/matrícula"], ["previsao_entrega", "Previsão de entrega"], ["contatos", "Contatos da loteadora"], ["status", "Status"]];

function PctMin({ l, setL, reload }) {
  const { user } = useAuth();
  const pode = ["ADMIN", "GERENTE"].includes(user?.role);
  const [v, setV] = useState(l.percentual_minimo_entrada ?? "");
  const salvar = async () => {
    try {
      const n = v === "" ? null : Number(String(v).replace(",", "."));
      const { data } = await api.put(`/loteamentos/${l.id}/percentual-minimo-entrada`, { percentual: n });
      setL({ ...l, percentual_minimo_entrada: data.percentual_minimo_entrada });
      reload?.();
      toast.success("Percentual mínimo de entrada salvo");
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="flex items-end gap-2" data-testid="lot-pct-min">
      <TextField className="w-56" label="Percentual mínimo de entrada (%)" type="number" step="0.01" value={v} onChange={setV} disabled={!pode} testid="lot-pct-min-input" />
      {pode && <Button variant="outline" onClick={salvar} data-testid="lot-pct-min-salvar">Salvar %</Button>}
      {l.motor === "unique" && <span className="pb-2 text-xs text-muted-foreground">Referência do Ato Urba na simulação</span>}
    </div>
  );
}

// Localização do produto: Gerente e acima coletam pelo GPS do celular, no próprio local, quantas vezes precisarem
const GESTAO_LOCAL = ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"];
function LocalizacaoProduto({ l, reload }) {
  const { user, can } = useAuth();
  const pode = GESTAO_LOCAL.includes(user?.role) || GESTAO_LOCAL.includes(user?.perfil) || can("loteamentos.gerenciar") || can("escala.gerenciar");
  const [busy, setBusy] = useState(false);
  const [dlgPonto, conferir] = useConferirPonto();
  const lat = l.lat === "" || l.lat == null ? null : Number(l.lat);
  const lng = l.lng === "" || l.lng == null ? null : Number(l.lng);
  const tem = lat != null && lng != null && !Number.isNaN(lat) && !Number.isNaN(lng);
  const coletar = async () => {
    setBusy(true);
    try {
      const g = await pegarGps();
      conferir({ ...g, titulo: `Conferir a localização de ${l.nome}`, onRecoletar: coletar, onSalvar: async () => {
        try { await api.put(`/loteamentos/${l.id}/localizacao`, g); toast.success("Localização do produto atualizada"); reload?.(); } catch (e) { toast.error(errMsg(e)); throw e; }
      } });
    } catch (e) { window.alert(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="rounded-lg border bg-secondary/40 p-3 text-sm" data-testid="lot-localizacao">
      {dlgPonto}
      <div className="flex flex-wrap items-center gap-2">
        {tem ? <span>📍 <b data-testid="lot-localizacao-coord">{lat}, {lng}</b>
          {l.localizacao_em && <span className="text-xs text-muted-foreground"> · coletada em {new Date(l.localizacao_em).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" })}{l.localizacao_por ? ` por ${l.localizacao_por}` : ""}{l.localizacao_precisao_m != null ? ` (±${l.localizacao_precisao_m} m)` : ""}</span>}
          {" "}<a className="text-xs text-primary underline" href={`https://www.google.com/maps?q=${lat},${lng}`} target="_blank" rel="noreferrer" data-testid="lot-localizacao-mapa">Ver no mapa</a> <button type="button" className="text-xs font-semibold text-[#1fa855] underline" onClick={() => compartilharWhats(l.nome, lat, lng)} data-testid="lot-localizacao-whats">Compartilhar no WhatsApp</button></span>
          : <span className="font-semibold text-red-700" data-testid="lot-sem-localizacao">📍 Produto sem localização cadastrada</span>}
        {pode && <Button size="sm" variant="outline" disabled={busy} onClick={coletar} data-testid="lot-coletar-localizacao">{busy ? "Obtendo localização…" : tem ? "Coletar localização de novo" : "Coletar localização (estou no local)"}</Button>}
      </div>
      {pode && <p className="mt-1 text-xs text-muted-foreground">Colete pelo celular, no próprio produto (de preferência na entrada ou no stand), ao ar livre. Pode coletar de novo sempre que precisar. Essa localização também vale para o plantão quando o local não tem coordenadas próprias.</p>}
      <LocaisProduto l={l} pode={pode} reload={reload} />
    </div>
  );
}

function Dados({ l, setL, save, edit, reload }) {
  return (
    <Card className="space-y-4">
      <PctMin key={l.id} l={l} setL={setL} reload={reload} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {DADOS.map(([k, lb]) => <TextField key={k} label={lb} value={l[k]} onChange={(v) => setL({ ...l, [k]: v })} disabled={!edit} testid={`lot-${k}-input`} />)}
        <NativeSelect label="Motor de cálculo" value={l.motor} onChange={(v) => setL({ ...l, motor: v })} options={MOTORES} testid="lot-motor-select" />
        <NativeSelect label="Organização" value={l.organizacao} onChange={(v) => setL({ ...l, organizacao: v })} options={["Quadra", "Conjunto", "Condomínio"]} testid="lot-org-select" />
      </div>
      {[["descricao_curta", "Descrição curta (card)"], ["descricao", "Descrição"], ["diferenciais", "Diferenciais"], ["infraestrutura", "Infraestrutura"]].map(([k, lb]) => (
        <Field key={k} label={lb}><Textarea value={l[k] || ""} disabled={!edit} onChange={(e) => setL({ ...l, [k]: e.target.value })} data-testid={`lot-${k}-input`} /></Field>
      ))}
      {!l.subdivisoes?.length && (
        <label className="flex items-start gap-2 rounded-lg border p-3 text-sm" data-testid="lot-usa-espelho">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={l.usa_espelho ?? !!l.espelho_ligado} disabled={!edit} onChange={(e) => setL({ ...l, usa_espelho: e.target.checked })} data-testid="lot-usa-espelho-input" />
          <span><b>Usa espelho de vendas</b><br /><span className="text-muted-foreground">Ligado, o produto aparece na lista da tela Espelho. Se nenhum produto usar, o menu Espelho some para todos. Clique em Salvar dados para gravar.</span></span>
        </label>
      )}
      {!l.parent_id && (
        <label className="flex items-start gap-2 rounded-lg border p-3 text-sm" data-testid="lot-redistribuir-vencido">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={!!l.redistribuir_vencido} disabled={!edit} onChange={(e) => setL({ ...l, redistribuir_vencido: e.target.checked })} data-testid="lot-redistribuir-vencido-input" />
          <span><b>Lead vencido volta para a roleta</b><br /><span className="text-muted-foreground">Quando o cronômetro de atendimento zera, o lead sai do corretor e vai automaticamente para o próximo da roleta deste produto. Lead próprio do corretor não sai dele. Clique em Salvar dados para gravar.</span></span>
        </label>
      )}
      {edit && <Button onClick={save} data-testid="lot-save-btn">Salvar dados</Button>}
      {l.regras && <PromocaoCard key={`promo-${l.id}`} l={l} reload={reload} />}
    </Card>
  );
}

function Arquivos({ l, reload, edit }) {
  const [pasta, setPasta] = useState(PASTAS[0]);
  const [ver, setVer] = useState(null); // { itens, i } das fotos/vídeos da pasta aberta em tela cheia
  const up = async (files) => {
    for (const f of files) {
      const fd = new FormData(); fd.append("pasta", pasta); fd.append("file", f);
      try { await api.post(`/loteamentos/${l.id}/arquivos`, fd); } catch (e) { toast.error(errMsg(e)); }
    }
    toast.success("Arquivo(s) enviado(s)"); reload();
  };
  const del = async (fid) => { await api.delete(`/loteamentos/${l.id}/arquivos/${fid}`); reload(); };
  const principal = async (fid) => { await api.put(`/loteamentos/${l.id}/foto-principal/${fid}`); reload(); };
  return (
    <div className="space-y-4">
      {edit && (
        <Card className="flex flex-wrap items-end gap-3">
          <NativeSelect className="w-64" label="Pasta" value={pasta} onChange={setPasta} options={PASTAS} testid="arq-pasta-select" placeholder="Pasta" />
          <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-white"><Upload className="h-4 w-4" /> Enviar arquivos
            <input type="file" multiple className="hidden" data-testid="arq-upload-input" onChange={(e) => up([...e.target.files])} /></label>
        </Card>
      )}
      {PASTAS.map((p) => {
        const fs = (l.arquivos || []).filter((a) => a.pasta === p);
        if (!fs.length) return null;
        return (
          <Card key={p}>
            <h4 className="mb-3 font-display font-semibold">{p}</h4>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
              {fs.map((a) => {
                const midias = fs.filter((x) => ehImagem(x) || ehVideo(x));
                const abrir = () => setVer({ itens: midias, i: midias.findIndex((x) => x.id === a.id) });
                return (
                <div key={a.id} className="group relative overflow-hidden rounded-lg border" data-testid={`arq-item-${a.id}`}>
                  {ehImagem(a)
                    ? <button type="button" onClick={abrir} className="block w-full cursor-zoom-in" title="Ampliar"><img src={fileUrl(a.id)} alt="" className="h-28 w-full object-cover" /></button>
                    : ehVideo(a)
                      ? <button type="button" onClick={abrir} className="flex h-28 w-full flex-col items-center justify-center gap-1 bg-muted/40 p-2 text-center text-xs" title="Assistir"><Film className="h-6 w-6" /><span className="line-clamp-2 break-all">{a.filename}</span></button>
                      : <a href={fileUrl(a.id)} target="_blank" rel="noreferrer" className="flex h-28 flex-col items-center justify-center gap-1 p-2 text-center text-xs" title="Abrir"><FileText className="h-6 w-6" /><span className="line-clamp-2 break-all">{a.filename}</span></a>}
                  <a href={fileDownloadUrl(a.id)} download={a.filename} className="flex items-center justify-center gap-1 border-t bg-muted/30 py-1.5 text-xs font-medium text-primary hover:bg-muted" title={`Baixar ${a.filename || ""}`} data-testid={`arq-baixar-${a.id}`}><Download className="h-3.5 w-3.5" /> Baixar</a>
                  {l.foto_principal_id === a.id && <span className="absolute left-1 top-1 rounded bg-amber-500 px-1.5 text-[10px] font-bold text-white">PRINCIPAL</span>}
                  {edit && (
                    <div className="absolute right-1 top-1 flex gap-1 opacity-0 transition-opacity group-hover:opacity-100">
                      {ehImagem(a) && <button className="rounded bg-white/90 p-1" onClick={() => principal(a.id)} title="Foto principal"><Star className="h-3 w-3" /></button>}
                      <button className="rounded bg-white/90 p-1" onClick={() => del(a.id)} title="Excluir"><Trash2 className="h-3 w-3" /></button>
                    </div>
                  )}
                </div>
                );
              })}
            </div>
          </Card>
        );
      })}
      <VisualizadorArquivos itens={ver?.itens || []} indice={ver ? ver.i : null} onIndice={(i) => setVer((v) => ({ ...v, i }))} onFechar={() => setVer(null)} />
    </div>
  );
}

export function CardEnvio({ l, edit, onSaveMsg }) {
  const [clientes, setClientes] = useState([]);
  const [cid, setCid] = useState("");
  const [card, setCard] = useState(null);
  const [tpl, setTpl] = useState(l.mensagem_card || "");
  const ref = useRef(null);
  useEffect(() => { api.get("/people", { params: { tipo: "cliente" } }).then((r) => setClientes(r.data)); }, []);
  useEffect(() => { api.get(`/loteamentos/${l.id}/card`, { params: { cliente_id: cid || undefined } }).then((r) => setCard(r.data)); }, [cid, l.id, l.mensagem_card]);
  const reg = (canal) => api.post(`/loteamentos/${l.id}/card/envio`, { cliente_id: cid || null, canal }).catch(() => {});
  const cli = clientes.find((c) => c.id === cid);
  const whats = () => {
    const ph = (cli?.whatsapp || "").replace(/\D/g, "");
    window.open(`https://wa.me/${ph ? waNum(ph) : ""}?text=${encodeURIComponent(card.mensagem)}`, "_blank");
    reg("WhatsApp");
  };
  const copy = async () => { await navigator.clipboard.writeText(card.mensagem); toast.success("Mensagem copiada"); reg("cópia"); };
  const img = async () => {
    const url = await toPng(ref.current, { cacheBust: true, pixelRatio: 2 });
    const a = document.createElement("a"); a.href = url; a.download = `card-${l.nome}.png`; a.click(); reg("imagem");
  };
  if (!card) return null;
  const m = card.minimos;
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div ref={ref} className="overflow-hidden rounded-2xl border bg-white shadow-sm" data-testid="card-preview">
        <div className="relative h-56 bg-gradient-to-br from-emerald-700 to-emerald-950">
          {l.foto_principal_id && <img src={fileUrl(l.foto_principal_id)} alt="" className="h-full w-full object-cover" crossOrigin="anonymous" />}
          <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 p-5 text-white">
            <p className="text-[11px] font-bold tracking-[0.25em] text-amber-400"><MarcaTxt /></p>
            <h3 className="font-display text-2xl font-bold">{l.nome}</h3>
          </div>
        </div>
        <div className="space-y-3 p-5">
          <p className="text-sm text-slate-600">{l.descricao_curta}</p>
          {l.diferenciais && <p className="text-xs text-slate-500">{l.diferenciais}</p>}
          <div className="grid grid-cols-3 gap-2 text-center">
            {[["A partir de", m?.a_partir_de], ["Entrada", m?.entrada_minima], ["Parcelas", m?.parcela_minima]].map(([k, v]) => (
              <div key={k} className="rounded-lg bg-emerald-50 p-2"><p className="text-[10px] uppercase text-emerald-800">{k}</p><p className="tabular text-sm font-bold text-emerald-900">{v ? brl(v) : "consulte"}</p></div>
            ))}
          </div>
          <p className="text-xs text-slate-500">{card.vars.corretor} · {card.vars.telefone_corretor}</p>
        </div>
      </div>
      <Card className="space-y-4">
        <ClienteSelect value={cid} onChange={setCid} clientes={clientes} novo={false} testid="card-cliente-select" placeholder="(sem cliente)" />
        <Field label="Mensagem pronta"><Textarea rows={7} value={card.mensagem} readOnly data-testid="card-mensagem" /></Field>
        <div className="flex flex-wrap gap-2">
          <Button onClick={whats} className="bg-[#1fa855] hover:bg-[#168a45]" data-testid="card-whatsapp-btn"><MessageCircle className="mr-1 h-4 w-4" /> WhatsApp</Button>
          <Button variant="outline" onClick={copy} data-testid="card-copy-btn"><Copy className="mr-1 h-4 w-4" /> Copiar</Button>
          <Button variant="outline" size="icon" className="justify-center" onClick={img} title="Baixar imagem" aria-label="Baixar imagem" data-testid="card-image-btn"><ImageDown className="h-4 w-4" /></Button>
        </div>
        {edit && (
          <div className="border-t pt-4">
            <Field label="Modelo da mensagem (variáveis: {cliente} {corretor} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO} {telefone_corretor} {loteamento} {a_partir_de} {entrada_minima} {parcela_minima} {link})">
              <Textarea rows={5} value={tpl} onChange={(e) => setTpl(e.target.value)} data-testid="card-template-input" />
            </Field>
            <Button className="mt-2" size="sm" onClick={() => onSaveMsg(tpl)} data-testid="card-template-save">Salvar modelo</Button>
          </div>
        )}
      </Card>
    </div>
  );
}

// Subdivisões do produto (ex.: Reserva do Vale › Mirante, Brisas; Unique › One, Two). Um nível só:
// o produto principal agrupa e cada subdivisão tem a sua tabela, lotes e regras.
function Subdivisoes({ l, edit, reload }) {
  const [todos, setTodos] = useState([]);
  const [nome, setNome] = useState("");
  const [motor, setMotor] = useState(l.motor || "padrao");
  const [existente, setExistente] = useState("");
  const [dlgMigrar, pedirMigracao] = useConfirmarMigracao();
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (edit) api.get("/loteamentos").then((r) => setTodos(r.data)).catch(() => {}); }, [edit, l.id]);
  const subs = l.subdivisoes || [];
  const ehSub = !!l.parent_id;
  const comFilhos = new Set(todos.map((x) => x.parent_id).filter(Boolean));
  const candidatos = todos.filter((x) => x.id !== l.id && !x.parent_id && !comFilhos.has(x.id)).map((x) => ({ value: x.id, label: x.nome }));
  const principais = todos.filter((x) => x.id !== l.id && !x.parent_id && (comFilhos.has(x.id) || !x.tabela_vigente)).map((x) => ({ value: x.id, label: x.nome }));
  const run = async (fn, ok) => { setBusy(true); try { await fn(); toast.success(ok); reload(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const criar = () => run(async () => { await api.post("/loteamentos", { nome: nome.trim(), motor, organizacao: l.organizacao, parent_id: l.id }); setNome(""); }, "Subdivisão criada");
  // Se o produto já está em uso (leads, roleta, plantão, links), o sistema pergunta e leva essas ligações para o principal
  const putPrincipal = async (fid, pid) => {
    try { return (await api.put(`/loteamentos/${fid}/principal`, { parent_id: pid || null })).data; } catch (e) {
      const d = e?.response?.data?.detail;
      if (e?.response?.status !== 409 || d?.code !== "produto_em_uso") throw e;
      if (!(await pedirMigracao(d))) return null;
      return (await api.put(`/loteamentos/${fid}/principal`, { parent_id: pid, migrar: true })).data;
    }
  };
  const vincular = async (fid, pid) => {
    setBusy(true);
    try {
      const r = await putPrincipal(fid, pid);
      if (!r) return;
      const lev = Object.entries(r.migrado || {}).filter(([k, n]) => n && k !== "ponto_herdado").map(([k, n]) => `${n} ${k}`).join(", ");
      toast.success(pid ? "Produto colocado como subdivisão" + (lev ? ` (levado para o principal: ${lev})` : "") : "Produto voltou a ser principal");
      if (r.aviso) toast.warning(r.aviso, { duration: 12000 });
      setExistente(""); reload();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const tirar = (s) => { if (window.confirm(`Tirar ${s.nome} das subdivisões de ${l.nome}? Ele volta a aparecer como produto separado.`)) vincular(s.id, null); };

  if (ehSub) {
    return (
      <Card className="mb-4" data-testid="lot-subdivisao-de">
      {dlgMigrar}
        <p className="text-sm">Subdivisão de <Link to={`/loteamentos/${l.parent_id}`} className="font-semibold text-primary underline">{l.principal?.nome || "produto principal"}</Link></p>
        {edit && (
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <NativeSelect className="w-64" label="Mudar para subdivisão de" value={existente} onChange={setExistente} options={principais.filter((o) => o.value !== l.parent_id)} placeholder="Escolha o produto principal" testid="lot-mudar-principal" />
            <Button variant="outline" disabled={busy || !existente} onClick={() => vincular(l.id, existente)} data-testid="lot-mudar-principal-salvar">Mudar</Button>
            <Button variant="ghost" disabled={busy} onClick={() => { if (window.confirm(`Tirar ${l.nome} da subdivisão? Ele volta a ser um produto separado.`)) vincular(l.id, null); }} data-testid="lot-tirar-subdivisao">Tirar da subdivisão</Button>
          </div>
        )}
      </Card>
    );
  }
  if (!subs.length && !edit) return null;
  return (
    <Card className="mb-4" data-testid="lot-subdivisoes">
      {dlgMigrar}
      <h3 className="font-display text-lg font-semibold">Subdivisões</h3>
      {subs.length > 0 ? (
        <div className="mt-2 flex flex-wrap gap-2">
          {subs.map((s) => (
            <span key={s.id} className="inline-flex items-center gap-1 rounded-full border bg-card px-3 py-1 text-sm">
              <Link to={`/loteamentos/${s.id}`} className="hover:underline" data-testid={`lot-sub-${s.id}`}>{s.nome}{s.proprietaria ? ` — ${s.proprietaria}` : ""}{s.desativado ? " (desativada)" : ""}</Link>
              {edit && <button type="button" title="Tirar da subdivisão" className="ml-1 text-muted-foreground hover:text-red-600" disabled={busy} onClick={() => tirar(s)} data-testid={`lot-sub-tirar-${s.id}`}><Trash2 className="h-3.5 w-3.5" /></button>}
            </span>
          ))}
        </div>
      ) : <p className="mt-1 text-sm text-muted-foreground">Este produto não tem subdivisões. Use quando o empreendimento tem partes com tabela própria (ex.: Mirante e Brisas no Reserva do Vale, One e Two no Unique).</p>}
      {edit && (l.tem_lotes && !subs.length ? (
        <p className="mt-3 rounded-lg bg-amber-50 p-2 text-sm text-amber-900" data-testid="lot-sub-bloqueado">Este produto já tem tabela/lotes, então não pode receber subdivisões. Crie um produto principal (ex.: só "Unique") em Produtos › Novo produto e, na tela dele, coloque este produto e as outras partes como subdivisões.</p>
      ) : (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <div className="flex flex-wrap items-end gap-2">
            <TextField className="w-56" label="Nova subdivisão" value={nome} onChange={setNome} placeholder="Ex.: Mirante do Vale" testid="lot-sub-nome" />
            <NativeSelect className="w-48" label="Motor de cálculo" value={motor} onChange={setMotor} options={MOTORES} allowEmpty={false} testid="lot-sub-motor" />
            <Button disabled={busy || !nome.trim()} onClick={criar} data-testid="lot-sub-criar">Criar subdivisão</Button>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <NativeSelect className="w-64" label="Ou colocar um produto já cadastrado" value={existente} onChange={setExistente} options={candidatos} placeholder="Escolha o produto" testid="lot-sub-existente" />
            <Button variant="outline" disabled={busy || !existente} onClick={() => vincular(existente, l.id)} data-testid="lot-sub-vincular">Colocar como subdivisão</Button>
          </div>
        </div>
      ))}
    </Card>
  );
}

export default function LoteamentoDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { can } = useAuth();
  const [l, setL] = useState(null);
  const [regras, setRegras] = useState(null);
  const edit = can("loteamentos.gerenciar");
  const load = () => api.get(`/loteamentos/${id}`).then((r) => { setL(r.data); setRegras(r.data.regras); });
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  if (!l) return null;
  const save = async (body = l) => { try { await api.put(`/loteamentos/${id}`, body); toast.success("Produto salvo com sucesso"); avisarEspelhoMudou(); load(); } catch (e) { toast.error(errMsg(e)); } };
  const saveRegras = async () => { try { await api.put(`/loteamentos/${id}/regras`, regras); toast.success("Regras salvas"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const leaf = !l.subdivisoes?.length;
  return (
    <div data-testid="loteamento-detail-page">
      <PageHead title={l.nome} sub={`Editar produto · ${l.cidade}/${l.uf} · ${l.organizacao} · ${l.loteadora || l.proprietaria || ""}`}>
        {leaf && l.espelho_ligado && <Button asChild variant="outline" className="rounded-full"><Link to={`/espelho?l=${l.id}`}>Ver espelho</Link></Button>}
        {!l.parent_id && <ProdutoAcoes l={l} onDone={(r) => (r?.produto_id ? navigate("/loteamentos") : window.location.reload())} />}
      </PageHead>
      {l.desativado && <p className="mb-3 rounded-lg bg-amber-50 p-2 text-sm font-semibold text-amber-900" data-testid="produto-desativado-aviso">Produto desativado por {l.desativado.por} em {new Date(l.desativado.em).toLocaleString("pt-BR")}{l.desativado.motivo ? ` – ${l.desativado.motivo}` : ""}</p>}
      <Subdivisoes l={l} edit={edit} reload={load} />
      <div className="mb-4"><LocalizacaoProduto l={l} reload={load} /></div>
      {!l.parent_id && <div className="mb-4"><SiteProduto l={l} pode={can("tabelas.gerenciar")} reload={load} /></div>}
      <Tabs defaultValue="dados">
        <TabsList className="mb-4 flex-wrap">
          <TabsTrigger value="dados" data-testid="tab-dados">Dados</TabsTrigger>
          {leaf && <TabsTrigger value="regras" data-testid="tab-regras">Regras comerciais</TabsTrigger>}
          {leaf && can("config.gerenciar") && <TabsTrigger value="docs" data-testid="tab-docs-exigidos">Documentos exigidos</TabsTrigger>}
          <TabsTrigger value="arquivos" data-testid="tab-arquivos">Arquivos</TabsTrigger>
          {leaf && can("card.enviar") && <TabsTrigger value="card" data-testid="tab-card">Card de apresentação</TabsTrigger>}
        </TabsList>
        <TabsContent value="dados"><Dados l={l} setL={setL} save={() => save()} edit={edit} reload={load} /></TabsContent>
        <TabsContent value="regras">
          <Card>
            <p className="mb-4 text-sm text-muted-foreground">Todos os percentuais, prazos, limites, taxas e faixas são parâmetros deste produto/subdivisão.</p>
            {regras && <RuleEditor regras={regras} onChange={setRegras} />}
            {edit && <Button className="mt-6" onClick={saveRegras} data-testid="regras-save-btn">Salvar regras</Button>}
            {edit && <RegrasHistorico key={JSON.stringify(l?.regras)} lid={id} />}
          </Card>
          <div className="mt-6"><RegrasComissao lid={id} /></div>
        </TabsContent>
        <TabsContent value="arquivos"><Arquivos l={l} reload={load} edit={edit || can("loteamentos.arquivos")} /></TabsContent>
        <TabsContent value="docs"><DocsExigidos lid={id} /></TabsContent>
        <TabsContent value="card"><CardEnvio l={l} edit={edit} onSaveMsg={(m) => save({ ...l, mensagem_card: m })} /></TabsContent>
      </Tabs>
    </div>
  );
}
