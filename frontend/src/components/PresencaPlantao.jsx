import { useEffect, useState } from "react";
import { toast } from "sonner";
import { LogOut, MapPinCheck, UsersRound } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { explicar } from "@/components/PermissaoExplica";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/Auth";
import { useConferirPonto } from "@/components/ConferirPonto";

const mapa = (lat, lng) => `https://www.google.com/maps?q=${lat},${lng}`;
// Tipo de conexão (o navegador não informa nome nem MAC do Wi-Fi; o IP público o servidor vê)
// Notebook/PC (mesma regra da sessão do corretor: iPad/tablet conta como computador): a presença é conferida pela internet do local
export const ehComputador = () => { const ua = navigator.userAgent || ""; return /iPhone|iPod/.test(ua) ? false : /iPad|Tablet/.test(ua) ? true : !/Mobile/.test(ua); };
const redeWeb = () => { const c = navigator.connection || {}; return { tipo: c.type === "wifi" ? "wifi" : c.type === "cellular" ? "celular" : c.type === "ethernet" ? "ethernet" : "desconhecido", app: "web", aparelho: ehComputador() ? "computador" : "celular" }; };
export const REDE = { ok: ["Internet do plantão conferida", "text-emerald-700"], divergente: ["Internet diferente da habitual (só registro)", "text-muted-foreground"], dados_moveis: ["Dados móveis (4G/5G)", "text-muted-foreground"], sem_referencia: ["Primeira rede registrada neste local", "text-muted-foreground"] };
export function RedeInfo({ r, testid }) {
  if (!r) return null;
  const [txt, cls] = REDE[r.confere?.status] || ["", "text-muted-foreground"];
  return <span className={`text-[11px] ${cls}`} title={`IP público ${r.ip_publico || "?"}${r.bssid ? ` · MAC do roteador ${r.bssid}` : ""}${r.confere?.conhecidas ? ` · conhecidas: ${r.confere.conhecidas}` : ""}`} data-testid={testid}>
    {[txt, `${r.ssid ? `Wi-Fi ${r.ssid}` : r.tipo === "wifi" ? "Wi-Fi" : ""}${r.bssid ? ` (${r.bssid})` : ""}`.trim(), `IP ${r.ip_publico || "?"}`].filter(Boolean).join(" · ")}</span>;
}

export const SIT = {
  chegou: ["Chegou", "bg-emerald-100 text-emerald-800"],
  saiu: ["Saiu do plantão", "bg-orange-100 text-orange-800"],
  atrasado: ["Ainda não marcou (turno começou)", "bg-red-100 text-red-800"],
  aguardando: ["Turno ainda não começou", "bg-slate-100 text-slate-700"],
  nao_marcou: ["Não marcou presença", "bg-stone-200 text-stone-700"],
};

