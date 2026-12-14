#!/usr/bin/env python3
"""Tabelas da Parte 2: RTT, fila, vazao e dente de serra de cada rodada, mais media e IC 95%.

    python3 analise_p2.py dados/p2            # procura q*/rep*/ e imprime markdown
    python3 analise_p2.py ig_starter/dados/p2/q100-teste

"Regime" = de T_INI s ate o fim do fluxo: descarta o slow start inicial, que leva a
cwnd muito acima de BDP + q e gera uma rajada de perdas.
"""
import glob
import json
import math
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ig_starter"))
from ig_metrics import load_run, throughput_mbps  # noqa: E402

T_INI = 10.0                     # s
T_STUDENT_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 9: 2.262}
PING_RE = re.compile(r"^\[(\d+\.\d+)\].*time=([\d.]+) ms")


def ping(run_dir, t0):
    rows = []
    for line in open(os.path.join(run_dir, "ping.txt")):
        m = PING_RE.match(line)
        if m:
            rows.append((float(m.group(1)) - t0, float(m.group(2))))
    return pd.DataFrame(rows, columns=["t_s", "rtt_ms"])


def dentes(df, t_fim):
    """Picos/vales da cwnd, um por reducao de janela.

    Nao da para usar so a mudanca de ssthresh: com um fluxo so, reducoes seguidas costumam
    dar o MESMO ssthresh (ex.: 47, 47), e a mudanca nao aparece. No Reno a cwnd so cai em
    perda; a queda e gradual (PRR, ~1 RTT), entao quedas separadas por menos de 1,5 srtt
    sao a mesma reducao. Pico = cwnd logo antes da reducao; vale = minimo ate a proxima.
    """
    t, c = df["t_s"].to_numpy(), df["cwnd_pkts"].to_numpy(float)
    srtt = df["srtt_ms"].to_numpy(float) / 1e3
    quedas = np.flatnonzero(np.diff(c) < 0) + 1
    ev, ultima = [], -np.inf
    for k in quedas:
        if t[k] - ultima > 1.5 * srtt[k]:
            ev.append(k)
        ultima = t[k]
    ev = [k for k in ev if t[k] >= T_INI]
    picos, vales = [], []
    for a, b in zip(ev, ev[1:]):
        picos.append(c[a - 1])
        vales.append(c[a:b].min())
    return picos, vales, np.diff(t[ev])


def analisa(run_dir):
    flows, meta = load_run(run_dir)
    df = flows["flow1"]
    t_fim = df["t_s"].max()
    a = meta["args"]
    r = {"rodada": os.path.relpath(run_dir, os.path.dirname(os.path.abspath(__file__))), "q": a["buffer"]}

    pg = ping(run_dir, meta["inicio_epoch"])
    r["rtt_media"], r["rtt_dp"] = pg.rtt_ms.mean(), pg.rtt_ms.std()          # igual ao plot_cwnd
    reg = pg[(pg.t_s >= T_INI) & (pg.t_s <= t_fim)]
    r["rtt_reg_media"], r["rtt_reg_dp"] = reg.rtt_ms.mean(), reg.rtt_ms.std()
    r["rtt_reg_min"], r["rtt_reg_max"] = reg.rtt_ms.min(), reg.rtt_ms.max()

    q = pd.read_csv(os.path.join(run_dir, "queue.csv"))
    qr = q[(q.t_s >= T_INI) & (q.t_s <= t_fim)]
    r["fila_media"], r["fila_min"], r["fila_max"] = qr.backlog_pkts.mean(), qr.backlog_pkts.min(), q.backlog_pkts.max()
    cheia = qr[qr.backlog_pkts > 0]
    tam = (cheia.backlog_bytes / cheia.backlog_pkts).mean()                  # bytes por pacote na fila
    r["ms_por_pkt"] = tam * 8 / (a["bw"] * 1e3)
    r["rtt_previsto"] = float(a["rtt_ms"]) + r["fila_media"] * r["ms_por_pkt"]
    r["descartes"] = int(q.dropped.max())

    r["vazao_reg"] = throughput_mbps(df, T_INI, t_fim)
    ip = json.load(open(os.path.join(run_dir, "iperf_flow1.json")))
    r["vazao_iperf"] = ip["end"]["sum_received"]["bits_per_second"] / 1e6
    picos, vales, per = dentes(df, t_fim)
    r["pico"] = float(np.mean(picos)) if picos else math.nan
    r["pico_faixa"] = f"{min(picos):.0f}-{max(picos):.0f}" if picos else "-"
    r["vale"] = float(np.mean(vales)) if picos else math.nan
    r["vale_faixa"] = f"{min(vales):.0f}-{max(vales):.0f}" if picos else "-"
    r["razao"] = float(np.mean([v / p for v, p in zip(vales, picos)])) if picos else math.nan
    r["periodo"] = float(np.mean(per)) if len(per) else math.nan
    r["n_dentes"] = len(picos)
    return r


def ic(vals):
    v = np.asarray(vals, float)
    if len(v) < 2:
        return v.mean(), math.nan
    return v.mean(), T_STUDENT_975[len(v) - 1] * v.std(ddof=1) / math.sqrt(len(v))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "dados/p2"
    dirs = sorted(glob.glob(os.path.join(base, "q*", "rep*"))) or [base]
    dirs = [d for d in dirs if os.path.exists(os.path.join(d, "metadata.json"))]
    rs = [analisa(d) for d in dirs]

    print(f"### Por rodada (regime: t >= {T_INI:g} s)\n")
    print("| rodada | RTT ping médio ± dp (ms) | RTT regime ± dp (ms) | RTT regime min–max | fila média (min–max) "
          "| 20 + fila·t_pkt (ms) | vazão (Mb/s) | pico cwnd (faixa) | vale | vale/pico | dente (s) | nº dentes | descartes |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rs:
        print(f"| {r['rodada']} | {r['rtt_media']:.1f} ± {r['rtt_dp']:.1f} | {r['rtt_reg_media']:.1f} ± {r['rtt_reg_dp']:.1f} "
              f"| {r['rtt_reg_min']:.0f}–{r['rtt_reg_max']:.0f} | {r['fila_media']:.1f} ({r['fila_min']}–{r['fila_max']}) "
              f"| {r['rtt_previsto']:.1f} (t_pkt={r['ms_por_pkt']:.2f}) | {r['vazao_reg']:.3f} (iperf {r['vazao_iperf']:.3f}) "
              f"| {r['pico']:.1f} ({r['pico_faixa']}) | {r['vale']:.1f} ({r['vale_faixa']}) | {r['razao']:.3f} | {r['periodo']:.1f} | {r['n_dentes']} "
              f"| {r['descartes']} |")

    qs = sorted({r["q"] for r in rs})
    print("\n### Média das repetições, IC 95% (t de Student, n−1 graus de liberdade)\n")
    print("| q | n | RTT ping médio (ms) | RTT regime (ms) | fila média | vazão (Mb/s) | pico cwnd | vale/pico | dente (s) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for qv in qs:
        g = [r for r in rs if r["q"] == qv]
        cel = []
        for k, f in [("rtt_media", 1), ("rtt_reg_media", 1), ("fila_media", 1), ("vazao_reg", 3),
                     ("pico", 1), ("razao", 3), ("periodo", 1)]:
            m, h = ic([r[k] for r in g])
            cel.append(f"{m:.{f}f}" + ("" if math.isnan(h) else f" ± {h:.{f}f}"))
        print(f"| {qv} | {len(g)} | " + " | ".join(cel) + " |")


if __name__ == "__main__":
    main()
