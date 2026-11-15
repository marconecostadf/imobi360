import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { Plus } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { brl, digits, fmtDateTime, maskCEP, viaCep } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, H, Input, P, Select, Sheet, Toggle, s } from "@/src/ui";
import { PhoneInput } from "@/src/components/PhoneInput";
import { toast } from "@/src/toast";

const pct = (v: any) => `${Number(v || 0).toLocaleString("pt-BR", { maximumFractionDigits: 4 })}%`;

// ---------- 1. cadastro rápido de proprietário ----------
export function ProprietarioRapido({ onCriado }: { onCriado: (p: any) => void }) {
  const vazio = { nome: "", telefone: "", doc_numero: "", email: "", observacao: "" };
  const [open, setOpen] = useState(false);
  const [f, setF] = useState<any>(vazio);
  const [dup, setDup] = useState<any>(null);
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const fechar = () => { setOpen(false); setF(vazio); setDup(null); };
  const salvar = async (usar_id?: string) => {
    try {
      const d = await api.post("/proprietarios/rapido", { ...f, usar_id: usar_id || null });
      toast.success(d.existente ? "Cadastro existente usado como proprietário" : "Proprietário criado com cadastro incompleto");
      onCriado(d); fechar();
    } catch (e: any) {
      if (e?.status === 409 && e.detail?.code === "pessoa_existente") setDup(e.detail); else toast.error(errMsg(e));
    }
  };
  return (
    <>
      <Btn small variant="outline" label="Cadastro rápido de proprietário" icon={<Plus size={14} color={C.onSurface} />} onPress={() => setOpen(true)} testID="prop-rapido-btn" />
      <Sheet visible={open} onClose={fechar} title="Cadastro rápido de proprietário" testID="prop-rapido-sheet">
        <Input label="Nome completo *" value={f.nome} onChange={sv("nome")} autoCapitalize="characters" testID="prop-rapido-nome" />
        <PhoneInput label="Telefone / WhatsApp *" value={f.telefone} onChange={sv("telefone")} testID="prop-rapido-tel" />
        <Input label="CPF/CNPJ" keyboardType="number-pad" value={f.doc_numero} onChange={sv("doc_numero")} testID="prop-rapido-doc" />
        <Input label="E-mail" keyboardType="email-address" autoCapitalize="none" value={f.email} onChange={sv("email")} testID="prop-rapido-email" />
        <Input label="Observação" multiline value={f.observacao} onChange={sv("observacao")} testID="prop-rapido-obs" />
        {dup && <View style={{ gap: 8, backgroundColor: C.accentSoft, padding: 12, borderRadius: 12 }} testID="prop-rapido-duplicado">
          <P>{dup.message}</P>
          <Btn small label="Usar cadastro existente" onPress={() => salvar(dup.id)} testID="prop-rapido-usar-existente" />
        </View>}
        <Btn label="Salvar e selecionar" disabled={!f.nome.trim() || digits(f.telefone).length < 10} onPress={() => salvar()} testID="prop-rapido-salvar" />
      </Sheet>
    </>
  );
}

// ---------- 2. comissão inicial + divisão ----------
export function useDivisaoCfg() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api.get("/config/divisao-comissao").then(setD).catch(() => {}); }, []);
  return d;
}

export function calcDivisao(i: any, cfg: any) {
  const c = i.comissao || {};
  const sit = i.situacao || {};
  const neg = sit.tipo === "agio" ? Number(sit.valor_agio || 0) + Number(sit.saldo_devedor || 0) : Number(sit.valor_venda || 0);
  const base = Number(c.valor || 0);
  const total = (c.modo || "pct") === "pct" ? (neg * base) / 100 : base;
  const div = c.personalizada && c.divisao ? c.divisao : (cfg?.por_tipo?.[i.tipo] || cfg?.padrao || {});
  return { total, base, modo: c.modo || "pct", partes: (cfg?.partes || []).filter((p: any) => Number(div[p.key])).map((p: any) => ({ ...p, pct: Number(div[p.key]), valor: (total * Number(div[p.key])) / 100 })) };
}

