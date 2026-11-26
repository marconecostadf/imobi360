import { useState } from "react";
import { toast } from "sonner";
import { CheckCircle2, Circle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const PL = { android: "Android", pwa: "PWA instalado", web: "Navegador" };
const cmpV = (a, b) => { const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number); for (let i = 0; i < 3; i += 1) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0); } return 0; };
const nomes = (xs) => xs.map((x) => PL[x] || x).join(", ");

// Motivo (sempre visível) de o botão "Nova versão" estar desabilitado; null = habilitado
export function motivoNova(info) {
  if (!info) return "Carregando a versão do build implantado…";
  if (!info.build_web) return "Não foi possível ler a versão do build implantado (/version.json). Faça o Deploy de novo ou recarregue a página.";
  const a = info.apk;
  if (a?.status === "ok" && cmpV(a.versao, info.build_web) > 0) return `O APK da pasta (${a.versao}) é mais novo que o site (${info.build_web}). Faça o Deploy no Emergent para o site chegar à ${a.versao}, ou publique ${a.versao} só no Android no passo 2 abaixo.`;
  if (a?.status === "ok" && cmpV(a.versao, info.build_web) < 0 && info.registro_build) return `O APK da pasta (${a.versao}) está desatualizado: gere o APK ${info.build_web} e troque o arquivo da pasta. A versão ${info.build_web} já está cadastrada; continue no passo a passo abaixo.`;
  if (info.registro_build?.status === "publicada" && !info.faltam?.length) return `A versão ${info.build_web} já foi publicada em todas as plataformas. Faça um novo Deploy para gerar uma nova versão.`;
  if (info.registro_build) return `A versão ${info.build_web} do build implantado já está cadastrada. Use o passo a passo abaixo para publicá-la (não é preciso criar outra).`;
  return null;
}

// Passo 2: o que publicar agora, com o motivo quando não houver nada a fazer
function plano(info) {
  const bw = info.build_web, r = info.registro_build;
  const apkOk = info.apk?.status !== "ok" || info.apk.versao === bw;
  const elegiveis = (xs) => xs.filter((x) => x !== "android" || apkOk);
  if (!bw) return { motivo: motivoNova(info) };
  if (!r) {
    const pls = elegiveis(["android", "pwa", "web"]);
    return { acao: "criar", pls, rotulo: `Cadastrar e publicar ${bw} para: ${nomes(pls)}`, aviso: apkOk ? null : cmpV(info.apk.versao, bw) > 0 ? `Android fica de fora: o APK da pasta (${info.apk.versao}) é mais novo; publique-o só no Android abaixo.` : `Android fica de fora: o APK da pasta é ${info.apk.versao}. Gere o APK ${bw} e volte aqui.` };
  }
  if (r.status !== "publicada") {
    const fora = (r.plataformas || []).includes("android") && !apkOk;
    return fora ? { motivo: cmpV(info.apk.versao, bw) > 0 ? `A versão ${bw} está cadastrada com Android, mas o APK da pasta já é ${info.apk.versao}: edite a ${bw} e desmarque Android para publicá-la no site/PWA, e publique ${info.apk.versao} só no Android abaixo.`
      : `A versão ${bw} está cadastrada com Android, mas o APK da pasta é ${info.apk.versao}. Gere o APK ${bw} (ou edite a versão e desmarque Android).` }
      : { acao: "publicar", rotulo: `Testar link e publicar ${bw} para: ${nomes(r.plataformas || [])}` };
  }
  const pls = elegiveis(info.faltam || []);
  if (!info.faltam?.length) return { motivo: `A versão ${bw} já foi publicada em todas as plataformas. Faça um novo Deploy para gerar uma nova versão.`, feito: true };
  if (!pls.length && cmpV(info.apk.versao, bw) > 0) return { motivo: info.registro_apk?.status === "publicada" ? `Android já está na ${info.apk.versao} (mais nova). Faça o Deploy no Emergent para o site/PWA chegar à ${info.apk.versao}.` : `O Android vai receber a ${info.apk.versao} (APK mais novo): publique-a só no Android abaixo.`, feito: info.registro_apk?.status === "publicada" };
  if (!pls.length) return { motivo: `Falta só o Android: o APK da pasta é ${info.apk.versao}. Gere o APK ${bw} e troque o arquivo da pasta.` };
  return { acao: "faltantes", pls, rotulo: `Publicar ${bw} também para: ${nomes(pls)}` };
}

