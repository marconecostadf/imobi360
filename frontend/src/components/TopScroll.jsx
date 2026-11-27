import { useEffect, useRef, useState } from "react";

// Barra de rolagem horizontal espelhada acima do conteúdo (sincronizada nos dois sentidos).
export function TopScroll({ className = "", testid, children, onScroll }) {
  const top = useRef(null);
  const body = useRef(null);
  const [w, setW] = useState(0);
  const [cw, setCw] = useState(0);
  useEffect(() => {
    const el = body.current;
    const medir = () => { setW(el.scrollWidth); setCw(el.clientWidth); };
    medir();
    const ro = new ResizeObserver(medir);
    ro.observe(el);
    [...el.children].forEach((c) => ro.observe(c));
    return () => ro.disconnect();
  });
  const sync = (de, para) => () => { if (para.current && Math.abs(para.current.scrollLeft - de.current.scrollLeft) > 1) para.current.scrollLeft = de.current.scrollLeft; };
  return (
    <>
      {w > cw + 1 && <div ref={top} onScroll={sync(top, body)} className="mb-1 overflow-x-auto overflow-y-hidden" style={{ height: 14 }} data-testid={`${testid}-scroll-topo`}><div style={{ width: w, height: 1 }} /></div>}
      <div ref={body} onScroll={(e) => { sync(body, top)(); onScroll?.(e); }} className={className} data-testid={testid}>{children}</div>
    </>
  );
}
