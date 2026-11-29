import { useEffect, useState } from "react";
import { Download, Share, PlusSquare, MoreVertical, Monitor, Smartphone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// Instalação do PWA: guarda o pedido de instalação do navegador assim que ele chega (antes de qualquer tela montar)
let pedido = null;
const ouvintes = new Set();
if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); pedido = e; ouvintes.forEach((f) => f()); });
  window.addEventListener("appinstalled", () => { pedido = null; ouvintes.forEach((f) => f()); });
}
export const ENDERECO = (process.env.REACT_APP_PROD_URL || window.location.origin).replace(/^https?:\/\//, "");
const ua = () => navigator.userAgent || "";
export const instalado = () => window.matchMedia?.("(display-mode: standalone)").matches || window.matchMedia?.("(display-mode: window-controls-overlay)").matches || window.navigator.standalone === true;
export function ambiente() {
  const u = ua();
  const ios = /iphone|ipad|ipod/i.test(u) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  if (ios) return "iphone";
  if (/android/i.test(u)) return "android";
  if (/firefox/i.test(u)) return "firefox";
  if (/edg\//i.test(u)) return "edge";
  if (/chrome|crios/i.test(u)) return "chrome";
  if (/safari/i.test(u) && /mac os/i.test(u)) return "safari_mac";
  return "outro";
}
export function usePedidoInstalacao() {
  const [, setN] = useState(0);
  useEffect(() => { const f = () => setN((n) => n + 1); ouvintes.add(f); return () => ouvintes.delete(f); }, []);
  return pedido;
}

const Passo = ({ n, icone: I, children }) => (
  <li className="flex items-start gap-3"><span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-primary text-xs font-bold text-white">{n}</span>
    <span className="flex-1 text-sm">{children}{I && <I className="ml-1 inline h-4 w-4 align-text-bottom text-primary" />}</span></li>);

export const PASSOS = {
  android: [["Abra o endereço no Google Chrome do celular.", null], ["Toque em INSTALAR APLICATIVO (ou no menu ⋮ do Chrome → \"Instalar app\").", MoreVertical], ["Confirme em \"Instalar\". O ícone Imobi360 aparece na tela inicial.", null]],
  iphone: [["Abra o endereço no Safari (no iPhone, só o Safari instala).", null], ["Toque no botão Compartilhar (quadrado com a seta para cima), na barra de baixo.", Share], ["Role e toque em \"Adicionar à Tela de Início\".", PlusSquare], ["Toque em \"Adicionar\" e abra o Imobi360 pelo ícone (para receber notificações, iOS 16.4 ou mais novo).", null]],
  chrome: [["No Chrome do computador, clique em INSTALAR APLICATIVO (ou no ícone de instalar na barra de endereço).", Monitor], ["Confirme em \"Instalar\": o atalho vai para a área de trabalho/menu Iniciar e o app abre em janela própria.", null], ["No Windows, clique com o botão direito no ícone da barra de tarefas → \"Fixar na barra de tarefas\".", null]],
  edge: [["No Edge, clique em INSTALAR APLICATIVO (ou ··· → Aplicativos → \"Instalar Imobi360\").", Monitor], ["Confirme em \"Instalar\" e marque \"Fixar na barra de tarefas\" e \"Criar atalho na área de trabalho\".", null]],
  safari_mac: [["No Safari do Mac (versão 17 ou mais nova), abra o menu Arquivo → \"Adicionar ao Dock\".", null], ["Confirme em \"Adicionar\": o Imobi360 fica no Dock e abre em janela própria.", null]],
  firefox: [["O Firefox não instala aplicativos. Para instalar como aplicativo, use Chrome ou Edge.", null], ["O uso pelo Firefox continua normal, sem instalar.", null]],
};
PASSOS.outro = PASSOS.chrome;

export function ComoInstalar({ so }) {
  const lista = so ? [so] : ["android", "iphone", "chrome", "edge", "safari_mac", "firefox"];
  const tit = { android: "Celular Android", iphone: "iPhone / iPad", chrome: "Computador – Chrome (Windows/Mac)", edge: "Computador – Edge (Windows)", safari_mac: "Mac – Safari", firefox: "Firefox", outro: "Computador" };
  return (
    <div className="space-y-4" data-testid="como-instalar">
      <p className="rounded-md bg-secondary p-2 text-xs">Endereço do sistema: <b data-testid="como-instalar-endereco">{ENDERECO}</b></p>
      {lista.map((k) => <div key={k} data-testid={`como-instalar-${k}`}><p className="mb-2 flex items-center gap-1 text-sm font-semibold">{k === "android" || k === "iphone" ? <Smartphone className="h-4 w-4" /> : <Monitor className="h-4 w-4" />}{tit[k]}</p>
        <ol className="space-y-2">{PASSOS[k].map(([t, I], i) => <Passo key={t} n={i + 1} icone={I}>{t}</Passo>)}</ol></div>)}
    </div>);
}

// Botão "INSTALAR APLICATIVO": instala direto onde o navegador permite; senão mostra o passo a passo do aparelho
export function InstalarAppBtn({ className = "", onEvento, soComPedido }) {
  const ev = usePedidoInstalacao();
  const [ajuda, setAjuda] = useState(false);
  if (instalado() || (soComPedido && !ev)) return null;
  const so = ambiente();
  const clicar = async () => {
    onEvento?.("clicou_instalar");
    if (ev) { ev.prompt(); const r = await ev.userChoice.catch(() => null); onEvento?.(r?.outcome === "accepted" ? "instalou" : "recusou"); return; }
    setAjuda(true);
  };
  return (
    <>
      <Button size="sm" variant="outline" className={className} onClick={clicar} data-testid="instalar-aplicativo-btn"><Download className="h-4 w-4 md:mr-1" /><span className="hidden md:inline">INSTALAR APLICATIVO</span></Button>
      <Dialog open={ajuda} onOpenChange={setAjuda}>
        <DialogContent className="max-h-[90vh] max-w-md overflow-y-auto" data-testid="instalar-aplicativo-passos">
          <DialogHeader><DialogTitle>Instalar o Imobi360</DialogTitle></DialogHeader>
          <ComoInstalar so={so} />
        </DialogContent>
      </Dialog>
    </>);
}
