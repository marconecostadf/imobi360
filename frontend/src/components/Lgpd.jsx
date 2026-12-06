import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty, TextField, NativeSelect } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Textarea } from "@/components/ui/textarea";

const baixar = async (url, nome, params) => {
  try {
    const r = await api.get(url, { responseType: "blob", params });
    const a = document.createElement("a"); a.href = URL.createObjectURL(r.data); a.download = nome; a.click();
  } catch (e) { toast.error(errMsg(e)); }
};

export function LgpdAceite({ v, on }) {
  const [t, setT] = useState("");
  useEffect(() => { api.get("/lgpd/texto").then((r) => setT(r.data.texto)).catch(() => {}); }, []);
  return (
    <label className="mb-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm" data-testid="pessoa-lgpd-aceite-box">
      <Checkbox checked={v} onCheckedChange={(x) => on(!!x)} data-testid="pessoa-lgpd-aceite" />
      <span><b>Aceite LGPD (obrigatório):</b> {t} <span className="text-xs text-muted-foreground">– data, hora e IP ficam gravados.</span></span>
    </label>
  );
}

export function LgpdTitular({ pid }) {
  const { user } = useAuth();
  const nav = useNavigate();
  const [mot, setMot] = useState("");
  if (user?.role !== "ADMIN") return null;
  const excluir = async () => {
    try {
      const { data } = await api.post(`/lgpd/titular/${pid}/excluir`, { motivo: mot });
      if (data.pode_excluir && window.confirm(`Excluir DEFINITIVAMENTE os dados pessoais de ${data.nome}? Os documentos serão apagados.`)) {
        await api.post(`/lgpd/titular/${pid}/excluir`, { motivo: mot, confirmar: true }); toast.success("Dados do titular excluídos (registro mantido)"); nav("/clientes");
      }
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="mb-4 flex flex-wrap items-end gap-2 rounded-lg border p-3 text-sm" data-testid="lgpd-titular-box">
      <b className="w-full">LGPD – pedido do titular</b>
      <Button size="sm" variant="outline" onClick={() => baixar(`/lgpd/titular/${pid}/exportar`, `titular-${pid}.json`)} data-testid="lgpd-exportar-btn">Exportar dados</Button>
      <div className="w-64"><TextField label="Motivo do pedido de exclusão" value={mot} onChange={setMot} testid="lgpd-excluir-motivo" /></div>
      <Button size="sm" variant="outline" className="text-red-600" disabled={mot.trim().length < 5} onClick={excluir} data-testid="lgpd-excluir-btn">Excluir dados do titular</Button>
    </div>
  );
}

function TextoAceite() {
  const [t, setT] = useState("");
  useEffect(() => { api.get("/lgpd/texto").then((r) => setT(r.data.modelo)).catch(() => {}); }, []);
  const salvar = async () => { try { await api.put("/lgpd/texto", { texto_aceite: t }); toast.success("Texto do aceite salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="mb-4" data-testid="lgpd-texto-card">
      <p className="mb-2 text-sm font-semibold">Texto do aceite LGPD (use [nome da imobiliária])</p>
      <Textarea value={t} onChange={(e) => setT(e.target.value)} data-testid="lgpd-texto" />
      <Button size="sm" className="mt-2" onClick={salvar} data-testid="lgpd-texto-salvar">Salvar texto</Button>
    </Card>
  );
}

export function LgpdAcessosPage() {
  const [f, setF] = useState({ acao: "", de: "", ate: "", registro_id: "", usuario: "" });
  const [us, setUs] = useState([]);
  useEffect(() => { api.get("/users/options").then((r) => setUs(r.data)).catch(() => {}); }, []);
  const [d, setD] = useState({ items: [], total: 0 });
  const load = () => api.get("/lgpd/acessos", { params: f }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [f.acao, f.de, f.ate, f.usuario]); // eslint-disable-line
  const s = (k) => (v) => setF({ ...f, [k]: v });
  return (
    <div data-testid="lgpd-page">
      <PageHead title="LGPD – acessos a dados sensíveis" sub="Quem visualizou, baixou, alterou, exportou ou excluiu CPF, RG, documentos, selfies e senhas de chaves, e as coletas de IP, rede e localização na presença do plantão.">
        <Button variant="outline" className="rounded-full" onClick={() => baixar("/lgpd/acessos.csv", "acessos-dados-sensiveis.csv", f)} data-testid="lgpd-exportar-csv">Exportar CSV</Button>
      </PageHead>
      <TextoAceite />
      <Card className="mb-4 flex flex-wrap items-end gap-3">
        <NativeSelect className="w-40" label="Ação" value={f.acao} onChange={s("acao")} placeholder="Todas" options={["visualizou", "baixou", "alterou", "exportou", "excluiu", "coletou"].map((v) => ({ value: v, label: v }))} testid="lgpd-filtro-acao" />
        <NativeSelect className="w-52" label="Usuário" value={f.usuario} onChange={s("usuario")} placeholder="Todos" options={us.map((u) => ({ value: u.id, label: u.name }))} testid="lgpd-filtro-usuario" />
        <DateField className="w-40" label="De" value={f.de} onChange={s("de")} testid="lgpd-filtro-de" />
        <DateField className="w-40" label="Até" value={f.ate} onChange={s("ate")} testid="lgpd-filtro-ate" />
        <div className="w-56"><TextField label="ID do registro" value={f.registro_id} onChange={s("registro_id")} testid="lgpd-filtro-registro" /></div>
        <Button variant="outline" onClick={load} data-testid="lgpd-filtrar">Filtrar</Button>
      </Card>
      {!d.items.length ? <Empty>Nenhum acesso registrado.</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm" data-testid="lgpd-tabela">
            <thead className="bg-secondary text-left text-xs uppercase"><tr><th className="p-2">Data/hora</th><th className="p-2">Usuário</th><th className="p-2">Ação</th><th className="p-2">Registro</th><th className="p-2">Dado</th><th className="p-2">IP</th></tr></thead>
            <tbody>{d.items.map((a) => <tr key={a.id} className="border-t" data-testid={`lgpd-acesso-${a.id}`}><td className="p-2">{fmtDateTime(a.em)}</td><td className="p-2">{a.user_nome}</td><td className="p-2 font-semibold">{a.acao}</td><td className="p-2">{a.registro_tipo}</td><td className="p-2">{a.dado}</td><td className="p-2">{a.ip}</td></tr>)}</tbody>
          </table>
          <p className="p-2 text-xs text-muted-foreground">{d.total} registro(s)</p>
        </Card>
      )}
    </div>
  );
}

const MB = (n) => (n ? `${(n / 1e6).toFixed(2)} MB` : "—");

function BackupCfg({ cfg, reload }) {
  const [c, setC] = useState(cfg);
  const salvar = async () => { try { await api.put("/backup/config", { ...c, retencao_dias: +c.retencao_dias }); toast.success("Configuração do backup salva"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="mb-4 flex flex-wrap items-end gap-3" data-testid="backup-cfg-card">
      <div className="w-32"><TextField label="Horário (HH:MM)" value={c.hora} onChange={(v) => setC({ ...c, hora: v })} testid="backup-cfg-hora" /></div>
      <div className="w-40"><TextField label="Guardar (dias)" type="number" value={c.retencao_dias} onChange={(v) => setC({ ...c, retencao_dias: v })} testid="backup-cfg-retencao" /></div>
      <Button size="sm" variant="outline" onClick={salvar} data-testid="backup-cfg-salvar">Salvar configuração</Button>
    </Card>
  );
}

export function BackupPage() {
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState("");
  const load = () => api.get("/backup").then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  if (!d) return null;
  const run = async (k, url, ok) => { setBusy(k); try { const { data } = await api.post(url); data.status === "falha" ? toast.error(`Falhou: ${data.erro || "ver relatório"}`) : toast.success(ok); load(); } catch (e) { toast.error(errMsg(e)); } setBusy(""); };
  return (
    <div data-testid="backup-page">
      <PageHead title="Backup" sub={d.local}>
        <Button className="rounded-full" disabled={!!busy} onClick={() => run("bk", "/backup/agora", "Backup concluído")} data-testid="backup-agora-btn">{busy === "bk" ? "Fazendo backup…" : "Fazer backup agora"}</Button>
        <Button variant="outline" className="rounded-full" disabled={!!busy} onClick={() => run("rs", "/backup/restaurar-teste", "Restauração de teste comprovada")} data-testid="backup-restaurar-btn">{busy === "rs" ? "Restaurando…" : "Testar restauração"}</Button>
      </PageHead>
      <p className="mb-4 text-sm text-muted-foreground" data-testid="backup-config">Automático todo dia às {d.config.hora} · guarda os últimos {d.config.retencao_dias} dias · restauração de teste automática 1 vez por mês.</p>
      <BackupCfg cfg={d.config} reload={load} />
      <Card className="mb-6 overflow-x-auto p-0">
        <table className="w-full text-sm" data-testid="backup-tabela">
          <thead className="bg-secondary text-left text-xs uppercase"><tr><th className="p-2">Data/hora</th><th className="p-2">Origem</th><th className="p-2">Status</th><th className="p-2">Banco</th><th className="p-2">Arquivos</th><th className="p-2">Duração</th></tr></thead>
          <tbody>{d.backups.map((b) => (
            <tr key={b.id} className="border-t" data-testid={`backup-linha-${b.id}`}>
              <td className="p-2">{fmtDateTime(b.em)}</td><td className="p-2">{b.origem}{b.por ? ` (${b.por})` : ""}</td>
              <td className={`p-2 font-semibold ${b.status === "falha" ? "text-red-600" : "text-emerald-700"}`}>{b.status}{b.expirado ? " · expirado" : ""}{b.erro ? ` – ${b.erro}` : ""}</td>
              <td className="p-2">{b.tamanho ? `${MB(b.tamanho)} · ${b.documentos} registros` : "—"}</td><td className="p-2">{b.arquivos_total != null ? `${b.arquivos_total} (${b.arquivos_novos || 0} novos)` : "—"}</td><td className="p-2">{b.duracao_s != null ? `${b.duracao_s} s` : "—"}</td>
            </tr>))}</tbody>
        </table>
        {!d.backups.length && <p className="p-4 text-sm text-muted-foreground">Nenhum backup ainda.</p>}
      </Card>
      <h3 className="mb-2 font-display text-base font-semibold">Relatórios de restauração de teste</h3>
      {d.restauracoes.map((r) => (
        <Card key={r.id} className="mb-2 text-sm" data-testid={`restauracao-${r.id}`}>
          <b className={r.status === "sucesso" ? "text-emerald-700" : "text-red-600"}>{r.status.toUpperCase()}</b> · {fmtDateTime(r.em)} ({r.origem}) · backup de {fmtDateTime(r.backup_em)} restaurado no banco separado <code>{r.banco}</code>
          <p>{r.colecoes} coleções, {r.documentos} registros · pessoas {r.amostra_dados?.pessoas}, leads {r.amostra_dados?.leads}, imóveis {r.amostra_dados?.imoveis}, usuários {r.amostra_dados?.usuarios}</p>
          <p>Arquivos conferidos: {(r.arquivos_conferidos || []).filter((x) => x.ok).length}/{(r.arquivos_conferidos || []).length} íntegros{r.erro ? ` · erro: ${r.erro}` : ""}</p>
        </Card>
      ))}
      {!d.restauracoes.length && <Empty>Nenhum teste de restauração ainda.</Empty>}
    </div>
  );
}
