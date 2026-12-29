import { VersoesGuia, motivoNova } from "@/components/VersoesGuia";
import { RelatorioVersoes } from "@/components/Rodada11b";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Download } from "lucide-react";
import { api, errMsg, digits, waNum } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { NovidadesEditor, NovidadesProxima } from "@/components/Novidades";
import { Checkbox } from "@/components/ui/checkbox";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const PERFIS = ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"];
const dBR = (s) => (s ? new Date(s).toLocaleString("pt-BR") : "—");
const ST = { rascunho: "Rascunho", publicada: "Publicada", suspensa: "Suspensa" };
const cmpV = (a, b) => { const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number); for (let i = 0; i < 3; i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0); } return 0; };
const VAZIO = { numero: "", notas: "", link: "", tipo: "opcional", versao_minima: "", perfis: PERFIS, plataformas: ["pwa", "web"] };

function Form({ v, onDone, info }) {
  const { meta } = useAuth();
  const [f, setF] = useState(v ? { ...v, plataformas: (v.plataformas || []).filter((p) => p !== "android") } : { ...VAZIO, numero: info?.build_web || "" });
  const webAlvo = true;
  const acimaWeb = webAlvo && info?.build_web && f.numero && cmpV(f.numero, info.build_web) > 0;
  const salvar = async () => {
    try { await (v ? api.put(`/app-versoes/${v.id}`, f) : api.post("/app-versoes", f)); toast.success("Versão salva — agora teste o link"); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="mb-4 grid gap-3 sm:grid-cols-2" data-testid="versao-form">
      <Field label="Versão (definida pelo build implantado – não editável)"><input className="h-10 w-full rounded-md border bg-secondary px-3 font-semibold" value={f.numero || "build não identificado"} readOnly disabled data-testid="versao-numero" /></Field>
      <NativeSelect label="Tipo" value={f.tipo} onChange={(x) => setF({ ...f, tipo: x })} options={[{ value: "opcional", label: "Opcional" }, { value: "obrigatoria", label: "Obrigatória" }]} testid="versao-tipo" />
      <TextField label="Versão mínima permitida (abaixo dela o acesso é bloqueado)" value={f.versao_minima} onChange={(x) => setF({ ...f, versao_minima: x })} testid="versao-minima" />
      <Field label="Liberação por perfil"><div className="flex flex-wrap gap-3">{PERFIS.map((p) => (
        <label key={p} className="flex items-center gap-1 text-sm"><Checkbox checked={f.perfis.includes(p)} onCheckedChange={(c) => setF({ ...f, perfis: c ? [...f.perfis, p] : f.perfis.filter((x) => x !== p) })} data-testid={`versao-perfil-${p}`} />{p === "ADMIN" ? "Gerente Master" : meta?.role_label?.[p] || p}</label>
      ))}</div></Field>
      <Field label="Plataformas (build web implantado – o APK foi encerrado)"><div className="flex flex-wrap gap-3">{[["pwa", "App instalado (PWA – Android, iPhone, computador)"], ["web", "Navegador"]].map(([p, l]) => (
        <label key={p} className="flex items-center gap-1 text-sm"><Checkbox checked={(f.plataformas || []).includes(p)} onCheckedChange={(c) => setF({ ...f, plataformas: c ? [...(f.plataformas || []), p] : (f.plataformas || []).filter((x) => x !== p) })} data-testid={`versao-plataforma-${p}`} />{l}</label>
      ))}</div></Field>
      {acimaWeb && <div className="rounded-lg bg-amber-50 p-2 text-sm text-amber-900 sm:col-span-2" data-testid="versao-aviso-web">
        O build web/PWA implantado é {info.build_web}: a versão {f.numero} não pode ser publicada antes do deploy.</div>}
      <Field label="Notas da versão (o que mudou)" className="sm:col-span-2"><Textarea value={f.notas} onChange={(e) => setF({ ...f, notas: e.target.value })} data-testid="versao-notas" /></Field>
      <div className="flex gap-2 sm:col-span-2"><Button onClick={salvar} data-testid="versao-salvar">Salvar</Button><Button variant="ghost" onClick={onDone}>Cancelar</Button></div>
    </Card>
  );
}

function Faltam({ p, onDone }) {
  const r = p.registro_build;
  if (!p.build_web) return null;
  const todas = r?.status === "publicada" && !p.faltam.length;
  const enviar = p.faltam.filter((x) => x !== "android");
  const publicar = async () => {
    try { await api.post(`/app-versoes/${r.id}/publicar-faltantes`, { plataformas: enviar }); toast.success(`${p.build_web} publicada também em: ${enviar.join(", ")}`); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-lg border p-2 text-sm" data-testid="versoes-build-publicacao">
      <span>Build implantado <b>{p.build_web}</b>: {r?.status === "publicada" ? `publicado em ${p.publicada_em_plataformas.join(", ")}` : r ? "cadastrado, ainda não publicado" : "ainda não cadastrado – use \"Nova versão\""}</span>
      {r?.status === "publicada" && <Button size="sm" disabled={todas || !enviar.length} onClick={publicar} data-testid="versoes-publicar-faltantes">{todas ? "Publicado em todas" : `Publicar ${p.build_web} para: ${enviar.join(", ")}`}</Button>}
      {todas && <span className="text-xs text-muted-foreground" data-testid="versoes-todas-msg">A versão {p.build_web} já foi publicada em todas as plataformas. Faça um novo Deploy para gerar uma nova versão.</span>}
    </div>);
}

// Administrador: corrige números pulados (o build implantado ainda não publicado recebe o número certo)
function AjustarNumero({ p, onDone }) {
  const { user } = useAuth();
  const [v, setV] = useState(null);
  if (user?.role !== "ADMIN" || !p.build_web || p.registro_build?.status === "publicada") return null;
  const sug = p.atual?.numero ? p.atual.numero.replace(/(\d+)$/, (n) => String(Number(n) + 1)) : p.build_web;
  const salvar = async () => {
    try { const { data } = await api.post("/app-versoes/ajustar-numero", { versao: v }); toast.success(`Build implantado: ${data.antes} → ${data.versao}`); setV(null); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  if (v == null) return <button className="text-xs text-primary underline" onClick={() => setV(sug)} data-testid="versoes-ajustar-numero">Ajustar número</button>;
  return (
    <span className="flex items-center gap-1 text-xs" data-testid="versoes-ajustar-box">
      <input className="h-7 w-20 rounded border px-1" value={v} onChange={(e) => setV(e.target.value)} data-testid="versoes-ajustar-input" />
      <Button size="sm" className="h-7" onClick={salvar} data-testid="versoes-ajustar-salvar">Salvar</Button>
      <Button size="sm" variant="ghost" className="h-7" onClick={() => setV(null)}>Cancelar</Button>
    </span>);
}

function Painel({ onInfo, onDone }) {
  const { meta } = useAuth();
  const [perfil, setPerfil] = useState("");
  const [p, setP] = useState(null);
  const [rec, setRec] = useState(0);
  useEffect(() => { api.get("/app-versoes/painel", { params: { perfil } }).then((r) => { setP(r.data); onInfo?.(r.data); }); }, [perfil, rec]); // eslint-disable-line
  if (!p) return null;
  return (
    <Card className="mb-6 space-y-3" data-testid="versoes-painel">
      <div className="flex flex-wrap gap-6 text-sm">
        <span>Versão atual: <b data-testid="versoes-atual">{p.atual ? `${p.atual.numero} (publicada em ${dBR(p.atual.publicada_em)})` : "nenhuma publicada"}</b></span>
        <span>Versões publicadas: <b data-testid="versoes-total">{p.total_publicadas}</b></span>
        <span>Build web/PWA implantado: <b data-testid="versoes-build-web">{p.build_web || "—"}</b></span>
        <AjustarNumero p={p} onDone={() => setRec((x) => x + 1)} />
      </div>
      <div className="grid gap-2 sm:grid-cols-2" data-testid="versoes-por-plataforma">
        {[["pwa", "App instalado (PWA)", p.build_web], ["web", "Navegador", p.build_web]].map(([k, l, inst]) => (
          <div key={k} className="rounded-lg border p-2 text-sm" data-testid={`versoes-plataforma-${k}`}>
            <p className="text-xs font-semibold uppercase text-muted-foreground">{l}</p>
            <p>Versão que vale (publicada): <b data-testid={`versoes-vale-${k}`}>{p.vale?.[k] || "nenhuma"}</b></p>
            <p className="text-xs text-muted-foreground">Build web implantado: {inst || "—"}</p>
          </div>))}
      </div>
      {p.alteracoes_nao_implantadas && <p className="rounded-lg bg-sky-50 p-2 text-sm text-sky-900" data-testid="versoes-nao-implantadas">Há alterações ainda não implantadas. Faça o Deploy no Emergent para publicá-las.</p>}
      <Faltam p={p} onDone={onDone} />
      {p.alerta_versoes && <p className="rounded-lg bg-amber-50 p-2 text-sm font-semibold text-amber-900" data-testid="versoes-alerta">{p.alerta_versoes}</p>}
      <table className="w-full text-sm"><thead className="text-left text-xs uppercase text-muted-foreground"><tr><th>Versão</th><th>Liberados</th><th>Atualizados</th><th>Pendentes</th><th>%</th><th>Downloads</th><th>Web – sempre atualizado</th></tr></thead>
        <tbody>{p.por_versao.map((x) => <tr key={x.numero} className="border-t" data-testid={`versoes-stats-${x.numero}`}><td className="py-1">{x.numero}</td><td>{x.liberados}</td><td>{x.atualizados}</td><td>{x.pendentes}</td><td>{x.pct}%</td><td>{x.downloads}</td><td data-testid={`versoes-web-${x.numero}`}>{x.web_sempre_atualizado || 0}</td></tr>)}</tbody></table>
        <p className="mt-1 text-xs text-muted-foreground">Atualizados × pendentes contam somente os acessos mobile (app instalado e navegador do celular). Acessos pelo computador: "Web – sempre atualizado".</p>
      <div className="flex items-end gap-3"><NativeSelect label="Usuários por versão em uso — perfil" value={perfil} onChange={setPerfil} placeholder="Todos" options={PERFIS.map((r) => ({ value: r, label: meta?.role_label?.[r] || r }))} testid="versoes-filtro-perfil" /></div>
      <div className="grid gap-2 sm:grid-cols-3" data-testid="versoes-em-uso">{Object.entries(p.em_uso).map(([ver, us]) => (
        <div key={ver} className="rounded-lg border p-2 text-xs"><b>{ver}</b> · {us.length} usuário(s)<div className="mt-1 text-muted-foreground">{us.map((u) => `${u.nome} (${u.perfil}${u.plataforma ? `, ${u.plataforma}` : ""})`).join(" · ")}</div></div>
      ))}</div>
    </Card>
  );
}

export default function VersoesApp() {
  const [vs, setVs] = useState(null);
  const [edit, setEdit] = useState(undefined);
  const [wa, setWa] = useState(null);
  const [k, setK] = useState(0);
  const [info, setInfo] = useState(null);
  const [nov, setNov] = useState(null);
  const load = () => { api.get("/app-versoes").then((r) => setVs(r.data)); setK(k + 1); };
  useEffect(() => { load(); }, []); // eslint-disable-line
  const act = async (fn, msg) => { try { const { data } = await fn(); toast[msg(data).startsWith("!") ? "error" : "success"](msg(data).replace(/^!/, "")); load(); return data; } catch (e) { toast.error(errMsg(e)); } };
  const avisar = async (v, pendentes) => { const d = await act(() => api.post(`/app-versoes/${v.id}/avisar`, { pendentes, email: window.confirm("Enviar também por e-mail?") }), (d) => `${d.avisados} usuário(s) avisados`); if (d) setWa(d.whatsapp); };
  if (!vs) return null;
  const motivo = motivoNova(info);
  return (
    <div data-testid="versoes-page">
      <PageHead title="Versões do App" sub="Publicação só web/PWA: cada Deploy com alguma alteração (telas ou servidor) gera uma versão nova; se o número não mudou, o que está no ar é o mesmo código de antes. O app instalado mostra &quot;Nova versão disponível&quot;. O APK foi encerrado.">
        <div className="flex max-w-md flex-col items-end gap-1">
          <Button onClick={() => setEdit(null)} disabled={!!motivo} data-testid="versao-nova">Nova versão</Button>
          {motivo && <p className="text-right text-xs text-muted-foreground" data-testid="versao-nova-motivo">{motivo}</p>}
        </div>
      </PageHead>
      <VersoesGuia info={info} onAvisar={(v) => avisar(v, false)} onDone={load} />
      <NovidadesProxima />
      <Painel key={k} onInfo={setInfo} onDone={load} />
      <InstRel />
      <RelatorioVersoes />
      {edit !== undefined && <Form v={edit} info={info} onDone={() => { setEdit(undefined); load(); }} />}
      {!vs.length ? <Empty>Nenhuma versão cadastrada.</Empty> : vs.map((v) => (
        <Card key={v.id} className="mb-3 space-y-2" data-testid={`versao-${v.numero}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-semibold">Versão {v.numero} <span className="rounded-full bg-secondary px-2 text-xs" data-testid={`versao-status-${v.numero}`}>{ST[v.status]}</span>{v.versao_teste && <span className="ml-1 rounded-full bg-amber-500 px-2 text-xs font-bold text-white" data-testid={`versao-teste-${v.numero}`}>TESTE</span>} <span className="text-xs font-normal text-muted-foreground">{v.tipo === "obrigatoria" ? "Obrigatória" : "Opcional"}{v.versao_minima ? ` · mínima ${v.versao_minima}` : ""} · publicada em {dBR(v.publicada_em)} · {v.downloads} download(s)</span></p>
            <div className="flex flex-wrap gap-2">
              {v.status !== "publicada" && <Button size="sm" disabled={((v.plataformas || []).includes("android") || !!v.link) && v.teste?.status !== "ativo"} onClick={() => act(() => api.post(`/app-versoes/${v.id}/publicar`), () => "Versão publicada")} data-testid={`versao-publicar-${v.numero}`}>Publicar</Button>}
              {v.status === "publicada" && <><Button size="sm" onClick={() => avisar(v, false)} data-testid={`versao-avisar-${v.numero}`}>Avisar usuários</Button>
                <Button size="sm" variant="outline" onClick={() => avisar(v, true)} data-testid={`versao-reavisar-${v.numero}`}>Reavisar pendentes</Button>
                <Button size="sm" variant="ghost" onClick={() => act(() => api.post(`/app-versoes/${v.id}/suspender`), () => "Suspensa")} data-testid={`versao-suspender-${v.numero}`}>Suspender</Button></>}
              <Button size="sm" variant="ghost" onClick={() => setEdit(v)} data-testid={`versao-editar-${v.numero}`}>Editar</Button>
              <Button size="sm" variant="ghost" onClick={() => setNov(nov === v.id ? null : v.id)} data-testid={`versao-novidades-${v.numero}`}>Novidades ({(v.novidades || []).length})</Button>
              {v.status === "rascunho" && <Button size="sm" variant="ghost" className="text-red-600" onClick={() => window.confirm(`Excluir o rascunho ${v.numero}?`) && act(() => api.delete(`/app-versoes/${v.id}`), () => "Excluída")} data-testid={`versao-excluir-${v.numero}`}>Excluir</Button>}
            </div>
          </div>
          <p className="text-xs">Liberada para: {v.perfis.join(", ")} · plataformas: {(v.plataformas || ["pwa", "web"]).map((x) => (x === "android" ? "Android (APK antigo)" : x === "pwa" ? "app instalado" : "navegador")).join(", ")} · avisos: {(v.avisos || []).map((a) => `${dBR(a.em)} (${a.qtd}${a.pendentes ? ", pendentes" : ""})`).join(" · ") || "nenhum"}</p>
          {v.notas && <p className="whitespace-pre-line text-sm text-muted-foreground">{v.notas}</p>}
          {nov === v.id && <NovidadesEditor url={`/app-versoes/${v.id}/novidades`} inicial={v.novidades} onSaved={load} testid={`nov-${v.numero}`} />}
        </Card>
      ))}
      <Dialog open={!!wa} onOpenChange={() => setWa(null)}>
        <DialogContent className="max-h-[80vh] overflow-y-auto"><DialogHeader><DialogTitle>Enviar por WhatsApp (assistido)</DialogTitle></DialogHeader>
          {(wa || []).filter((u) => u.telefone).map((u, i) => (
            <div key={i} className="flex items-center justify-between border-t py-1 text-sm"><span>{u.nome} · {u.perfil}</span>
              <a className="inline-flex items-center gap-1 text-primary underline" href={`https://wa.me/${waNum(digits(u.telefone))}?text=${encodeURIComponent(u.texto)}`} target="_blank" rel="noreferrer" data-testid={`versao-wa-${i}`}><Download className="h-3 w-3" />Abrir conversa</a></div>
          ))}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function InstRel() {
  const [r, setR] = useState(null);
  useEffect(() => { api.get("/app/instalacao-relatorio").then((x) => setR(x.data)).catch(() => {}); }, []);
  if (!r) return null;
  return (
    <Card className="mb-4 flex flex-wrap gap-6 text-sm" data-testid="instalacao-relatorio">
      <span>App instalado: <b data-testid="inst-app">{r.app_instalado}</b></span>
      <span>Só navegador: <b data-testid="inst-nav">{r.navegador}</b></span>
      <span>Ofertas de instalação exibidas: <b>{r.ofertas_exibidas}</b></span>
      <span>Cliques em instalar: <b>{r.cliques_instalar}</b></span>
    </Card>
  );
}
