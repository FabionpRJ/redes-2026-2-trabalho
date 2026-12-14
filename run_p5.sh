#!/bin/bash
# Parte 5: um fluxo Reno, RTT 100 ms, C = 50 Mb/s, B = 2000, perda aleatoria p no gargalo,
# 4 valores de p x 3 repeticoes x 200 s (~45 min; retoma de onde parou).
# Uso: sudo ./run_p5.sh 2>&1 | tee run_p5.log
# --loss e em PORCENTO: 0.02 % = 2e-4, 0.1 % = 1e-3, 0.5 % = 5e-3, 2 % = 2e-2.
set -e
RAIZ="$(cd "$(dirname "$0")" && pwd)"
cd "$RAIZ/ig_starter"
sysctl -w net.ipv4.tcp_no_metrics_save=1
REPS=${REPS:-3}

for par in "2e-4 0.02" "1e-3 0.1" "5e-3 0.5" "2e-2 2"; do
  set -- $par; p=$1; pct=$2
  for rep in $(seq 1 "$REPS"); do
    out="$RAIZ/dados/p5/reno-p$p/rep$rep"
    if [ -f "$out/metadata.json" ]; then echo "=== p=$p rep=$rep: ja existe, pulando"; continue; fi
    echo "=== reno p=$p rep=$rep ($(date +%H:%M:%S)) ==="
    mn -c > /dev/null 2>&1 || true
    mkdir -p "$out"
    vmstat -t 1 > "$out/vmstat.txt" & VM=$!
    python3 dumbbell.py --n 1 --cc reno --rtt-ms 100 --bw 50 --buffer 2000 \
      --loss "$pct" --duration 200 --qmon --out "$out"
    kill $VM 2>/dev/null || true
    python3 "$RAIZ/ci/check_run.py" "$out" --rtt-ms 100 --expect loss || echo "!!! check_run falhou em $out"
    awk '$1 ~ /^[0-9]+$/ && NF >= 17 {s+=$15; n++; if (n==1 || $15+0 < m+0) m=$15} END {if (n) printf "    CPU ociosa: media %.0f%%, minimo %d%%\n", s/n, m}' "$out/vmstat.txt"
  done
done
mn -c > /dev/null 2>&1 || true
[ -n "$SUDO_USER" ] && chown -R "$SUDO_USER": "$RAIZ/dados/p5"
echo "=== fim ($(date +%H:%M:%S))"
