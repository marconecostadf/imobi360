import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, Trash2, Pencil } from "lucide-react";
import { api } from "@/lib/api";
import { DIAS } from "@/lib/escala";
import { useProdutos } from "@/components/CadastroCorretor";
import { Card, NativeSelect, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { QtdGrid, turnoDe } from "@/components/escala/Turnos";
import { useAuth } from "@/context/Auth";
import { Exclusoes } from "@/components/escala/Exclusoes";
import { erroEscala } from "@/components/escala/ErroEscala";
import { pegarGps } from "@/lib/gps";
import { useConferirPonto } from "@/components/ConferirPonto";

const NOVO = { tipo: "empreendimento", empreendimento_id: "", nome: "", dias: [1, 2, 3, 4, 5, 6], ativo: true,
  periodos: [{ nome: "Manhã", inicio: "08:00", fim: "13:00", vagas: 1 }, { nome: "Tarde", inicio: "13:00", fim: "18:00", vagas: 1 }], qtd_corretores_dia: 2 };

export { pegarGps };
const mapa = (lat, lng) => `https://www.google.com/maps?q=${lat},${lng}`;

function Editor({ inicial, onSaved, onCancel }) {
  const produtos = useProdutos().filter((p) => p.id !== "imoveis");
  const [f, setF] = useState({ ...inicial, qtd_corretores_dia: inicial.qtd_corretores_dia ?? ((inicial.periodos || []).length === 2 ? 2 : null) });
  const [prec, setPrec] = useState(null);
  const [dlgPonto, conferir] = useConferirPonto();
  const usarGps = () => pegarGps().then((g) => conferir({ ...g, titulo: "Conferir o ponto do plantão", rotulo: "Conferi, usar este ponto", onRecoletar: usarGps,
    detalhe: "Depois de conferir, o ponto vai para o formulário; ele é gravado quando você tocar em \"Salvar local\".",
    onSalvar: async () => { setF((x) => ({ ...x, lat: g.lat, lng: g.lng })); setPrec(g.precisao); } })).catch((e) => window.alert(e.message));
  const um = f.periodos.length === 2 && Number(f.qtd_corretores_dia) === 1;
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const per = (i, k, v) => setF((x) => ({ ...x, periodos: x.periodos.map((p, j) => (j === i ? { ...p, [k]: k === "vagas" ? Number(v) : v } : p)) }));
  const salvar = async () => {
    try { f.id ? await api.put(`/plantao-locais/${f.id}`, f) : await api.post("/plantao-locais", f); toast.success("Local salvo"); onSaved(); } catch (e) { erroEscala(e); }
  };
  return (
    <Card className="space-y-4" data-testid="local-editor">
      <div className="grid gap-3 sm:grid-cols-3">
        <NativeSelect label="Tipo" value={f.tipo} onChange={s("tipo")} options={[{ value: "empreendimento", label: "Empreendimento" }, { value: "avulso", label: "Local avulso (stand, escritório)" }]} testid="local-tipo" />
        {f.tipo === "empreendimento" && <NativeSelect label="Empreendimento" value={f.empreendimento_id} onChange={s("empreendimento_id")} options={produtos.map((p) => ({ value: p.id, label: p.nome }))} testid="local-emp" />}
        <TextField label={f.tipo === "empreendimento" ? "Nome (opcional)" : "Nome do local"} value={f.nome} onChange={s("nome")} testid="local-nome" />
        <TextField label="Prioridade (1 = maior)" type="number" min="1" value={f.prioridade ?? ""} onChange={(v) => s("prioridade")(Number(v) || "")} testid="local-prioridade" />
      </div>
      <div><p className="mb-1 text-xs font-semibold uppercase text-muted-foreground">Dias da semana em que a escala funciona</p>
        <div className="mb-1 flex gap-1">{[["Todos", [0, 1, 2, 3, 4, 5, 6]], ["Seg a Sex", [1, 2, 3, 4, 5]], ["Fim de semana", [0, 6]]].map(([l, d]) => <button key={l} type="button" onClick={() => s("dias")(d)} className="rounded-full border px-2 py-0.5 text-[11px]" data-testid={`local-dias-${l}`}>{l}</button>)}</div>
        <div className="flex flex-wrap gap-1">{DIAS.map((d, i) => (
          <button key={d} type="button" onClick={() => s("dias")(f.dias.includes(i) ? f.dias.filter((x) => x !== i) : [...f.dias, i])} data-testid={`local-dia-${i}`}
            className={`rounded-full border px-3 py-1 text-xs font-semibold ${f.dias.includes(i) ? "bg-primary text-primary-foreground" : ""}`}>{d}</button>))}</div></div>
      <div className="space-y-2"><p className="text-xs font-semibold uppercase text-muted-foreground">Períodos (1 ou 2)</p>
        {f.periodos.map((p, i) => (
          <div key={i} className="flex flex-wrap items-center gap-2">
            <Input className="w-28" value={p.nome} onChange={(e) => per(i, "nome", e.target.value)} data-testid={`local-per-nome-${i}`} />
            <Input className="w-28" type="time" value={p.inicio} onChange={(e) => per(i, "inicio", e.target.value)} data-testid={`local-per-ini-${i}`} />
            <Input className="w-28" type="time" value={p.fim} onChange={(e) => per(i, "fim", e.target.value)} data-testid={`local-per-fim-${i}`} />
            <select className="h-9 rounded-md border bg-background px-1 text-xs" value={p.turno || turnoDe(p)} onChange={(e) => per(i, "turno", e.target.value)} data-testid={`local-per-turno-${i}`} aria-label="Turno"><option value="manha">Manhã</option><option value="tarde">Tarde</option><option value="outro">Integral/noite</option></select>
            <span className="text-xs">vagas</span><Input className="w-16" type="number" min={1} value={um ? 1 : p.vagas} disabled={um} onChange={(e) => per(i, "vagas", e.target.value)} data-testid={`local-per-vagas-${i}`} />
            {f.periodos.length > 1 && <Button size="icon" variant="ghost" onClick={() => s("periodos")(f.periodos.filter((_, j) => j !== i))} data-testid={`local-per-rem-${i}`}><Trash2 className="h-4 w-4" /></Button>}
          </div>
        ))}
        {f.periodos.length === 2 && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-2 text-sm" data-testid="local-qtd-dia-box">
            <b>Quantidade de corretores no dia</b>
            <Input className="w-20" type="number" min={1} value={f.qtd_corretores_dia ?? ""} onChange={(e) => s("qtd_corretores_dia")(e.target.value === "" ? null : Number(e.target.value))} data-testid="local-qtd-corretores-dia" />
            <span className="text-xs text-muted-foreground" data-testid="local-qtd-dia-ajuda">{um ? "Com 1 corretor no dia, o mesmo corretor faz manhã e tarde (conta como 1 plantão de dia inteiro)." : "2 ou mais = como hoje: cada período com as suas vagas."}</span>
          </div>
        )}
        <div className="flex flex-wrap items-end gap-2 rounded-lg border border-sky-200 bg-sky-50 p-2 text-sm" data-testid="local-gps-box">
          {dlgPonto}
          <b className="w-full">Localização do plantão (presença com GPS)</b>
          {f.tipo === "empreendimento" && <label className="flex w-full items-start gap-2 text-sm" data-testid="local-ponto-proprio-box">
            <input type="checkbox" className="mt-1" checked={!!f.ponto_proprio} onChange={(e) => s("ponto_proprio")(e.target.checked)} data-testid="local-ponto-proprio" />
            <span><b>Plantão fora do produto</b> (ação de rua, feira, stand em outro endereço): usa um ponto próprio, coletado aqui no local do plantão</span></label>}
          {f.tipo === "empreendimento" && !f.ponto_proprio ? <>
          <label className="text-xs">Raio (metros)<Input className="w-24" type="number" min={20} value={f.raio_m ?? 300} onChange={(e) => s("raio_m")(Number(e.target.value) || 300)} data-testid="local-raio" /></label>
          <span className="w-full text-xs text-muted-foreground" data-testid="local-gps-produto-ajuda">O ponto deste plantão é a <b>localização do produto</b>: é a localização marcada como <b>Ponto do plantão</b> em Localizações do produto (a mesma que o corretor envia ao cliente). O raio é a distância máxima aceita no "Estou no plantão".</span>
          </> : <>
          <label className="text-xs">Latitude<Input className="w-32" type="number" step="any" value={f.lat ?? ""} onChange={(e) => s("lat")(e.target.value === "" ? null : Number(e.target.value))} data-testid="local-lat" /></label>
          <label className="text-xs">Longitude<Input className="w-32" type="number" step="any" value={f.lng ?? ""} onChange={(e) => s("lng")(e.target.value === "" ? null : Number(e.target.value))} data-testid="local-lng" /></label>
          <label className="text-xs">Raio (metros)<Input className="w-24" type="number" min={20} value={f.raio_m ?? 300} onChange={(e) => s("raio_m")(Number(e.target.value) || 300)} data-testid="local-raio" /></label>
          <Button size="sm" variant="outline" onClick={usarGps} data-testid="local-usar-gps">{f.lat != null ? "Coletar de novo" : "Usar minha localização"}</Button>
          {f.lat != null && f.lng != null && <a className="text-xs text-primary underline" href={mapa(f.lat, f.lng)} target="_blank" rel="noreferrer" data-testid="local-ver-mapa">Ver no mapa</a>}
          {prec != null && <span className={`text-xs ${prec > 50 ? "font-semibold text-red-700" : "text-emerald-700"}`} data-testid="local-precisao">Precisão da leitura: ±{prec} m</span>}
          <span className="w-full text-xs text-muted-foreground">O raio é a distância máxima (em metros) entre o corretor e este ponto para o botão "Estou no plantão" aceitar. Colete a localização pelo celular, no próprio local. Sem latitude/longitude, a presença é marcada sem conferência e a administração é avisada.</span>
          </>}
        </div>
        {f.periodos.length < 2 && <Button size="sm" variant="outline" onClick={() => s("periodos")([...f.periodos, { nome: "Tarde", inicio: "13:00", fim: "18:00", vagas: 1 }])} data-testid="local-per-add">+ período</Button>}
      </div>
      {um ? <p className="text-xs text-muted-foreground" data-testid="local-qtd-grid-fixa">Quantidade por dia fixa em 1 (o mesmo corretor faz manhã e tarde).</p> : <QtdGrid f={f} setF={setF} />}
      <div className="flex items-center gap-2"><Switch checked={f.ativo} onCheckedChange={s("ativo")} data-testid="local-ativo" /><span className="text-sm">Ativo</span></div>
      <div className="flex gap-2"><Button onClick={salvar} data-testid="local-salvar">Salvar local</Button><Button variant="ghost" onClick={onCancel}>Cancelar</Button></div>
    </Card>
  );
}

