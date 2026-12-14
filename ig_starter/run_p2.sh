#!/bin/bash
# Parte 2: um fluxo Reno, C = 1,5 Mb/s, RTT = 20 ms, buffer q = 20 e q = 100,
# 3 repeticoes cada. Cada rodada leva ~3,5 min (total ~21 min).
# Uso (de qualquer pasta): sudo ./run_p2.sh      REPS=1 sudo -E ./run_p2.sh para testar
# Saida: ../dados/p2/q{20,100}/rep{1,2,3}/ (pasta versionada do repositorio)
set -e
cd "$(dirname "$0")"
REPS=${REPS:-3}
OUT=../dados/p2

for B in 20 100; do
  for rep in $(seq 1 "$REPS"); do
    out="$OUT/q${B}/rep${rep}"
    [ -f "$out/metadata.json" ] && { echo "pulando $out (ja existe)"; continue; }
    mn -c >/dev/null 2>&1 || true
    python3 dumbbell.py --n 1 --cc reno --rtt-ms 20 --bw 1.5 --buffer "$B" \
            --duration 200 --qmon --ping --out "$out"
    python3 ../ci/check_run.py "$out" --rtt-ms 20 --min-backoffs 3
  done
done
mn -c >/dev/null 2>&1 || true

mkdir -p ../figuras
for B in 20 100; do
  python3 plot_cwnd.py "$OUT/q${B}/rep1" -o "../figuras/p2-q${B}.png"
done
