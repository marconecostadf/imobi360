import { FilterX } from "lucide-react";
import { Button } from "@/components/ui/button";

export const LimparFiltros = ({ onClick, testid = "limpar-filtros-btn", ativo = true }) => (
  <Button type="button" variant="ghost" size="sm" className="self-end rounded-full text-muted-foreground" disabled={!ativo} onClick={onClick} data-testid={testid}>
    <FilterX className="mr-1 h-4 w-4" />Limpar filtros
  </Button>
);