/** Corretor: plantões de hoje com o botão "Estou no plantão". */
export function MeuPlantaoHoje() {
  const [rows, setRows] = useState([]);
  const load = () => api.get("/plantao/meu-hoje").then((r) => setRows(r.data)).catch(() => {});
  useEffect(() => { load(); window.addEventListener("presenca-changed", load); return () => window.removeEventListener("presenca-changed", load); }, []); // eslint-disable-line
  const [falha, setFalha] = useState({});
  const [busy, setBusy] = useState(null);
  const [conf, setConf] = useState({});  // divergência: pede para abrir o Google Maps e conferir
  const enviar = async (id, body) => {
    body = { ...body, rede: redeWeb() };
    try { const { data } = await api.post(`/plantoes/${id}/presenca`, body); if (data.voltou) toast.success("Você voltou ao plantão e entrou de novo na roleta"); else if (data.rede_ok) toast.success("Presença confirmada: internet do plantão conferida"); else if (data.erro) toast.warning(`Presença confirmada. O gerente foi avisado: ${data.erro}`); else toast.success(data.pendente ? "Presença enviada para aprovação do gerente" : "Presença confirmada no plantão"); setConf((c) => ({ ...c, [id]: null })); setFalha((f) => ({ ...f, [id]: null })); load(); window.dispatchEvent(new Event("presenca-changed")); }
    catch (e) {
      const d = e?.response?.data?.detail, m = errMsg(e);
      if (d?.code === "conferir_mapa") setConf((c) => ({ ...c, [id]: { ...d, aberto: false } })); else toast.error(m);
      if (!body?.falhou) setFalha((f) => ({ ...f, [id]: m })); load();
    } finally { setBusy(null); }
  };
  // "Estou no plantão": confere a localização (GPS) com o local cadastrado
  const marcar = async (id, extra = {}) => {
    if (!(await explicar("plantao"))) return;
    // Notebook/PC: confere a internet do local (IP público, visto pelo servidor). A posição do notebook vai só como informação.
    if (ehComputador()) {
      setBusy(id);
      const semPos = () => enviar(id, { ...extra });
      if (!navigator.geolocation) semPos();
      else navigator.geolocation.getCurrentPosition((p) => enviar(id, { lat: p.coords.latitude, lng: p.coords.longitude, precisao: p.coords.accuracy, ...extra }), semPos, { enableHighAccuracy: false, timeout: 6000, maximumAge: 60000 });
      return;
    }
    // Erro de localização não barra o corretor: confirma a presença e o gerente recebe o erro (e o link do Google Maps, se houver).
    if (!navigator.geolocation) { setBusy(id); enviar(id, { falhou: true, motivo: "Este aparelho não informa a localização.", ...extra }); return; }
    setBusy(id);
    // A 1ª posição do celular costuma vir pela rede (erro de centenas de metros). Acompanha o GPS por até 20 s
    // e usa a leitura mais precisa, parando assim que ficar boa (±30 m).
    let melhor = null, fim = false, w = null, t = null;
    const concluir = (er) => {
      if (fim) return; fim = true; navigator.geolocation.clearWatch(w); clearTimeout(t);
      if (melhor) enviar(id, { lat: melhor.latitude, lng: melhor.longitude, precisao: melhor.accuracy, ...extra });
      else enviar(id, { falhou: true, motivo: er?.code === 1 ? "Localização bloqueada no aparelho." : "Não foi possível obter a localização (GPS sem sinal ou desligado).", ...extra });
    };
    w = navigator.geolocation.watchPosition((p) => { if (!melhor || p.coords.accuracy < melhor.accuracy) melhor = p.coords; if (melhor.accuracy <= 30) concluir(); },
      (er) => { if (er.code === 1 || !melhor) concluir(er); }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
    t = setTimeout(() => concluir({ code: 3 }), 20000);
  };
  // "Sair do plantão": sai da roleta (não recebe mais leads do plantão) até tocar em "Voltar ao plantão"
  const sair = async (p) => {
    const m = window.prompt(`Sair do plantão em ${p.local_nome}? Você sai da roleta e não recebe mais leads do plantão.\n\nMotivo (opcional):`, "");
    if (m == null) return;
    setBusy(p.id);
    try { await api.post(`/plantoes/${p.id}/sair`, { motivo: m }); toast.success("Você saiu do plantão e da roleta"); load(); window.dispatchEvent(new Event("presenca-changed")); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(null); }
  };
  const falhou = (id) => { const m = window.prompt("Explique o motivo (vai para o gerente):", falha[id] || "GPS sem sinal"); if (m != null) enviar(id, { falhou: true, motivo: m }); };
  const hm = new Date().toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });
  const vis = rows.filter((p) => p.pode_marcar || p.presenca_pendente || (p.presenca && p.fim > hm));
  if (!vis.length) return null;
  return (
    <Card className="mb-6 space-y-2 border-2 border-primary/40 p-4" data-testid="meu-plantao-hoje">
      <p className="flex items-center gap-2 font-semibold"><MapPinCheck className="h-5 w-5 text-primary" />{vis.every((p) => p.presenca) ? "Seu plantão hoje" : "Confirme sua presença no plantão"}</p>
      {vis.map((p) => (
        <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2" data-testid={`meu-plantao-${p.id}`}>
          <span className="min-w-0 break-words text-sm"><b>{p.local_nome}</b> · {p.inicio}–{p.fim}</span>
          {p.presenca && p.saida ? <div className="flex w-full flex-col gap-2 sm:w-auto sm:items-end">
                <span className="rounded-full bg-orange-100 px-3 py-1 text-xs font-bold text-orange-900" data-testid={`meu-plantao-saiu-${p.id}`}>Você saiu do plantão às {p.saida.hora} · fora da roleta</span>
                <Button variant="outline" className="h-auto min-h-10 w-full whitespace-normal px-3 py-2 text-sm sm:w-auto" disabled={busy === p.id} onClick={() => { setBusy(p.id); enviar(p.id, {}); }} data-testid={`voltar-ao-plantao-${p.id}`}><MapPinCheck className="mr-1 h-4 w-4 shrink-0" />Voltar ao plantão</Button>
              </div>
            : p.presenca ? <div className="flex w-full flex-col gap-2 sm:w-auto sm:items-end">
                <span className="rounded-full bg-emerald-600 px-3 py-1 text-center text-xs font-bold text-white" data-testid={`meu-plantao-presenca-${p.id}`}>NO PLANTÃO até {p.fim} · desde {p.presenca.hora}</span>
                <Button variant="outline" className="h-auto min-h-10 w-full whitespace-normal border-red-300 px-3 py-2 text-sm text-red-700 hover:bg-red-50 sm:w-auto" disabled={busy === p.id} onClick={() => sair(p)} data-testid={`sair-do-plantao-${p.id}`}><LogOut className="mr-1 h-4 w-4 shrink-0" />Sair do plantão</Button>
              </div>
            : p.presenca_pendente ? <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900" data-testid={`meu-plantao-pendente-${p.id}`}>Presença aguardando aprovação do gerente</span>
            : p.pode_marcar ? <div className="flex w-full flex-col gap-2 sm:w-auto sm:items-end">
                <Button size="lg" className="h-auto min-h-12 w-full whitespace-normal px-4 py-2 text-base sm:w-auto" disabled={busy === p.id} onClick={() => marcar(p.id)} data-testid={`estou-no-plantao-${p.id}`}><MapPinCheck className="mr-1 h-5 w-5 shrink-0" />{busy === p.id ? (ehComputador() ? "Conferindo a internet do plantão…" : "Conferindo localização…") : "ESTOU NO PLANTÃO"}</Button>
                {conf[p.id] && <div className="w-full space-y-1.5 rounded-lg border-2 border-amber-400 bg-amber-50 p-2 sm:max-w-sm" data-testid={`presenca-conferir-${p.id}`}>
                  <p className="text-xs font-semibold leading-snug text-amber-900">{conf[p.id].motivo === "rede_divergente" ? "Internet diferente da de sempre do plantão" : "Sua localização não bateu com o plantão"}: abra o Google Maps e confira se o ponto azul (você) está no plantão.</p>
                  <a href={conf[p.id].mapa_ponto} target="_blank" rel="noreferrer" onClick={() => setConf((c) => ({ ...c, [p.id]: { ...c[p.id], aberto: true } }))}
                    className="flex min-h-10 w-full items-center justify-center rounded-md bg-amber-600 px-3 py-2 text-sm font-bold text-white" data-testid={`presenca-abrir-maps-${p.id}`}>Abrir o Google Maps com a localização</a>
                  <Button className="h-auto min-h-10 w-full whitespace-normal py-2 text-sm" disabled={!conf[p.id].aberto || busy === p.id} onClick={() => marcar(p.id, { mapa_conferido: true })} data-testid={`presenca-conferi-${p.id}`}>
                    {conf[p.id].aberto ? (conf[p.id].motivo === "rede_divergente" ? "Conferi: estou no plantão, confirmar" : "Conferi: tentar de novo") : "Abra o mapa primeiro"}</Button>
                </div>}
                {falha[p.id] && <Button variant="outline" className="h-auto min-h-10 w-full whitespace-normal px-3 py-2 text-sm leading-tight sm:w-auto" onClick={() => falhou(p.id)} data-testid={`presenca-falhou-${p.id}`}>Estou no local: confirmar e avisar o gerente</Button>}
                {falha[p.id] && <p className="w-full break-words text-xs leading-snug text-red-700 sm:max-w-sm sm:text-right" data-testid={`presenca-falha-msg-${p.id}`}>{falha[p.id]}</p>}
                {falha[p.id] && p.presenca_tentativa?.ponto && <p className="w-full break-words text-xs leading-snug text-muted-foreground sm:max-w-sm sm:text-right" data-testid={`presenca-ponto-${p.id}`}>
                  Ponto usado: {p.presenca_tentativa.ponto.origem === "local" ? "cadastro do local" : "localização do produto"} ·{" "}
                  <a className="text-primary underline" href={mapa(p.presenca_tentativa.ponto.lat, p.presenca_tentativa.ponto.lng)} target="_blank" rel="noreferrer">ver ponto</a> ·{" "}
                  <a className="text-primary underline" href={mapa(p.presenca_tentativa.lat, p.presenca_tentativa.lng)} target="_blank" rel="noreferrer">onde você está</a></p>}
              </div>
              : <span className="text-xs text-muted-foreground">O botão "Estou no plantão" aparece perto do início</span>}
        </div>
      ))}
    </Card>
  );
}

