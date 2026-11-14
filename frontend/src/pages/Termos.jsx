import { useParams } from "react-router-dom";
import { Logo, useIdentidade } from "@/components/Marca";

export default function Termos({ tipo }) {
  const d = useIdentidade();
  const t = tipo === "privacidade" ? { titulo: "Política de Privacidade (LGPD)", texto: d.privacidade_texto, url: d.privacidade_url } : { titulo: "Termos de Uso", texto: d.termos_texto, url: d.termos_url };
  useParams();
  return (
    <div className="mx-auto max-w-3xl px-4 py-10" data-testid={`pagina-${tipo}`}>
      <Logo className="mb-6 h-12" />
      <h1 className="mb-4 font-display text-3xl font-bold">{t.titulo}</h1>
      {t.url && <p className="mb-4"><a href={t.url} target="_blank" rel="noreferrer" className="text-primary underline">Abrir documento completo</a></p>}
      <p className="whitespace-pre-line text-sm leading-relaxed">{t.texto || "Documento ainda não cadastrado pela imobiliária."}</p>
    </div>
  );
}
