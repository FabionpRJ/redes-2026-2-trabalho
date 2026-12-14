#!/bin/bash
# Parte 4: n = 2 fluxos Reno, RTT 40 ms, C = 10 Mb/s, B = 100, fluxo 2 entra em t = 15 s,
# 5 repeticoes. Uso: sudo ./run_p4.sh 2>&1 | tee run_p4.log   (~15 min; retoma de onde parou)
# Saida: dados/p4/reno-n2-B100/rep{1..5}/ na raiz do repositorio (pasta versionada).
# Alem do pedido: --qmon (fila do gargalo) e vmstat.txt (CPU a cada 1 s), para investigar
# a vazao abaixo de C vista na rodada de teste.
set -e
RAIZ="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ/ig_starter"
sysctl -w net.ipv4.tcp_no_metrics_save=1
REPS=${REPS:-5}

for rep in $(seq 1 "$REPS"); do
  out="$RAIZ/dados/p4/reno-n2-B100/rep$rep"
  if [ -f "$out/metadata.json" ]; then echo "=== rep=$rep: ja existe, pulando"; continue; fi
  echo "=== reno n=2 B=100 rep=$rep ($(date +%H:%M:%S)) ==="
  mn -c > /dev/null 2>&1 || true
  mkdir -p "$out"
  vmstat -t 1 > "$out/vmstat.txt" & VM=$!
  python3 dumbbell.py --n 2 --cc reno --rtt-ms 40 --bw 10 --buffer 100 \
    --stagger 15 --duration 150 --qmon --out "$out"
  kill $VM 2>/dev/null || true
  python3 "$RAIZ/ci/check_run.py" "$out" --rtt-ms 40,40 --min-backoffs 5 || echo "!!! check_run falhou em $out"
  awk '$1 ~ /^[0-9]+$/ && NF >= 17 {s+=$15; n++; if (n==1 || $15+0 < m+0) m=$15} END {if (n) printf "    CPU ociosa: media %.0f%%, minimo %d%%\n", s/n, m}' "$out/vmstat.txt"
done
mn -c > /dev/null 2>&1 || true
[ -n "$SUDO_USER" ] && chown -R "$SUDO_USER": "$RAIZ/dados/p4"
echo "=== fim ($(date +%H:%M:%S)). Agora, sem sudo: ./plot_all.sh"
