#!/usr/bin/env python3
"""Parte 4 (4.2 e validacao do detect_backoffs): U(t), I(t), D(t), identidade D = U + I.

    python3 p4_analise.py ../dados/p4/reno-n2-B100/rep1 -o ../figuras/p4-decomp-rep1.png \
        --val ../figuras/p4-backoffs-rep1.png

c = BDP + B em pacotes, com BDP = C * RTT / (1514 B * 8) a partir do metadata.json
(--c substitui). Usa x_r = cwnd_r e mu = 1 (RTTs iguais). A grade comeca quando o
ultimo fluxo comeca, para nao haver janela zero.
"""
import argparse
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ig_metrics import (aligned, decompose_series, detect_backoffs, inefficiency,  # noqa: E402
                        itakura_saito, load_run, optimum, unfairness)

QUADRO = 1514  # bytes de um segmento cheio no fio (MSS 1448 + cabecalhos)


def capacidade(meta):
    a = meta["args"]
    rtt = float(str(a["rtt_ms"]).split(",")[0])
    bdp = a["bw"] * 1e6 * rtt / 1e3 / (QUADRO * 8)
    return bdp, bdp + a["buffer"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta")
    ap.add_argument("--c", type=float, default=None)
    ap.add_argument("-o", default="p4-decomp.png")
    ap.add_argument("--val", default=None, help="grafico da cwnd com as reducoes detectadas")
    ap.add_argument("--json", default=None, help="grava o resumo em JSON")
    a = ap.parse_args()

    flows, meta = load_run(a.pasta)
    bdp, c = capacidade(meta)
    if a.c:
        c = a.c
    n = len(flows)
    mu = np.ones(n)

    t, X, nomes = aligned(flows, "cwnd_pkts", dt=0.01)
    t_ini = max(df["t_s"].min() for df in flows.values())
    t_fim = min(df["t_s"].max() for df in flows.values())
    ok = (t >= t_ini) & (t <= t_fim) & np.all(np.isfinite(X), axis=1) & np.all(X > 0, axis=1)
    t, X = t[ok], X[ok]
    s = decompose_series(X, mu, c)
    U, I, D = s["U"], s["I"], s["D"]
    err = np.abs(D - (U + I))

    # conferencia independente das formulas (vetorizada) contra o ig_metrics
    rho = X.sum(1) / c
    U2 = n * (np.log(X.mean(1)) - np.log(X).mean(1))
    I2 = n * (rho - np.log(rho) - 1)
    r = X / (c / n)
    D2 = (r - np.log(r) - 1).sum(1)
    dif_formulas = max(np.abs(U - U2).max(), np.abs(I - I2).max(), np.abs(D - D2).max())
    k = len(t) // 2
    assert np.isclose(unfairness(X[k], mu), U[k]) and np.isclose(inefficiency(X[k], mu, c), I[k]) \
        and np.isclose(itakura_saito(X[k], optimum(mu, c)), D[k])

    # reducoes de janela por fluxo
    bk = {}
    for nome, df in flows.items():
        red, to = detect_backoffs(df["t_s"], df["cwnd_pkts"], df["ssthresh_pkts"], srtt_ms=df["srtt_ms"])
        bk[nome] = (red, to)

    # soma das cwnd logo antes de cada reducao (depois que todos comecaram)
    def soma_antes(tr):
        j = np.searchsorted(t, tr) - 1
        return X[j].sum() if 0 <= j < len(t) else np.nan
    eventos = sorted(tt for red, _ in bk.values() for tt in red if t_ini + 1 < tt <= t_fim)
    somas = np.array([soma_antes(tt - 0.02) for tt in eventos])

    # sincronizacao grosseira: reducao de um fluxo com outra de outro fluxo a menos de 1 RTT medio
    rtt_med = np.nanmean(np.concatenate([df["srtt_ms"].to_numpy(float) for df in flows.values()])) / 1e3
    juntas = 0
    tot = 0
    for nome, (red, _) in bk.items():
        outros = np.concatenate([bk[o][0] for o in bk if o != nome]) if n > 1 else np.array([])
        for tt in red:
            if tt <= t_ini + 1:
                continue
            tot += 1
            juntas += bool(outros.size and np.min(np.abs(outros - tt)) < rtt_med)

    w_med = X.mean()
    piso = (2 * w_med) ** -2
    res = {
        "pasta": a.pasta, "n": n, "BDP": round(bdp, 2), "c": round(c, 2),
        "max_erro_identidade": float(err.max()), "dif_formulas_vs_ig_metrics": float(dif_formulas),
        "reducoes": {k_: int(len(v[0])) for k_, v in bk.items()},
        "timeouts": {k_: int(len(v[1])) for k_, v in bk.items()},
        "soma_cwnd_antes_perda_media": float(np.nanmean(somas)) if len(somas) else None,
        "soma_cwnd_antes_perda_dp": float(np.nanstd(somas, ddof=1)) if len(somas) > 1 else None,
        "frac_reducoes_com_outro_fluxo_em_1rtt": round(juntas / tot, 3) if tot else None,
        "rtt_medio_ms": round(rtt_med * 1e3, 1), "w_medio": round(float(w_med), 1),
        "piso_U": piso,
    }
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if a.json:
        json.dump(res, open(a.json, "w"), ensure_ascii=False, indent=1)

    # figura 4.2
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(9, 6.2))
    # U = 0 exatamente quando as cwnd (inteiras) sao iguais: fica fora da escala log
    Up = np.where(U > 1e-12, U, np.nan)
    ax1.semilogy(t, Up, lw=0.8, label=rf"$\mathcal{{U}}$ (injustiça; = 0 em {np.mean(U <= 1e-12):.0%} das amostras)")
    ax1.axhline(piso, color="0.5", ls="--", lw=0.8, label=rf"piso $(2\bar w)^{{-2}}\approx${piso:.0e}")
    ax1.axhline(1e-8, color="tab:red", ls=":", lw=0.8, label="limite numérico 1e-8")
    ax1.set_ylabel(r"$\mathcal{U}$ (escala log)")
    ax1.legend(fontsize=8, loc="upper right")
    ax1.grid(alpha=0.3, which="both")
    ax2.plot(t, I, lw=0.8, label=r"$\mathcal{I}$ (ineficiência)")
    ax2.plot(t, D, lw=0.8, alpha=0.7, label=r"$D_{IS}(x\|x^\star)=\mathcal{U}+\mathcal{I}$")
    ax2.set_ylabel("nats")
    ax2.set_xlabel("tempo (s)")
    ax2.legend(fontsize=8, loc="upper right")
    ax2.grid(alpha=0.3)
    aa = meta["args"]
    fig.suptitle(f"n={n}, {aa['cc']}, C={aa['bw']} Mb/s, B={aa['buffer']}, c=BDP+B={c:.0f} pacotes "
                 f"(max|D-(U+I)|={err.max():.1e})", fontsize=10)
    fig.tight_layout()
    fig.savefig(a.o, dpi=150)

    if a.val:
        fig, ax = plt.subplots(figsize=(10, 4))
        cores = plt.rcParams["axes.prop_cycle"].by_key()["color"]
        for j, (nome, df) in enumerate(flows.items()):
            ax.plot(df["t_s"], df["cwnd_pkts"], lw=0.8, color=cores[j], label=f"{nome} ({len(bk[nome][0])} reduções)")
            for tt in bk[nome][0]:
                ax.axvline(tt, color=cores[j], lw=0.5, alpha=0.6, ls="--")
            for tt in bk[nome][1]:
                ax.axvline(tt, color="k", lw=1.2)
        ax.set_xlabel("tempo (s)")
        ax.set_ylabel("cwnd (pacotes)")
        ax.set_title("cwnd e reduções detectadas (tracejado; timeouts em preto)", fontsize=10)
        ax.legend(fontsize=8, loc="upper right")
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(a.val, dpi=150)


if __name__ == "__main__":
    sys.exit(main())