export function ComissaoImovel({ i, setI, reload }: any) {
  const cfg = useDivisaoCfg();
  const [ed, setEd] = useState<any>(null);
  const c = i.comissao || {};
  const sub = (f: string, v: any) => setI({ ...i, comissao: { ...c, [f]: v } });
  const r = calcDivisao(i, cfg);
  const soma = ed ? Object.values(ed).reduce((a: number, b: any) => a + Number(b || 0), 0) : 0;
  const salvar = async () => { try { await api.put(`/imoveis/${i.id}/divisao`, { modo: "pct", partes: ed }); toast.success("Divisão personalizada salva"); setEd(null); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const padrao = async () => { try { await api.del(`/imoveis/${i.id}/divisao`); toast.success("Divisão voltou ao padrão"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="comissao-card">
      <H>Comissão inicial{c.personalizada ? " · Divisão personalizada" : ""}</H>
      <Select label="Modo" value={c.modo || "pct"} onChange={(v) => sub("modo", v)} options={[{ value: "pct", label: "Percentual sobre a venda" }, { value: "valor", label: "Valor fixo (R$)" }]} allowEmpty={false} testID="com-modo" />
      <Input label={c.modo === "valor" ? "Comissão total (R$)" : "Comissão total (%)"} keyboardType="numeric" value={c.valor == null ? "" : String(c.valor)} onChange={(v) => sub("valor", v)} testID="com-valor" />
      <P testID="com-total">Total: <Text style={s.bold}>{brl(r.total)}</Text></P>
      {r.partes.map((p: any) => <P key={p.key} testID={`divisao-${p.key}`}>{p.label}: {pct(p.pct)} da comissão{r.modo === "pct" ? ` = ${pct((r.base * p.pct) / 100)} da venda` : ""} · <Text style={s.bold}>{brl(p.valor)}</Text></P>)}
      <P muted>{c.personalizada ? "Divisão personalizada neste imóvel (exceção às Configurações)." : i.pode_dividir ? "Como gerente você pode personalizar a divisão deste imóvel." : "Divisão definida nas Configurações – somente consulta."}</P>
      {i.pode_dividir && i.id && <>
        <Btn small variant="outline" label="Personalizar divisão" onPress={() => setEd(Object.fromEntries(r.partes.map((p: any) => [p.key, String(p.pct)])))} testID="divisao-editar" />
        {c.personalizada && <Btn small variant="ghost" label="Voltar ao padrão das Configurações" onPress={padrao} testID="divisao-padrao" />}
      </>}
      <Sheet visible={!!ed} onClose={() => setEd(null)} title="Divisão personalizada (% da comissão)" testID="divisao-sheet">
        {(cfg?.partes || []).map((p: any) => <Input key={p.key} label={`${p.label} %`} keyboardType="numeric" value={ed?.[p.key] ?? ""} onChange={(v) => setEd({ ...ed, [p.key]: v })} testID={`divisao-input-${p.key}`} />)}
        <P testID="divisao-soma">Soma: {pct(soma)} de 100%</P>
        <Btn label="Salvar" disabled={Math.abs(soma - 100) > 0.01} onPress={salvar} testID="divisao-salvar" />
      </Sheet>
    </Card>
  );
}

// ---------- 4/5. endereço com país ----------
export function EnderecoFields({ v = {}, set, testID }: { v: any; set: (e: any) => void; testID: string }) {
  const [paises, setPaises] = useState<any[]>([{ nome: "Brasil" }]);
  useEffect(() => { api.get("/config/regional").then((r) => setPaises(r.paises)).catch(() => {}); }, []);
  const pais = v.pais || "Brasil";
  const br = pais === "Brasil";
  const sv = async (k: string, x: string) => {
    if (k === "cep" && br) x = maskCEP(x);
    set({ ...v, [k]: x });
    if (k === "cep" && br && digits(x).length === 8) { const r = await viaCep(x).catch(() => null); if (r) set({ ...v, cep: x, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf }); }
  };
  const campos = br ? [["cep", "CEP"], ["logradouro", "Logradouro"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"]]
    : [["logradouro", "Endereço"], ["numero", "Número"], ["complemento", "Complemento"], ["cidade", "Cidade"], ["uf", "Estado/Província"], ["cep", "Código postal"]];
  return (
    <View style={{ gap: 10 }} testID={testID}>
      <Select label="País" value={pais} onChange={(x) => set({ ...v, pais: x || "Brasil" })} allowEmpty={false} options={paises.map((p) => ({ value: p.nome, label: p.nome }))} testID={`${testID}-pais`} />
      <View style={s.grid2}>{campos.map(([k, l]) => <Input key={k} style={s.half} label={l} value={v[k] || ""} onChange={(x) => sv(k, x)} testID={`${testID}-${k}`} />)}</View>
    </View>
  );
}
export const enderecoTexto = (e: any = {}) => [[e.logradouro, e.numero].filter(Boolean).join(", "), e.complemento, e.bairro, [e.cidade, e.uf].filter(Boolean).join("/"), e.cep && `CEP ${e.cep}`, e.pais && e.pais !== "Brasil" && e.pais].filter(Boolean).join(" · ");

// ---------- configurações (gerente master) ----------
export function DivisaoCfg() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api.get("/config/divisao-comissao").then(setD).catch((e) => toast.error(errMsg(e))); }, []);
  if (!d) return null;
  const soma = d.partes.reduce((a: number, p: any) => a + Number(d.padrao[p.key] || 0), 0);
  const salvar = async () => { try { await api.put("/config/divisao-comissao", { padrao: d.padrao, por_tipo: d.por_tipo }); toast.success("Divisão salva"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="divisao-cfg">
      <H>Divisão da comissão – Imóveis de terceiros</H>
      <P muted>Percentual sobre a comissão inicial (padrão para todos os tipos). Divisões por tipo de imóvel são editadas na web.</P>
      {d.partes.map((p: any) => <Input key={p.key} label={`${p.label} %`} keyboardType="numeric" value={d.padrao[p.key] == null ? "" : String(d.padrao[p.key])} onChange={(v) => setD({ ...d, padrao: { ...d.padrao, [p.key]: v } })} testID={`divisao-cfg-padrao-${p.key}`} />)}
      {Object.keys(d.por_tipo).length > 0 && <P muted>Tipos com divisão própria: {Object.keys(d.por_tipo).join(", ")}</P>}
      <P style={{ color: Math.abs(soma - 100) > 0.01 ? C.error : C.success }}>Soma {pct(soma)} (deve ser 100%)</P>
      <Btn label="Salvar divisão" onPress={salvar} testID="divisao-cfg-salvar" />
    </Card>
  );
}

export function RegionalCfg() {
  const [r, setR] = useState<any>(null);
  useEffect(() => { api.get("/config/regional").then(setR).catch(() => {}); }, []);
  if (!r) return null;
  const sp = (i: number, k: string, v: string) => setR({ ...r, paises: r.paises.map((p: any, j: number) => (j === i ? { ...p, [k]: v } : p)) });
  const salvar = async () => { try { setR(await api.put("/config/regional", r)); toast.success("Regional salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="regional-cfg">
      <H>Regional / País e telefone</H>
      <Select label="País padrão" value={r.pais_padrao} onChange={(v) => setR({ ...r, pais_padrao: v })} allowEmpty={false} options={r.paises.map((p: any) => ({ value: p.ddi, label: `${p.nome} (+${p.ddi})` }))} testID="regional-pais-padrao" />
      <Toggle label="Exigir DDD/código de área" value={r.exigir_ddd} onChange={(v: boolean) => setR({ ...r, exigir_ddd: v })} testID="regional-exigir-ddd" />
      {r.paises.map((p: any, i: number) => (
        <View key={i} style={s.grid2} testID={`regional-pais-${p.ddi}`}>
          <Input style={s.half} label={`${p.nome} +${p.ddi} – celular`} value={p.mascara_cel} onChange={(v) => sp(i, "mascara_cel", v)} testID={`regional-mascara-${p.ddi}`} />
          <Input style={s.half} label="fixo" value={p.mascara_fixo} onChange={(v) => sp(i, "mascara_fixo", v)} />
        </View>))}
      <P muted>Use 0 para cada dígito. Para incluir ou renomear países, use a web.</P>
      <Btn label="Salvar" onPress={salvar} testID="regional-salvar" />
    </Card>
  );
}

export function SessaoUnicaCfg() {
  const [c, setC] = useState<any>(null);
  const [ss, setSs] = useState<any[]>([]);
  const load = () => api.get("/sessoes-ativas").then(setSs).catch(() => {});
  useEffect(() => { api.get("/settings/sessao-unica").then(setC).catch(() => {}); load(); }, []);
  if (!c) return null;
  const tog = (r: string) => setC({ ...c, excecoes: c.excecoes.includes(r) ? c.excecoes.filter((x: string) => x !== r) : [...c.excecoes, r] });
  const salvar = async () => { try { await api.put("/settings/sessao-unica", { ativo: c.ativo, excecoes: c.excecoes }); toast.success("Sessão única salva"); } catch (e) { toast.error(errMsg(e)); } };
  const enc = async (id: string) => { try { await api.post(`/sessoes/${id}/encerrar`); toast.success("Sessão encerrada"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <>
      <Card testID="sessao-unica-cfg">
        <H>Sessão única por usuário</H>
        <Toggle label="Somente uma sessão ativa por usuário" value={c.ativo} onChange={(v: boolean) => setC({ ...c, ativo: v })} testID="sessao-unica-ativo" />
        <P muted>Exceções por perfil (podem ter mais de uma sessão):</P>
        {c.perfis.map((p: any) => <Toggle key={p.value} label={p.label} value={c.excecoes.includes(p.value)} onChange={() => tog(p.value)} testID={`sessao-unica-exc-${p.value}`} />)}
        <Btn label="Salvar" onPress={salvar} testID="sessao-unica-salvar" />
      </Card>
      <Card testID="sessoes-ativas">
        <H>Sessões ativas ({ss.length})</H>
        {ss.map((x) => (
          <View key={x.id} style={{ gap: 4, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8 }} testID={`sessao-${x.id}`}>
            <P><Text style={s.bold}>{x.usuario}</Text> · {x.perfil}</P>
            <P muted>{x.aparelho} · {x.plataforma}{x.local ? ` · ${x.local}` : ""} · login {fmtDateTime(x.login_em)}</P>
            <Btn small variant="outline" label="Encerrar sessão" onPress={() => enc(x.id)} testID={`sessao-encerrar-${x.id}`} />
          </View>))}
      </Card>
    </>
  );
}

const EVT: Record<string, string> = { login: "Login", encerrada_novo_acesso: "Encerrada por novo acesso", encerrada_admin: "Encerrada pelo administrador" };
export function MinhasSessoes() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api.get("/me/sessoes").then(setD).catch(() => {}); }, []);
  if (!d) return null;
  const at = d.ativas.find((x: any) => x.atual) || d.ativas[0];
  return (
    <Card testID="minhas-sessoes">
      <H>Aparelho conectado</H>
      {at && <P testID="minhas-sessoes-atual">{at.aparelho}{at.local ? ` · ${at.local}` : ""} · desde {fmtDateTime(at.login_em)}</P>}
      <P muted>Últimos acessos</P>
      {d.historico.map((h: any) => <P key={h.id}>{fmtDateTime(h.em)} · {EVT[h.evento] || h.evento} · {h.aparelho}{h.local ? ` · ${h.local}` : ""}</P>)}
    </Card>
  );
}