// "Não permitir o mesmo corretor nos dois plantões do mesmo dia" — por local, salvo no próprio local (mesma rota/regras)
function UmPlantaoPorDia({ locais, onSaved }) {
  const { can } = useAuth();
  const alternar = async (l, v) => {
    try {
      const { data } = await api.put(`/plantao-locais/${l.id}`, { ...l, um_plantao_por_dia: v });
      toast.success(`${l.nome}: ${v ? "Ligado" : "Desligado"}`);
      const cf = data?.conflitos_dois;
      if (cf) window.alert(cf.length ? `Parâmetro ligado. Escalas publicadas com corretor nos dois plantões do dia (nada foi alterado automaticamente):\n• ${cf.map((x) => x.texto).join("\n• ")}` : "Parâmetro ligado. Nenhum corretor está nos dois plantões do mesmo dia nas escalas publicadas.");
      onSaved();
    } catch (e) { erroEscala(e); }
  };
  return (
    <div className="space-y-1 border-t pt-3" data-testid="param-um-plantao">
      <p className="text-sm">Não permitir o mesmo corretor nos dois plantões do mesmo dia</p>
      <p className="text-xs text-muted-foreground">Vale somente nos dias com mais de um plantão no local.</p>
      {locais.map((l) => (
        <label key={l.id} className="flex items-center gap-2 text-sm"><Switch checked={!!l.um_plantao_por_dia} disabled={!can("escala.local_um_plantao") || l.qtd_corretores_dia === 1} onCheckedChange={(v) => alternar(l, v)} data-testid={`param-um-plantao-${l.id}`} />
          {l.nome} <b className="text-xs" data-testid={`param-um-plantao-estado-${l.id}`}>({l.qtd_corretores_dia === 1 ? "não se aplica: 1 corretor no dia" : l.um_plantao_por_dia ? "Ligado" : "Desligado"})</b></label>))}
      {!locais.length && <p className="text-xs text-muted-foreground">Cadastre um local primeiro.</p>}
    </div>
  );
}