function Passo({ n, titulo, ok, children, testid }) {
  return (
    <div className="flex gap-3" data-testid={testid}>
      {ok ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" /> : <Circle className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />}
      <div className="min-w-0 flex-1 space-y-1 text-sm"><p className="font-semibold">{n}. {titulo}</p>{children}</div>
    </div>);
}

// APK à frente do site (ex.: APK 1.0.30 × build 1.0.29): publicar o APK só no Android, sem esperar o Deploy
function apkNaFrente(info) {
  const a = info.apk;
  if (a?.status !== "ok" || !info.build_web || cmpV(a.versao, info.build_web) <= 0) return null;
  const r = info.registro_apk;
  return { versao: a.versao, codigo: a.codigo, feito: r?.status === "publicada", r };
}

export function VersoesGuia({ info, onAvisar, onDone }) {
  const [busy, setBusy] = useState(false);
  if (!info) return null;
  const bw = info.build_web, r = info.registro_build, pl = plano(info);
  const run = async () => {
    setBusy(true);
    try {
      if (pl.acao === "faltantes") await api.post(`/app-versoes/${r.id}/publicar-faltantes`, { plataformas: pl.pls });
      else {
        const id = pl.acao === "criar" ? (await api.post("/app-versoes", { numero: bw, notas: `Versão ${bw}`, plataformas: pl.pls, versao_apk: pl.pls.includes("android") ? bw : "" })).data.id : r.id;
        const t = (await api.post(`/app-versoes/${id}/testar-link`)).data;
        if (t.status !== "ativo") throw new Error(`Link do APK: ${t.label}. Verifique a pasta do Drive e clique de novo.`);
        await api.post(`/app-versoes/${id}/publicar`);
      }
      toast.success(`Versão ${bw} publicada`);
      onDone();
    } catch (e) { toast.error(e.response ? errMsg(e) : e.message); onDone(); } finally { setBusy(false); }
  };
  const publicada = r?.status === "publicada";
  const af = apkNaFrente(info);
  const soAndroid = async () => {
    setBusy(true);
    try {
      const id = af.r?.id || (await api.post("/app-versoes", { numero: af.versao, notas: `Versão ${af.versao} (Android)`, plataformas: ["android"], versao_apk: af.versao })).data.id;
      const t = (await api.post(`/app-versoes/${id}/testar-link`)).data;
      if (t.status !== "ativo") throw new Error(`Link do APK: ${t.label}`);
      await api.post(`/app-versoes/${id}/publicar`);
      toast.success(`${af.versao} publicada no Android`);
    } catch (e) { toast.error(e.response ? errMsg(e) : e.message); } finally { setBusy(false); onDone(); }
  };
  return (
    <Card className="mb-4 space-y-4 p-4" data-testid="versoes-guia">
      <h3 className="font-display text-lg font-semibold">Passo a passo da publicação</h3>
      <Passo n={1} titulo="Conferir" ok={!!bw && !info.alerta_versoes} testid="guia-conferir">
        <p>Build implantado (site/PWA): <b data-testid="guia-build">{bw || "não identificado"}</b> · APK da pasta: <b data-testid="guia-apk">{info.apk?.status === "ok" ? info.apk.versao : "não lido"}</b></p>
        <p>Publicada em: <b data-testid="guia-plataformas">{publicada ? nomes(info.publicada_em_plataformas || []) : "nenhuma plataforma"}</b></p>
        {info.alerta_versoes && <p className="text-amber-800" data-testid="guia-alerta">{info.alerta_versoes}</p>}
        {info.alteracoes_nao_implantadas && <p className="text-sky-800" data-testid="guia-nao-implantadas">Há alterações ainda não implantadas. Faça o Deploy no Emergent para publicá-las.</p>}
      </Passo>
      <Passo n={2} titulo="Publicar" ok={pl.feito} testid="guia-publicar">
        {pl.acao && <Button size="sm" disabled={busy} onClick={run} data-testid="guia-publicar-btn">{busy ? "Publicando…" : pl.rotulo}</Button>}
        {pl.aviso && <p className="text-amber-800" data-testid="guia-publicar-aviso">{pl.aviso}</p>}
        {pl.motivo && <p className={pl.feito ? "text-emerald-800" : "text-amber-800"} data-testid="guia-publicar-motivo">{pl.motivo}</p>}
        {af && <div className="rounded-lg bg-sky-50 p-2 text-sky-900" data-testid="guia-apk-na-frente">
          <p>O APK da pasta ({af.versao}, versionCode {af.codigo}) é mais novo que o site ({bw}). O próximo Deploy no Emergent leva o site/PWA para {af.versao}; até lá dá para publicar {af.versao} só no Android.</p>
          {af.feito ? <p className="font-semibold" data-testid="guia-apk-publicado">{af.versao} já publicada no Android.</p>
            : <Button size="sm" className="mt-1" disabled={busy} onClick={soAndroid} data-testid="guia-publicar-android">Publicar {af.versao} só no Android</Button>}
        </div>}
      </Passo>
      <Passo n={3} titulo="Avisar usuários" ok={false} testid="guia-avisar">
        {publicada ? <Button size="sm" variant="outline" onClick={() => onAvisar(r)} data-testid="guia-avisar-btn">Avisar usuários sobre a {bw}</Button>
          : <p className="text-muted-foreground" data-testid="guia-avisar-motivo">Disponível depois de publicar (passo 2).</p>}
      </Passo>
    </Card>);
}
