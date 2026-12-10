import React from "react";

// Se uma tela quebrar ao desenhar, mostra um aviso em vez de deixar o sistema todo em branco.
// No Layout ele é reiniciado a cada troca de página, então basta clicar em outro item do menu.
export default class ErrorBoundary extends React.Component {
  constructor(props) { super(props); this.state = { erro: null }; }
  static getDerivedStateFromError(erro) { return { erro }; }
  componentDidCatch(erro, info) { console.error("Erro ao exibir a tela:", erro, info?.componentStack); }
  render() {
    if (!this.state.erro) return this.props.children;
    return (
      <div className="mx-auto mt-10 max-w-lg rounded-xl border border-red-200 bg-red-50 p-6 text-center" data-testid="erro-tela">
        <p className="font-display text-lg font-bold text-red-900">Não foi possível exibir esta tela.</p>
        <p className="mt-2 text-sm text-red-800">Tente de novo. Se continuar, avise o suporte com o texto abaixo.</p>
        <p className="mt-3 break-words rounded bg-white/70 p-2 text-left font-mono text-[11px] text-red-700">{String(this.state.erro?.message || this.state.erro)}</p>
        <button type="button" className="mt-4 rounded-full bg-primary px-4 py-2 text-sm font-semibold text-white" onClick={() => this.setState({ erro: null })} data-testid="erro-tela-tentar">Tentar de novo</button>
      </div>
    );
  }
}
