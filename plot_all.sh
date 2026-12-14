#!/bin/bash
# Regenera todos os graficos a partir dos dados brutos (sem Mininet, sem sudo). Por enquanto: Parte 2.
set -e
RAIZ="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ/ig_starter"
mkdir -p "$RAIZ/figuras"
for q in 20 100; do
  for rep in 1 2 3; do
    d="$RAIZ/dados/p2/q$q/rep$rep"
    python3 plot_cwnd.py "$d" -o "$RAIZ/figuras/p2-q$q-rep$rep.png" | tee "$d/rtt.txt"
  done
  cp "$RAIZ/figuras/p2-q$q-rep1.png" "$RAIZ/figuras/p2-q$q.png"
done
python3 "$RAIZ/analise_p2.py" "$RAIZ/dados/p2" | tee "$RAIZ/dados/p2/resumo.md"