/** Gerente/ADM: quem já chegou ao plantão hoje. */
export function PresencaHoje() {
  const [d, setD] = useState(null);
  const { can } = useAuth();
  const [dlgPonto, conferir] = useConferirPonto();
  const [rl, setRl] = useState(0);
  useEffect(() => { const f = () => setRl((x) => x + 1); window.addEventListener("presenca-changed", f); return () => window.removeEventListener("presenca-changed", f); }, []);
  useEffect(() => { const l = () => api.get("/plantao/presenca-hoje").then((r) => setD(r.data)).catch(() => {}); l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, [rl]);
  if (!d?.plantoes?.length) return null;
  return (
    <Card className="mb-6 space-y-3 p-4" data-testid="presenca-hoje" id="presenca">
      {dlgPonto}
      <div className="flex flex-wrap items-center gap-2">
        <p className="mr-2 flex items-center gap-2 font-semibold"><UsersRound className="h-5 w-5 text-primary" />Presença no plantão hoje</p>
        {Object.entries(d.contagem).filter(([, n]) => n).map(([k, n]) => <span key={k} className={`rounded-full px-2 py-0.5 text-xs font-semibold ${SIT[k][1]}`} data-testid={`presenca-contagem-${k}`}>{SIT[k][0]}: {n}</span>)}
      </div>
      <div className="divide-y">
        {d.plantoes.map((p) => (
          <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5 text-sm" data-testid={`presenca-${p.id}`}>
            <span><b>{p.corretor_nome}</b> · {p.local_nome} · {p.inicio}–{p.fim}</span>
            {p.presenca_pendente && <span className="flex items-center gap-1 text-xs" data-testid={`presenca-pendente-${p.id}`}>Pendente ({p.presenca_pendente.motivo}{p.presenca_pendente.distancia_m != null ? ` · GPS a ${p.presenca_pendente.distancia_m} m, ±${p.presenca_pendente.precisao_m ?? "?"} m` : ""})
              {p.presenca_pendente.lat != null && <a className="text-primary underline" href={`https://www.google.com/maps?q=${p.presenca_pendente.lat},${p.presenca_pendente.lng}`} target="_blank" rel="noreferrer">onde estava</a>}
              <Button size="sm" className="h-7" onClick={() => api.post(`/plantoes/${p.id}/presenca/decidir`, { aprovar: true }).then(() => { toast.success("Presença aprovada"); window.dispatchEvent(new Event("presenca-changed")); }).catch((e) => toast.error(errMsg(e)))} data-testid={`presenca-aprovar-${p.id}`}>Aprovar</Button>
              <Button size="sm" variant="outline" className="h-7" onClick={() => api.post(`/plantoes/${p.id}/presenca/decidir`, { aprovar: false }).then(() => { toast.success("Presença recusada"); window.dispatchEvent(new Event("presenca-changed")); }).catch((e) => toast.error(errMsg(e)))} data-testid={`presenca-recusar-${p.id}`}>Recusar</Button></span>}
            {!p.presenca && p.presenca_tentativa?.distancia_m != null && <span className="flex w-full flex-wrap items-center gap-1 text-xs" data-testid={`presenca-tentativa-${p.id}`}>
              <span className="text-red-700">Tentou às {p.presenca_tentativa.hora}: GPS a {p.presenca_tentativa.distancia_m} m do ponto ({p.presenca_tentativa.ponto?.origem === "empreendimento" ? "localização do produto" : "cadastro do local"})</span>
              <a className="text-primary underline" href={mapa(p.presenca_tentativa.lat, p.presenca_tentativa.lng)} target="_blank" rel="noreferrer">onde estava</a>
              {p.presenca_tentativa.ponto && <a className="text-primary underline" href={mapa(p.presenca_tentativa.ponto.lat, p.presenca_tentativa.ponto.lng)} target="_blank" rel="noreferrer">ponto cadastrado</a>}
              {can("escala.gerenciar") && <Button size="sm" variant="outline" className="h-auto min-h-7 whitespace-normal py-1" onClick={() => conferir({ lat: p.presenca_tentativa.lat, lng: p.presenca_tentativa.lng, precisao: p.presenca_tentativa.precisao_m, titulo: `Corrigir o ponto de ${p.local_nome}`,
                detalhe: `É a posição do GPS de ${p.corretor_nome}. Ao salvar, ela passa a ser o ponto do plantão e a presença dele é confirmada.`,
                onSalvar: () => api.post(`/plantoes/${p.id}/presenca/corrigir-ponto`).then(() => { toast.success("Ponto do plantão corrigido e presença confirmada"); window.dispatchEvent(new Event("presenca-changed")); }).catch((e) => toast.error(errMsg(e))) })} data-testid={`presenca-corrigir-ponto-${p.id}`}>Corrigir ponto: usar onde o corretor está</Button>}
            </span>}
            <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${SIT[p.situacao][1]}`} data-testid={`presenca-status-${p.id}`}>
              {p.situacao === "chegou" ? `Chegou às ${p.presenca.hora}${p.presenca.atraso_min ? ` (${p.presenca.atraso_min} min de atraso)` : ""}` : p.situacao === "saiu" ? `Chegou às ${p.presenca.hora} · saiu às ${p.saida.hora}${p.saida.motivo ? ` (${p.saida.motivo})` : ""}` : SIT[p.situacao][0]}
            </span>
            {p.presenca?.via === "gps_coleta" && <span className="flex items-center gap-1 text-xs font-semibold text-amber-700" data-testid={`presenca-fora-raio-${p.id}`}>
              GPS a {p.presenca.distancia_m} m do ponto (raio {p.presenca.raio_m} m): FORA do raio · <a href={`https://www.google.com/maps/search/?api=1&query=${p.presenca.lat},${p.presenca.lng}`} target="_blank" rel="noreferrer" className="underline">onde ele estava</a></span>}
            {p.presenca?.via === "rede_nao_confere" && <span className="flex items-center gap-1 text-xs font-semibold text-amber-700" data-testid={`presenca-rede-erro-${p.id}`}>
              {p.presenca.erro}{p.presenca.lat != null && <> · <a href={mapa(p.presenca.lat, p.presenca.lng)} target="_blank" rel="noreferrer" className="underline">posição aproximada</a></>}</span>}
            {p.presenca?.via === "rede" && <span className="text-xs font-semibold text-emerald-700" data-testid={`presenca-rede-ok-${p.id}`}>Pelo notebook · internet do plantão conferida</span>}
            {p.presenca?.via === "sem_gps" && <span className="flex items-center gap-1 text-xs font-semibold text-amber-700" data-testid={`presenca-sem-gps-${p.id}`}>
              Erro de localização: {p.presenca.erro}{p.presenca.lat != null && <> · <a href={mapa(p.presenca.lat, p.presenca.lng)} target="_blank" rel="noreferrer" className="underline">última posição</a></>}</span>}
            {(p.presenca || p.presenca_pendente || p.presenca_tentativa)?.rede && <span className="flex w-full flex-wrap items-center gap-1" data-testid={`presenca-rede-${p.id}`}>
              <RedeInfo r={(p.presenca || p.presenca_pendente || p.presenca_tentativa).rede} testid={`presenca-rede-info-${p.id}`} />
              {p.presenca?.rede && p.presenca.rede.confere?.status !== "ok" && p.presenca.rede.ip_publico && can("escala.gerenciar") && <Button size="sm" variant="outline" className="h-6 px-2 text-[11px]"
                onClick={() => window.confirm(`Confirmar que ${p.corretor_nome} estava no plantão? A internet ${p.presenca.rede.ip_publico} passa a ser conhecida de ${p.local_nome} e as próximas presenças pelo notebook nela são confirmadas sem aviso.`) && api.post(`/plantoes/${p.id}/presenca/usar-rede`).then(() => { toast.success("Internet marcada como a do plantão"); window.dispatchEvent(new Event("presenca-changed")); }).catch((e) => toast.error(errMsg(e)))}
                data-testid={`presenca-usar-rede-${p.id}`}>Esta é a internet do plantão</Button>}
              {p.presenca?.rede_divergente && p.presenca.lat != null && <a className="text-[11px] text-primary underline" href={mapa(p.presenca.lat, p.presenca.lng)} target="_blank" rel="noreferrer">ver no Google Maps</a>}</span>}
          </div>
        ))}
      </div>
    </Card>
  );
}
