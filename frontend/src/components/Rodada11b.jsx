import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, Trash2, LogOut, MonitorSmartphone } from "lucide-react";
import { api, errMsg, brl, digits, maskCEP, viaCep, fmtDateTime } from "@/lib/api";
import { Card, TextField, NativeSelect, Field } from "@/components/Kit";
import { PhoneField } from "@/components/PhoneField";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const pct = (v) => `${Number(v || 0).toLocaleString("pt-BR", { maximumFractionDigits: 4 })}%`;

// ---------- 1. cadastro rápido de proprietário ----------
export function ProprietarioRapido({ onCriado }) {
  const vazio = { nome: "", telefone: "", doc_numero: "", email: "", observacao: "" };
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(vazio);
  const [dup, setDup] = useState(null);
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const fechar = () => { setOpen(false); setF(vazio); setDup(null); };
  const salvar = async (usar_id) => {
    try {
      const { data } = await api.post("/proprietarios/rapido", { ...f, usar_id: usar_id || null });
      toast.success(data.existente ? "Cadastro existente usado como proprietário" : "Proprietário criado com cadastro incompleto");
      onCriado(data); fechar();
    } catch (e) {
      const d = e.response?.data?.detail;
      if (e.response?.status === 409 && d?.code === "pessoa_existente") setDup(d); else toast.error(errMsg(e));
    }
  };
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)} data-testid="prop-rapido-btn"><Plus className="h-3 w-3" /> Cadastro rápido de proprietário</Button>
      <Dialog open={open} onOpenChange={(o) => !o && fechar()}>
        <DialogContent className="max-w-lg" data-testid="prop-rapido-dialog">
          <DialogHeader><DialogTitle>Cadastro rápido de proprietário</DialogTitle></DialogHeader>
          <div className="grid gap-3">
            <TextField label="Nome completo *" value={f.nome} onChange={s("nome")} testid="prop-rapido-nome" />
            <PhoneField label="Telefone / WhatsApp *" value={f.telefone} onChange={s("telefone")} testid="prop-rapido-tel" />
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label="CPF/CNPJ" value={f.doc_numero} onChange={s("doc_numero")} testid="prop-rapido-doc" />
              <TextField label="E-mail" value={f.email} onChange={s("email")} testid="prop-rapido-email" />
            </div>
            <Field label="Observação"><Textarea value={f.observacao} onChange={(e) => s("observacao")(e.target.value)} data-testid="prop-rapido-obs" /></Field>
            {dup && <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="prop-rapido-duplicado">
              <p>{dup.message}</p>
              <div className="mt-2 flex gap-2"><Button size="sm" onClick={() => salvar(dup.id)} data-testid="prop-rapido-usar-existente">Usar cadastro existente</Button>
                <Button size="sm" variant="ghost" onClick={() => setDup(null)} data-testid="prop-rapido-dup-cancelar">Corrigir dados</Button></div>
            </div>}
          </div>
          <DialogFooter><Button variant="ghost" onClick={fechar}>Cancelar</Button><Button onClick={() => salvar()} disabled={!f.nome.trim() || digits(f.telefone).length < 10} data-testid="prop-rapido-salvar">Salvar e selecionar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

// ---------- 2. divisão da comissão ----------
export function useDivisaoCfg() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/config/divisao-comissao").then((r) => setD(r.data)); }, []);
  return d;
}

export function calcDivisao(i, cfg) {
  const c = i.comissao || {};
  const sit = i.situacao || {};
  const neg = sit.tipo === "agio" ? Number(sit.valor_agio || 0) + Number(sit.saldo_devedor || 0) : Number(sit.valor_venda || 0);
  const base = Number(c.valor || 0);
  const total = (c.modo || "pct") === "pct" ? (neg * base) / 100 : base;
  const div = c.personalizada && c.divisao ? c.divisao : (cfg?.por_tipo?.[i.tipo] || cfg?.padrao || {});
  return { total, base, modo: c.modo || "pct", partes: (cfg?.partes || []).filter((p) => Number(div[p.key])).map((p) => ({ ...p, pct: Number(div[p.key]), valor: (total * Number(div[p.key])) / 100 })) };
}