function Parametros({ locais, onSaved }) {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/escala/config").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  const salvar = async () => { try { setC((await api.put("/escala/config", c)).data); toast.success("Parâmetros salvos"); } catch (e) { erroEscala(e); } };
  return (
    <Card className="space-y-3" data-testid="escala-parametros">
      <h3 className="font-display text-lg font-semibold">Parâmetros da escala</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label="Horário do aviso da véspera (Brasília)" type="time" value={c.lembrete_hora} onChange={(v) => setC({ ...c, lembrete_hora: v })} testid="param-lembrete" />
        <TextField label="Aviso antes do início do turno (horas)" type="number" value={c.aviso_antes_h ?? 2} onChange={(v) => setC({ ...c, aviso_antes_h: Number(v) })} testid="param-aviso-antes" />
        <label className="flex items-center gap-2 text-sm"><Switch checked={c.aviso_vespera_ativo !== false} onCheckedChange={(v) => setC({ ...c, aviso_vespera_ativo: v })} data-testid="param-aviso-vespera-ativo" />Aviso de plantão na véspera</label>
        <label className="flex items-center gap-2 text-sm"><Switch checked={c.aviso_antes_ativo !== false} onCheckedChange={(v) => setC({ ...c, aviso_antes_ativo: v })} data-testid="param-aviso-antes-ativo" />Aviso de plantão antes do início</label>
        <TextField label="Aviso antecipado de ausência (horas)" type="number" value={c.aviso_antecipado_h} onChange={(v) => setC({ ...c, aviso_antecipado_h: Number(v) })} testid="param-antecedencia" />
      </div>
      <label className="flex items-center gap-2 text-sm"><Switch checked={c.trocas_aprovacao} onCheckedChange={(v) => setC({ ...c, trocas_aprovacao: v })} data-testid="param-aprovacao" />Trocas e cessões exigem aprovação do gerente (padrão: só notificar a cadeia acima)</label>
      <label className="flex items-center gap-2 text-sm"><Switch checked={c.regra_dupla !== false} onCheckedChange={(v) => setC({ ...c, regra_dupla: v })} data-testid="param-regra-dupla" />Evitar a MESMA DUPLA em plantões consecutivos do local</label>
      <label className="flex items-center gap-2 text-sm"><Switch checked={c.regra_consecutivo !== false} onCheckedChange={(v) => setC({ ...c, regra_consecutivo: v })} data-testid="param-regra-consecutivo" />Evitar o MESMO CORRETOR em dias consecutivos (todas as escalas)</label>
      <label className="flex items-center gap-2 text-sm"><Switch checked={c.oferecer_vaga} onCheckedChange={(v) => setC({ ...c, oferecer_vaga: v })} data-testid="param-oferecer" />Oferecer plantões vagos (ausência) aos colegas elegíveis</label>
      <Button onClick={salvar} data-testid="param-salvar">Salvar parâmetros</Button>
      <UmPlantaoPorDia locais={locais} onSaved={onSaved} />
      <Exclusoes locais={locais} />
    </Card>
  );
}

