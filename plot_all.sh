#!/bin/bash
# Regenera todos os graficos e tabelas a partir dos dados brutos (sem Mininet, sem sudo): Partes 2, 4 e 5.
set -e
RAIZ="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ/ig_starter"
# daqui em diante, caminhos relativos a ig_starter/, para os arquivos gerados nao gravarem o caminho absoluto do clone
mkdir -p "../figuras"
for q in 20 100; do
  for rep in 1 2 3; do
    d="../dados/p2/q$q/rep$rep"
    python3 plot_cwnd.py "$d" -o "../figuras/p2-q$q-rep$rep.png" | tee "$d/rtt.txt"
  done
  cp "../figuras/p2-q$q-rep1.png" "../figuras/p2-q$q.png"
done
python3 "../analise_p2.py" "../dados/p2" | tee "../dados/p2/resumo.md"

# ---------------------------------------------------------------- Parte 4
P4="../dados/p4/reno-n2-B100"
if ls "$P4"/rep*/metadata.json > /dev/null 2>&1; then
  for d in "$P4"/rep*/; do
    rep=$(basename "$d")
    python3 plot_cwnd.py "$d" -o "../figuras/p4-cwnd-$rep.png" > /dev/null
    python3 p4_analise.py "$d" -o "../figuras/p4-decomp-$rep.png" \
      --val "../figuras/p4-backoffs-$rep.png" --json "$d/analise.json" > /dev/null
    python3 -c "import json,sys; r=json.load(open(sys.argv[1])); print(sys.argv[2], 'max|D-(U+I)|=%.1e' % r['max_erro_identidade'], 'reducoes', r['reducoes'], 'timeouts', r['timeouts'], 'soma antes da perda %.1f (c=%.1f)' % (r['soma_cwnd_antes_perda_media'], r['c']))" "$d/analise.json" "$rep"
  done
  cp "../figuras/p4-cwnd-rep1.png" "../figuras/p4-cwnd-reno-n2-B100.png"
  cp "../figuras/p4-decomp-rep1.png" "../figuras/p4-decomp-reno-n2-B100.png"
fi
if ls "$P4"/rep*/metadata.json > /dev/null 2>&1; then
  python3 p4_ciclos.py --fig "../figuras/p4-eventos-rep1.png" "$P4"/rep* > "../resultados_p4.txt"
  { echo; echo "# ---- sensibilidade (so resumo)"
    for d in 0.1 0.2 0.4; do for dep in 0.15 0.25 0.4; do
      python3 p4_ciclos.py --curto --delta $d --depois $dep "$P4"/rep*
    done; done
    python3 p4_ciclos.py --curto --antes 0.1 "$P4"/rep*
    python3 p4_ciclos.py --curto --piso-fator 1 "$P4"/rep*
  } >> "../resultados_p4.txt"
  sed -i "s#\.\./dados#dados#g" "../resultados_p4.txt"
fi

# ---------------------------------------------------------------- Parte 5
if ls ../dados/p5/reno-p*/rep*/metadata.json > /dev/null 2>&1; then
  python3 p5_analise.py "../dados/p5" --csv "../resultados_p5.csv" \
    -o "../figuras/p5-scaling.png" > "../resultados_p5.txt"
fi