export function ComissaoImovel({ i, setI, podeDividir, reload }) {
  const cfg = useDivisaoCfg();
  const [ed, setEd] = useState(null);
  const c = i.comissao || {};
  const sub = (f, v) => setI({ ...i, comissao: { ...c, [f]: v } });
  const r = calcDivisao(i, cfg);
  const soma = ed ? Object.values(ed.partes).reduce((a, b) => a + Number(b || 0), 0) : 0;
  const salvar = async () => { try { await api.put(`/imoveis/${i.id}/divisao`, ed); toast.success("Divisão personalizada salva"); setEd(null); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const padrao = async () => { try { await api.delete(`/imoveis/${i.id}/divisao`); toast.success("Divisão voltou ao padrão das Configurações"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card data-testid="comissao-card">
      <div className="mb-3 flex flex-wrap items-center gap-2"><h3 className="font-display font-semibold">Comissão inicial</h3>
        {c.personalizada && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900" data-testid="divisao-personalizada-tag">Divisão personalizada</span>}</div>
      <div className="grid gap-3 sm:grid-cols-3">
        <NativeSelect label="Modo" value={c.modo || "pct"} onChange={(v) => sub("modo", v)} options={[{ value: "pct", label: "Percentual sobre a venda" }, { value: "valor", label: "Valor fixo (R$)" }]} testid="com-modo" />
        <TextField label={c.modo === "valor" ? "Comissão total (R$)" : "Comissão total (%)"} type="number" value={c.valor} onChange={(v) => sub("valor", v)} testid="com-valor" />
        <div className="self-end pb-2 text-sm">Total: <b className="tabular" data-testid="com-total">{brl(r.total)}</b></div>
      </div>
      <table className="mt-4 w-full text-sm" data-testid="divisao-tabela"><thead className="text-xs uppercase text-muted-foreground"><tr><th className="py-1 text-left">Participante</th><th className="text-right">% da comissão</th>{r.modo === "pct" && <th className="text-right">% da venda</th>}<th className="text-right">Valor</th></tr></thead>
        <tbody>{r.partes.map((p) => <tr key={p.key} className="border-t" data-testid={`divisao-${p.key}`}><td className="py-1.5">{p.label}</td><td className="text-right tabular">{pct(p.pct)}</td>
          {r.modo === "pct" && <td className="text-right tabular">{pct((r.base * p.pct) / 100)}</td>}<td className="text-right tabular">{brl(p.valor)}</td></tr>)}</tbody></table>
      <p className="mt-2 text-xs text-muted-foreground">{c.personalizada ? "Divisão personalizada neste imóvel (exceção às Configurações)." : podeDividir ? "Divisão das Configurações; como gerente você pode personalizar neste imóvel." : "Divisão definida nas Configurações – somente consulta."}{i.comissao_calc?.mesmo_corretor && " Mesmo corretor como captador e vendedor recebe as duas partes."}</p>
      {podeDividir && i.id && <div className="mt-3 flex gap-2">
        <Button size="sm" variant="outline" onClick={() => setEd({ modo: "pct", partes: Object.fromEntries(r.partes.map((p) => [p.key, p.pct])) })} data-testid="divisao-editar">Personalizar divisão</Button>
        {c.personalizada && <Button size="sm" variant="ghost" onClick={padrao} data-testid="divisao-padrao">Voltar ao padrão das Configurações</Button>}
      </div>}
      <Dialog open={!!ed} onOpenChange={(o) => !o && setEd(null)}>
        <DialogContent data-testid="divisao-dialog">
          <DialogHeader><DialogTitle>Divisão personalizada deste imóvel</DialogTitle></DialogHeader>
          {ed && <>
            <NativeSelect label="Informar em" value={ed.modo} onChange={(m) => setEd({ modo: m, partes: Object.fromEntries(Object.entries(ed.partes).map(([k, v]) => [k, m === "valor" ? +((r.total * v) / 100).toFixed(2) : +((v * 100) / (r.total || 1)).toFixed(4)])) })}
              options={[{ value: "pct", label: "Percentual sobre a comissão" }, { value: "valor", label: "Valores (R$)" }]} testid="divisao-modo" />
            <div className="grid gap-2 sm:grid-cols-2">{(cfg?.partes || []).map((p) => <TextField key={p.key} label={`${p.label} ${ed.modo === "valor" ? "(R$)" : "(%)"}`} type="number" value={ed.partes[p.key] ?? ""}
              onChange={(v) => setEd({ ...ed, partes: { ...ed.partes, [p.key]: v } })} testid={`divisao-input-${p.key}`} />)}</div>
            <p className={`text-sm ${Math.abs(soma - (ed.modo === "valor" ? r.total : 100)) > 0.01 ? "text-red-600" : "text-emerald-700"}`} data-testid="divisao-soma">Soma: {ed.modo === "valor" ? `${brl(soma)} de ${brl(r.total)}` : `${pct(soma)} de 100%`}</p>
          </>}
          <DialogFooter><Button onClick={salvar} disabled={!ed || Math.abs(soma - (ed.modo === "valor" ? r.total : 100)) > 0.01} data-testid="divisao-salvar">Salvar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

function DivisaoLinha({ titulo, v, set, partes, onDel, testid }) {
  const soma = partes.reduce((a, p) => a + Number(v[p.key] || 0), 0);
  return (
    <div className="rounded-lg border p-3" data-testid={testid}>
      <div className="mb-2 flex items-center justify-between"><p className="text-sm font-semibold">{titulo}</p>{onDel && <button onClick={onDel} aria-label="Remover" data-testid={`${testid}-remover`}><Trash2 className="h-4 w-4" /></button>}</div>
      <div className="grid gap-2 sm:grid-cols-6">{partes.map((p) => <TextField key={p.key} label={`${p.label} %`} type="number" value={v[p.key] ?? ""} onChange={(x) => set({ ...v, [p.key]: x })} testid={`${testid}-${p.key}`} />)}</div>
      <p className={`mt-1 text-xs ${Math.abs(soma - 100) > 0.01 ? "text-red-600" : "text-emerald-700"}`}>Soma {pct(soma)} (deve ser 100%)</p>
    </div>
  );
}

export function DivisaoCfg({ tipos = [] }) {
  const [d, setD] = useState(null);
  const [novo, setNovo] = useState("");
  useEffect(() => { api.get("/config/divisao-comissao").then((r) => setD(r.data)); }, []);
  if (!d) return null;
  const salvar = async () => { try { await api.put("/config/divisao-comissao", { padrao: d.padrao, por_tipo: d.por_tipo }); toast.success("Divisão da comissão salva"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-3" data-testid="divisao-cfg">
      <h3 className="font-display font-semibold">Divisão da comissão – Imóveis de terceiros</h3>
      <p className="text-xs text-muted-foreground">Percentual sobre a comissão inicial informada na captação. Captador, vendedor e imobiliária; supervisor, gerente e diretor são opcionais.</p>
      <DivisaoLinha titulo="Padrão (todos os tipos)" v={d.padrao} set={(v) => setD({ ...d, padrao: v })} partes={d.partes} testid="divisao-cfg-padrao" />
      {Object.entries(d.por_tipo).map(([t, v]) => <DivisaoLinha key={t} titulo={t} v={v} set={(x) => setD({ ...d, por_tipo: { ...d.por_tipo, [t]: x } })} partes={d.partes}
        onDel={() => { const p = { ...d.por_tipo }; delete p[t]; setD({ ...d, por_tipo: p }); }} testid={`divisao-cfg-tipo-${t}`} />)}
      <div className="flex items-end gap-2">
        <NativeSelect className="w-60" label="Divisão diferente para o tipo" value={novo} onChange={setNovo} placeholder="Escolha o tipo" options={tipos.filter((t) => !d.por_tipo[t]).map((t) => ({ value: t, label: t }))} testid="divisao-cfg-novo-tipo" />
        <Button variant="outline" disabled={!novo} onClick={() => { setD({ ...d, por_tipo: { ...d.por_tipo, [novo]: { ...d.padrao } } }); setNovo(""); }} data-testid="divisao-cfg-add-tipo">Adicionar</Button>
      </div>
      <Button onClick={salvar} data-testid="divisao-cfg-salvar">Salvar divisão</Button>
    </Card>
  );
}

// ---------- 4. regional ----------
export function RegionalCfg() {
  const [r, setR] = useState(null);
  useEffect(() => { api.get("/config/regional").then((x) => setR(x.data)); }, []);
  if (!r) return null;
  const sp = (i, k, v) => setR({ ...r, paises: r.paises.map((p, j) => (j === i ? { ...p, [k]: v } : p)) });
  const salvar = async () => { try { setR((await api.put("/config/regional", r)).data); toast.success("Regional salvo – vale para todos os campos de telefone e endereço"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-3" data-testid="regional-cfg">
      <h3 className="font-display font-semibold">Regional / País e telefone</h3>
      <div className="flex flex-wrap items-end gap-4">
        <NativeSelect className="w-64" label="País padrão do sistema" value={r.pais_padrao} onChange={(v) => setR({ ...r, pais_padrao: v })} options={r.paises.map((p) => ({ value: p.ddi, label: `${p.nome} (+${p.ddi})` }))} testid="regional-pais-padrao" />
        <label className="flex items-center gap-2 pb-2 text-sm"><Switch checked={r.exigir_ddd} onCheckedChange={(v) => setR({ ...r, exigir_ddd: v })} data-testid="regional-exigir-ddd" />Exigir DDD/código de área</label>
      </div>
      <div className="max-h-96 overflow-auto rounded border"><table className="w-full text-sm"><thead className="sticky top-0 bg-secondary text-xs uppercase text-muted-foreground"><tr><th className="p-2 text-left">País</th><th>DDI</th><th>Máscara celular</th><th>Máscara fixo</th><th /></tr></thead>
        <tbody>{r.paises.map((p, i) => <tr key={i} className="border-t" data-testid={`regional-pais-${p.ddi}`}>
          <td className="p-1"><input className="h-8 w-full rounded border px-2" value={p.nome} onChange={(e) => sp(i, "nome", e.target.value)} /></td>
          <td className="p-1"><input className="h-8 w-16 rounded border px-2" value={p.ddi} onChange={(e) => sp(i, "ddi", e.target.value)} /></td>
          <td className="p-1"><input className="h-8 w-40 rounded border px-2 font-mono" value={p.mascara_cel} onChange={(e) => sp(i, "mascara_cel", e.target.value)} data-testid={`regional-mascara-${p.ddi}`} /></td>
          <td className="p-1"><input className="h-8 w-40 rounded border px-2 font-mono" value={p.mascara_fixo} onChange={(e) => sp(i, "mascara_fixo", e.target.value)} /></td>
          <td className="p-1"><button onClick={() => setR({ ...r, paises: r.paises.filter((_, j) => j !== i) })} aria-label="Remover país"><Trash2 className="h-4 w-4" /></button></td></tr>)}</tbody></table></div>
      <p className="text-xs text-muted-foreground">Use 0 para cada dígito na máscara (ex.: (00) 00000-0000).</p>
      <div className="flex gap-2"><Button variant="outline" onClick={() => setR({ ...r, paises: [...r.paises, { nome: "", ddi: "", mascara_cel: "000 000 000", mascara_fixo: "000 000 000" }] })} data-testid="regional-add-pais">Adicionar país</Button>
        <Button onClick={salvar} data-testid="regional-salvar">Salvar</Button></div>
    </Card>
  );
}

// ---------- 5. endereço da imobiliária ----------
export function EnderecoFields({ v = {}, set, testid, paises }) {
  const pais = v.pais || "Brasil";
  const br = pais === "Brasil";
  const s = async (k, x) => {
    if (k === "cep" && br) x = maskCEP(x);
    set({ ...v, [k]: x });
    if (k === "cep" && br && digits(x).length === 8) { const r = await viaCep(x).catch(() => null); if (r) set({ ...v, cep: x, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf }); }
  };
  const campos = br ? [["cep", "CEP"], ["logradouro", "Logradouro"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"]]
    : [["logradouro", "Endereço"], ["numero", "Número"], ["complemento", "Complemento"], ["cidade", "Cidade"], ["uf", "Estado/Província"], ["cep", "Código postal"]];
  return (
    <div className="grid gap-3 sm:grid-cols-4" data-testid={testid}>
      <NativeSelect label="País" value={pais} onChange={(x) => set({ ...v, pais: x })} options={(paises || [{ nome: "Brasil" }]).map((p) => ({ value: p.nome, label: p.nome }))} testid={`${testid}-pais`} />
      {campos.map(([k, l]) => <TextField key={k} label={l} value={v[k]} onChange={(x) => s(k, x)} testid={`${testid}-${k}`} />)}
    </div>
  );
}

export const enderecoTexto = (e = {}) => [[e.logradouro, e.numero].filter(Boolean).join(", "), e.complemento, e.bairro, [e.cidade, e.uf].filter(Boolean).join("/"), e.cep && `CEP ${e.cep}`, e.pais && e.pais !== "Brasil" && e.pais].filter(Boolean).join(" · ");

export function usePaises() {
  const [p, setP] = useState(null);
  useEffect(() => { api.get("/config/regional").then((r) => setP(r.data.paises)); }, []);
  return p;
}

// ---------- 7. sessão única ----------
export function SessaoUnicaCfg() {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/settings/sessao-unica").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  const tog = (r) => setC({ ...c, excecoes: c.excecoes.includes(r) ? c.excecoes.filter((x) => x !== r) : [...c.excecoes, r] });
  const salvar = async () => { try { await api.put("/settings/sessao-unica", { ativo: c.ativo, excecoes: c.excecoes }); toast.success("Sessão única salva"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-3" data-testid="sessao-unica-cfg">
      <h3 className="font-display font-semibold">Sessão única por usuário</h3>
      <label className="flex items-center gap-2 text-sm"><Switch checked={c.ativo} onCheckedChange={(v) => setC({ ...c, ativo: v })} data-testid="sessao-unica-ativo" />Somente uma sessão ativa por usuário (um aparelho/navegador por vez)</label>
      <div><p className="mb-1 text-xs font-semibold">Exceções por perfil (podem ter mais de uma sessão)</p>
        <div className="flex flex-wrap gap-3">{c.perfis.map((p) => <label key={p.value} className="flex items-center gap-1 text-sm"><input type="checkbox" checked={c.excecoes.includes(p.value)} onChange={() => tog(p.value)} data-testid={`sessao-unica-exc-${p.value}`} />{p.label}</label>)}</div></div>
      <Button onClick={salvar} data-testid="sessao-unica-salvar">Salvar</Button>
    </Card>
  );
}

export function SessoesAtivas() {
  const [s, setS] = useState(null);
  const load = () => api.get("/sessoes-ativas").then((r) => setS(r.data));
  useEffect(() => { load(); }, []);
  const enc = async (id) => { try { await api.post(`/sessoes/${id}/encerrar`); toast.success("Sessão encerrada"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="overflow-x-auto p-0" data-testid="sessoes-ativas">
      <h3 className="p-4 font-display font-semibold">Sessões ativas {s && <span className="text-sm text-muted-foreground">({s.length})</span>}</h3>
      <table className="w-full text-sm"><thead className="bg-secondary/60 text-xs uppercase text-muted-foreground"><tr><th className="px-4 py-2 text-left">Usuário</th><th className="text-left">Aparelho / navegador</th><th className="text-left">Plataforma</th><th className="text-left">Local aproximado</th><th className="text-left">Login</th><th /></tr></thead>
        <tbody>{(s || []).map((x) => <tr key={x.id} className="border-t" data-testid={`sessao-${x.id}`}><td className="px-4 py-2">{x.usuario}<span className="block text-xs text-muted-foreground">{x.perfil}</span></td><td>{x.aparelho}</td><td>{x.plataforma}</td><td>{x.local || "-"}</td><td>{fmtDateTime(x.login_em)}</td>
          <td className="pr-4 text-right"><Button size="sm" variant="ghost" className="text-red-600" onClick={() => enc(x.id)} data-testid={`sessao-encerrar-${x.id}`}><LogOut className="mr-1 h-3 w-3" />Encerrar sessão</Button></td></tr>)}</tbody></table>
    </Card>
  );
}

const EVT = { login: "Login", encerrada_novo_acesso: "Encerrada por novo acesso", encerrada_admin: "Encerrada pelo administrador" };
export function MinhasSessoes() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/me/sessoes").then((r) => setD(r.data)); }, []);
  if (!d) return null;
  const at = d.ativas.find((x) => x.atual) || d.ativas[0];
  return (
    <Card className="space-y-3" data-testid="minhas-sessoes">
      <h3 className="font-display text-lg font-semibold">Aparelho conectado</h3>
      {at && <p className="flex items-center gap-2 text-sm" data-testid="minhas-sessoes-atual"><MonitorSmartphone className="h-4 w-4 text-primary" />{at.aparelho}{at.local && ` · ${at.local}`} · desde {fmtDateTime(at.login_em)}</p>}
      <p className="text-xs font-semibold uppercase text-muted-foreground">Últimos acessos</p>
      <ul className="space-y-1 text-sm" data-testid="minhas-sessoes-historico">{d.historico.map((h) => <li key={h.id}>{fmtDateTime(h.em)} · {EVT[h.evento] || h.evento} · {h.aparelho}{h.local ? ` · ${h.local}` : ""}{h.encerrada_por && h.evento !== "login" ? ` (por ${h.encerrada_por})` : ""}</li>)}</ul>
    </Card>
  );
}

// ---------- 6. relatório de versões por usuário ----------
export function RelatorioVersoes() {
  const [u, setU] = useState(null);
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/app-versoes/relatorio-usuarios").then((r) => setU(r.data)); api.get("/app-versoes-config").then((r) => setC(r.data)); }, []);
  const salvar = async () => { try { await api.put("/app-versoes-config", c); toast.success("Limites salvos"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="mt-6 space-y-4">
      {c && <Card className="flex flex-wrap items-end gap-3" data-testid="versao-limites">
        <TextField className="w-48" label="Verificar a cada (min)" type="number" value={c.intervalo_min} onChange={(v) => setC({ ...c, intervalo_min: Number(v) })} testid="versao-intervalo" />
        <TextField className="w-56" label="Máx. de 'Lembrar depois'" type="number" value={c.adiamentos_max} onChange={(v) => setC({ ...c, adiamentos_max: Number(v) })} testid="versao-adiamentos-max" />
        <TextField className="w-56" label="Ou após (dias) do 1º aviso" type="number" value={c.adiamentos_dias} onChange={(v) => setC({ ...c, adiamentos_dias: Number(v) })} testid="versao-adiamentos-dias" />
        <Button onClick={salvar} data-testid="versao-limites-salvar">Salvar</Button>
        <p className="w-full text-xs text-muted-foreground">Atingido o limite, a versão opcional passa a ser cobrada como obrigatória para aquele usuário.</p>
      </Card>}
      <Card className="overflow-x-auto p-0" data-testid="versao-relatorio-usuarios">
        <h3 className="p-4 font-display font-semibold">Relatório por usuário</h3>
        <table className="w-full text-sm"><thead className="bg-secondary/60 text-xs uppercase text-muted-foreground"><tr>{["Nome", "Perfil", "Plataforma", "Versão instalada", "Último acesso", "Aviso exibido", "Lembrar depois", "Atualizou"].map((h) => <th key={h} className="px-3 py-2 text-left">{h}</th>)}</tr></thead>
          <tbody>{(u || []).map((x) => <tr key={x.id} className="border-t" data-testid={`versao-rel-${x.id}`}><td className="px-3 py-2">{x.nome}</td><td className="px-3">{x.perfil}</td><td className="px-3">{x.plataforma || "-"}</td><td className="px-3">{x.versao || "não informado"}</td>
            <td className="px-3">{x.ultimo_acesso ? fmtDateTime(x.ultimo_acesso) : "-"}</td><td className="px-3">{x.aviso_exibido ? `Sim (${x.exibicoes}x)` : "Não"}</td><td className="px-3">{x.adiamentos}</td>
            <td className="px-3">{x.atualizado ? <span className="text-emerald-700">Sim</span> : <span className="text-amber-700">Não{x.ultima_versao ? ` (última ${x.ultima_versao})` : ""}</span>}</td></tr>)}</tbody></table>
      </Card>
    </div>
  );
}
