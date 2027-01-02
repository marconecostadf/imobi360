import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Camera, CheckCircle2 } from "lucide-react";
import { ehCelular } from "@/lib/whats";
import { Button } from "@/components/ui/button";

const ERROS = {
  NotFoundError: "Este computador não tem câmera. Faça o pedido pelo celular: a selfie é obrigatória.",
  NotAllowedError: "O acesso à câmera está bloqueado. Toque no cadeado ao lado do endereço do site, permita a câmera e tente de novo.",
  NotReadableError: "A câmera está em uso por outro programa. Feche-o e tente de novo.",
};
const MIN = 60000;

// Reduz para 1280 px e regrava: foto leve e sem os dados escondidos do arquivo (localização, aparelho).
async function preparar(origem, w, h) {
  const k = Math.min(1, 1280 / Math.max(w, h));
  const c = document.createElement("canvas");
  c.width = Math.round(w * k); c.height = Math.round(h * k);
  c.getContext("2d").drawImage(origem, 0, 0, c.width, c.height);
  const b = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.8));
  if (!b) throw new Error("foto");
  return b;
}

/** Selfie tirada na hora: no celular abre o aplicativo de câmera; no computador usa a webcam. Não oferece galeria. */
export function SelfieAgora({ onFoto }) {
  const video = useRef(null), arquivo = useRef(null), stream = useRef(null), vivo = useRef(true);
  const [on, setOn] = useState(false);
  const [previa, setPrevia] = useState(null);
  const [erro, setErro] = useState("");
  const celular = ehCelular();
  const parar = () => { stream.current?.getTracks().forEach((t) => t.stop()); stream.current = null; };
  useEffect(() => { vivo.current = true; return () => { vivo.current = false; parar(); }; }, []);
  useEffect(() => () => { if (previa) URL.revokeObjectURL(previa); }, [previa]);

  const pronta = (b) => { if (!vivo.current) return; setPrevia(URL.createObjectURL(b)); setErro(""); onFoto(b); };
  const abrir = async () => {
    setErro("");
    if (celular) { arquivo.current.click(); return; }
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error(), { name: "NotFoundError" });
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } });
      if (!vivo.current) { s.getTracks().forEach((t) => t.stop()); return; }
      parar(); stream.current = s; video.current.srcObject = s; await video.current.play(); setOn(true);
    } catch (e) { parar(); if (vivo.current) setErro(ERROS[e?.name] || "Não foi possível abrir a câmera. Tente de novo ou faça o pedido pelo celular."); }
  };
  const tirar = async () => {
    const v = video.current;
    if (!v.videoWidth) return;
    try { const b = await preparar(v, v.videoWidth, v.videoHeight); parar(); setOn(false); pronta(b); } catch { toast.error("Não foi possível tirar a foto. Tente de novo"); }
  };
  const doCelular = async (e) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    if (Date.now() - f.lastModified > 5 * MIN) { setErro("Esta foto não foi tirada agora. Abra a câmera e tire uma nova selfie."); return; }
    const url = URL.createObjectURL(f);
    try {
      const img = new Image(); img.src = url; await img.decode();
      pronta(await preparar(img, img.naturalWidth, img.naturalHeight));
    } catch { setErro("Não foi possível ler a foto. Tire outra."); } finally { URL.revokeObjectURL(url); }
  };
  return (
    <div className="space-y-2 rounded-lg border bg-secondary/40 p-3" data-testid="selfie-agora">
      <p className="text-sm font-semibold">Selfie para comprovar que você está disponível *</p>
      <p className="text-xs text-muted-foreground">Tire a foto agora. Só quem autoriza o pedido vê a imagem, e ela é apagada quando sua participação termina ou o pedido é encerrado.</p>
      <video ref={video} className={`aspect-[4/3] w-full rounded-lg bg-black object-cover [transform:scaleX(-1)] ${on ? "" : "hidden"}`} playsInline muted data-testid="selfie-video" />
      {previa && !on && <div className="flex items-center gap-3"><img src={previa} alt="Sua selfie" className="h-28 w-28 rounded-lg object-cover" data-testid="selfie-previa" /><span className="flex items-center gap-1 text-sm font-medium text-emerald-700"><CheckCircle2 className="h-4 w-4" />Selfie pronta</span></div>}
      {erro && <p className="rounded-md bg-red-50 p-2 text-sm text-red-800" role="alert" data-testid="selfie-erro">{erro}</p>}
      {celular && <input ref={arquivo} type="file" accept="image/*" capture="user" className="hidden" onChange={doCelular} data-testid="selfie-arquivo" />}
      {on ? <Button type="button" className="h-11 w-full" onClick={tirar} data-testid="selfie-tirar"><Camera />Tirar foto</Button>
        : <Button type="button" variant="outline" className="h-11 w-full bg-white" onClick={abrir} data-testid="selfie-abrir"><Camera />{previa ? "Tirar outra" : "Abrir câmera"}</Button>}
    </div>
  );
}
