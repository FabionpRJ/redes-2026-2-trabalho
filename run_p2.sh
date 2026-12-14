#!/bin/bash
# Parte 2: um fluxo Reno, C = 1,5 Mb/s, RTT = 20 ms, q = 20 e q = 100, 3 repeticoes.
# Uso: sudo ./run_p2.sh 2>&1 | tee run_p2.log      (~25 min; retoma de onde parou)
# Saida: dados/p2/q{20,100}/rep{1,2,3}/ na raiz do repositorio (pasta versionada).
set -e
RAIZ="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ/ig_starter"
sysctl -w net.ipv4.tcp_no_metrics_save=1

for q in 20 100; do
  for rep in 1 2 3; do
    out="$RAIZ/dados/p2/q$q/rep$rep"
    if [ -f "$out/metadata.json" ]; then echo "=== q=$q rep=$rep: ja existe, pulando"; continue; fi
    echo "=== q=$q rep=$rep ($(date +%H:%M:%S)) ==="
    mn -c > /dev/null 2>&1 || true
    python3 dumbbell.py --n 1 --cc reno --rtt-ms 20 --bw 1.5 --buffer $q \
      --duration 200 --qmon --ping --out "$out"
    python3 "$RAIZ/ci/check_run.py" "$out" --rtt-ms 20 --min-backoffs 3 || echo "!!! check_run falhou em $out"
  done
done
mn -c > /dev/null 2>&1 || true
# os arquivos foram criados como root: devolve ao usuario que chamou o sudo
[ -n "$SUDO_USER" ] && chown -R "$SUDO_USER": "$RAIZ/dados/p2"
echo "=== fim ($(date +%H:%M:%S)). Agora, sem sudo: ./plot_all.sh"