// Localização e raio do plantão, visíveis no cadastro e atualizáveis quantas vezes precisar
function LocalizacaoLinha({ l, onSaved }) {
  const { can } = useAuth();
  const [busy, setBusy] = useState(false);
  const [dlgPonto, conferir] = useConferirPonto();
  const prod = l.empreendimento_id && !l.ponto_proprio ? (l.ponto_produto || {}) : null;
  const pt = prod || l;
  const tem = pt.lat != null && pt.lng != null && pt.lat !== "" && pt.lng !== "";
  const salvar = async (body, ok) => { try { await api.put(`/plantao-locais/${l.id}/localizacao`, body); toast.success(ok); onSaved(); } catch (e) { erroEscala(e); } };
  const coletar = async () => {
    setBusy(true);
    try {
      const g = await pegarGps();
      conferir({ ...g, titulo: `Conferir o ponto de ${l.nome}`, onRecoletar: coletar, onSalvar: () => salvar(g, "Localização do plantão atualizada") });
    } catch (e) { window.alert(e.message); } finally { setBusy(false); }
  };
  const raio = () => { const v = window.prompt(`Raio do plantão ${l.nome} em metros (distância máxima aceita no "Estou no plantão"):`, String(l.raio_m ?? 300)); if (v != null && Number(v) > 0) salvar({ raio_m: Number(v) }, "Raio atualizado"); };
  return (
    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs" data-testid={`local-gps-${l.id}`}>
      {dlgPonto}
      {tem ? <span>📍 {prod ? "Ponto do plantão (Localizações do produto): " : l.ponto_proprio ? "Ponto próprio (fora do produto): " : ""}<b>{pt.lat}, {pt.lng}</b> · raio <b data-testid={`local-raio-${l.id}`}>{l.raio_m ?? 300} m</b>
        {pt.localizacao_em && <span className="text-muted-foreground"> · coletada em {new Date(pt.localizacao_em).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" })}{pt.localizacao_por ? ` por ${pt.localizacao_por}` : ""}{pt.localizacao_precisao_m != null ? ` (±${pt.localizacao_precisao_m} m)` : ""}</span>}
        {" "}<a className="text-primary underline" href={mapa(pt.lat, pt.lng)} target="_blank" rel="noreferrer">Ver no mapa</a></span>
        : <span className="font-semibold text-red-700" data-testid={`local-sem-gps-${l.id}`}>📍 {prod ? "Produto sem localização coletada" : "Sem localização cadastrada"} (raio {l.raio_m ?? 300} m)</span>}
      {prod ? <a className="text-primary underline" href={`/loteamentos/${l.empreendimento_id}`} data-testid={`local-ir-produto-${l.id}`}>{tem ? "Trocar nas Localizações do produto" : "Cadastrar nas Localizações do produto"}</a>
        : can("escala.gerenciar") && <Button size="sm" variant="outline" className="h-7" disabled={busy} onClick={coletar} data-testid={`local-coletar-${l.id}`}>{busy ? "Obtendo localização…" : tem ? "Coletar localização de novo" : "Coletar localização (estou no local)"}</Button>}
      {can("escala.gerenciar") && <>
        <Button size="sm" variant="ghost" className="h-7" onClick={raio} data-testid={`local-alterar-raio-${l.id}`}>Alterar raio</Button></>}
    </div>
  );
}

export default function Locais() {
  const [items, setItems] = useState([]);
  const [ed, setEd] = useState(null);
  const produtos = useProdutos();
  const load = () => api.get("/plantao-locais").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  const rem = async (l) => { if (!window.confirm(`Remover ${l.nome}?`)) return; const r = await api.delete(`/plantao-locais/${l.id}`); toast.success(r.data.desativado ? "Local tem plantões: foi desativado" : "Local removido"); load(); };
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
      <div className="space-y-3">
        <div className="flex justify-between"><h3 className="font-display text-lg font-semibold">Locais de plantão</h3><Button onClick={() => setEd(NOVO)} data-testid="local-novo"><Plus className="mr-1 h-4 w-4" />Novo local</Button></div>
        {ed && <Editor inicial={ed} onSaved={() => { setEd(null); load(); }} onCancel={() => setEd(null)} />}
        {items.map((l) => (
          <Card key={l.id} className={`flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between ${l.ativo ? "" : "opacity-60"}`} data-testid={`local-${l.id}`}>
            <div className="min-w-0 break-words"><p className="font-semibold"><span className="mr-1 rounded bg-secondary px-1.5 text-xs" data-testid={`local-prio-${l.id}`}>Prioridade {l.prioridade ?? "—"}</span>{l.nome} {!l.ativo && <span className="text-xs">(inativo)</span>}</p>
              <p className="text-xs text-muted-foreground">{l.tipo === "avulso" ? "Local avulso" : `Empreendimento: ${produtos.find((p) => p.id === l.empreendimento_id)?.nome || "-"}`} · {l.dias.map((d) => DIAS[d]).join(", ")}</p>
              <p className="text-xs">{l.periodos.map((p) => (p && typeof p === "object" ? `${p.nome} ${p.inicio}–${p.fim} (${p.vagas} vaga${p.vagas > 1 ? "s" : ""})` : "turno inválido – corrigir")).join(" · ")}</p>
              {l.periodos.length === 2 && <p className="text-xs" data-testid={`local-qtd-dia-${l.id}`}>Corretores no dia: <b>{l.qtd_corretores_dia ?? "—"}</b>{l.qtd_corretores_dia === 1 ? " (mesmo corretor manhã e tarde)" : ""}</p>}
              {l.um_plantao_por_dia && <p className="text-xs font-semibold text-amber-700" data-testid={`local-um-plantao-${l.id}`}>Mesmo corretor nos dois plantões do dia: não permitido</p>}
              <LocalizacaoLinha l={l} onSaved={load} /></div>
            <div className="flex shrink-0 gap-1"><Button size="sm" variant="outline" onClick={() => { window.location.href = `/escala?aba=montar&local=${l.id}${l.empreendimento_id ? `&produto=${l.empreendimento_id}` : ""}`; }} data-testid={`local-montar-${l.id}`}>Montar escala</Button>
              <Button size="icon" variant="ghost" onClick={() => setEd(l)} data-testid={`local-editar-${l.id}`}><Pencil className="h-4 w-4" /></Button>
              <Button size="icon" variant="ghost" onClick={() => rem(l)} data-testid={`local-remover-${l.id}`}><Trash2 className="h-4 w-4" /></Button></div>
          </Card>
        ))}
        {!items.length && !ed && <p className="text-sm text-muted-foreground">Nenhum local cadastrado.</p>}
      </div>
      <Parametros locais={items} onSaved={load} />
    </div>
  );
}
