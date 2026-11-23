import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, BASE, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/Marca";

export default function PublicMaterial() {
  const { tok } = useParams();
  const [d, setD] = useState(null);
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/public/materiais/${tok}`).then((r) => setD(r.data)).catch((e) => setErro(errMsg(e))); }, [tok]);
  const confirmar = async () => { setBusy(true); try { const { data } = await api.post(`/public/materiais/${tok}/confirmar`); setD({ ...d, ...data }); } catch (e) { setErro(errMsg(e)); } finally { setBusy(false); } };
  const br = (s) => new Date(s).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  return (
    <div className="flex min-h-screen items-start justify-center bg-secondary/40 p-4" data-testid="public-material">
      <div className="w-full max-w-md space-y-4 rounded-2xl bg-card p-6 shadow">
        <Logo className="h-12" fallback={d ? <p className="font-display text-lg font-bold">{d.imobiliaria}</p> : null} />
        {erro && <p className="text-sm text-red-700" data-testid="public-material-erro">{erro}</p>}
        {d && <>
          <h1 className="font-display text-xl font-bold">Retirada de materiais</h1>
          <p className="text-sm"><b>{d.retirante}</b>, confira a retirada na {d.imobiliaria}:</p>
          <ul className="space-y-1 text-sm" data-testid="public-material-dados">{d.itens.map((i) => <li key={i.material_id}>{i.qtd} × <b>{i.nome}</b></li>)}
            <li>Retirada: {br(d.retirada_em)}{d.local_evento ? ` · ${d.local_evento}` : ""}</li></ul>
          {d.situacao === "aguardando" ? <>
            <img src={`${BASE}/api/public/materiais/${tok}/selfie`} alt="selfie" className="h-24 w-24 rounded-full object-cover" data-testid="public-material-selfie" />
            <Button className="w-full" onClick={confirmar} disabled={busy} data-testid="public-material-confirmar">CONFIRMO A RETIRADA</Button>
          </> : <p className="rounded bg-emerald-100 p-3 text-sm font-semibold text-emerald-900" data-testid="public-material-situacao">{d.situacao_rotulo}{d.confirmada_em ? ` em ${br(d.confirmada_em)}` : ""}</p>}
        </>}
      </div>
    </div>
  );
}
