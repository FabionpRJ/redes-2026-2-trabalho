#!/usr/bin/env python3
"""Parte 5 (5.1 e 5.2): janela media x perda, ajuste log-log e alfa com IC 95%.

    python3 p5_analise.py ../dados/p5 --csv ../resultados_p5.csv -o ../figuras/p5-scaling.png

Le dados/p5/reno-p<p>/rep*/ (um fluxo por rodada). Para cada rodada, descarta t < 20 s e
calcula w_medio (media de cwnd_pkts, como pede o enunciado), as reducoes de janela e os
timeouts (detect_backoffs, o mesmo da Parte 4) e os RTTs uteis (duracao / srtt medio).

Ajuste principal: MQO de log10(w) contra log10(p) com as 12 rodadas como pontos (10 graus
de liberdade). alfa = -1/inclinacao, e o IC de alfa e a imagem do IC da inclinacao por
essa funcao (monotona enquanto o IC da inclinacao for todo negativo). Como conferencia:
o mesmo ajuste so com as 4 medias (2 g.l.).
"""
import argparse
import glob
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ig_metrics import detect_backoffs, load_run  # noqa: E402

DESCARTE_S = 20.0
RTTS_SIMULA = 2e5          # RTTs por ponto no simula_aimd.py (--rtts)
T_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
         8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179}

AZUL, LARANJA, CINZA, TEXTO = "#257de0", "#f47230", "#666666", "#191919"


def ajuste(x, y):
    """MQO y = a x + b. Devolve inclinacao, intercepto, semi-amplitude do IC 95% da
    inclinacao, erro-padrao do intercepto e R^2."""
    n = len(x)
    a, b = np.polyfit(x, y, 1)
    res = y - (a * x + b)
    s2 = (res ** 2).sum() / (n - 2)
    sxx = ((x - x.mean()) ** 2).sum()
    se_a = np.sqrt(s2 / sxx)
    se_b = np.sqrt(s2 * (1 / n + x.mean() ** 2 / sxx))
    r2 = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return a, b, T_975[n - 2] * se_a, se_b, r2


def alfa_ic(a, h):
    if a + h >= 0:
        return float("nan"), float("nan")
    return -1 / (a - h), -1 / (a + h)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raiz", help="pasta com reno-p*/rep*/")
    ap.add_argument("-o", default="p5-scaling.png")
    ap.add_argument("--csv", default=None, help="grava a tabela por rodada")
    a = ap.parse_args()

    linhas = []
    for pasta in sorted(glob.glob(os.path.join(a.raiz, "reno-p*", "rep*"))):
        if not os.path.exists(os.path.join(pasta, "metadata.json")):
            continue
        flows, meta = load_run(pasta)
        assert len(flows) == 1, pasta
        df = next(iter(flows.values()))
        p = meta["args"]["loss"] / 100
        p_nome = float(re.search(r"reno-p([0-9.e-]+)", pasta).group(1))
        assert np.isclose(p, p_nome), (pasta, p)
        red, to = detect_backoffs(df["t_s"], df["cwnd_pkts"], df["ssthresh_pkts"], srtt_ms=df["srtt_ms"])
        m = df["t_s"] >= DESCARTE_S
        dur = df["t_s"][m].max() - DESCARTE_S
        srtt = df["srtt_ms"][m].mean() / 1e3
        w = df["cwnd_pkts"][m].mean()
        tt = df["t_s"][m].to_numpy()
        w_tempo = np.average(df["cwnd_pkts"][m][:-1], weights=np.diff(tt))   # media ponderada no tempo
        linhas.append(dict(
            p=p, rep=os.path.basename(pasta), w_medio=w, w_medio_tempo=w_tempo,
            mathis=1.22 / np.sqrt(p),
            reducoes=int((red >= DESCARTE_S).sum()), timeouts=int((to >= DESCARTE_S).sum()),
            duracao_s=dur, srtt_ms=srtt * 1e3, rtts=dur / srtt,
        ))
    res = pd.DataFrame(linhas).sort_values(["p", "rep"]).reset_index(drop=True)
    res["w_sobre_mathis"] = res.w_medio / res.mathis
    res["c_const"] = res.w_medio * np.sqrt(res.p)          # constante C em w = C / sqrt(p)
    if a.csv:
        res.round(4).to_csv(a.csv, index=False)
    pd.set_option("display.width", 200)
    print(f"# Parte 5: por rodada (t >= {DESCARTE_S:.0f} s)\n")
    print(res.to_string(index=False, float_format=lambda v: f"{v:.4g}"))

    # ---- por ponto
    g = res.groupby("p").agg(w=("w_medio", "mean"), dp=("w_medio", "std"), k=("w_medio", "size"),
                             red=("reducoes", "mean"), to=("timeouts", "mean"), rtts=("rtts", "mean"),
                             mathis=("mathis", "first")).reset_index()
    g["ic"] = [T_975[k - 1] * s / np.sqrt(k) for s, k in zip(g.dp, g.k)]
    g["ic_rel"] = g.ic / g.w
    g["cv"] = g.dp / g.w
    g["cv_x_raiz_N"] = g.cv * np.sqrt(g.red)
    g["eventos_simula"] = RTTS_SIMULA * g.p * g.w                  # perdas ~ p * pacotes
    print("\n# Por ponto (media das repeticoes; IC 95% t com k-1 g.l.)\n")
    print(g.to_string(index=False, float_format=lambda v: f"{v:.4g}"))

    # ---- ajuste
    x, y = np.log10(res.p.to_numpy()), np.log10(res.w_medio.to_numpy())
    incl, inter, h, se_b, r2 = ajuste(x, y)
    alfa = -1 / incl
    lo, hi = alfa_ic(incl, h)
    C = 10 ** inter
    C_ic = (10 ** (inter - T_975[len(x) - 2] * se_b), 10 ** (inter + T_975[len(x) - 2] * se_b))
    C_fix = res.c_const.mean()
    C_fix_ic = T_975[len(res) - 1] * res.c_const.std() / np.sqrt(len(res))
    print(f"\n# Ajuste log10(w) = a log10(p) + b, {len(x)} rodadas como pontos ({len(x) - 2} g.l.)")
    print(f"inclinacao a = {incl:.4f} +- {h:.4f} (IC 95%)   R2 = {r2:.5f}")
    print(f"alfa = -1/a = {alfa:.3f}, IC 95% [{lo:.3f}, {hi:.3f}]   (Reno: 2)")
    print(f"constante 10^b = {C:.3f}, IC 95% [{C_ic[0]:.3f}, {C_ic[1]:.3f}]   (Mathis: 1,22)")
    print(f"constante com inclinacao fixa em -1/2 (media de w*sqrt(p)): {C_fix:.3f} +- {C_fix_ic:.3f}")

    xm, ym = np.log10(g.p.to_numpy()), np.log10(g.w.to_numpy())
    i2, b2, h2, _, r22 = ajuste(xm, ym)
    lo2, hi2 = alfa_ic(i2, h2)
    print(f"\n# Conferencia: ajuste so com as {len(xm)} medias ({len(xm) - 2} g.l.)")
    print(f"inclinacao = {i2:.4f} +- {h2:.4f}   R2 = {r22:.5f}   alfa = {-1 / i2:.3f}, IC 95% [{lo2:.3f}, {hi2:.3f}]")

    # sem o ponto de p mais alto (timeouts) e sem o mais baixo (poucos eventos)
    for nome, sel in (("sem p = 2e-2", res.p < 1e-2), ("sem p = 2e-4", res.p > 5e-4)):
        i3, _, h3, _, _ = ajuste(x[sel.to_numpy()], y[sel.to_numpy()])
        lo3, hi3 = alfa_ic(i3, h3)
        print(f"{nome}: inclinacao = {i3:.4f} +- {h3:.4f}, alfa = {-1 / i3:.3f} [{lo3:.3f}, {hi3:.3f}]")

    # alfa com a media ponderada no tempo, para mostrar que nao depende disso
    it, _, ht, _, _ = ajuste(x, np.log10(res.w_medio_tempo.to_numpy()))
    print(f"com w ponderada no tempo: inclinacao = {it:.4f} +- {ht:.4f}, alfa = {-1 / it:.3f}")

    # ---- 5.2: duracao equivalente
    rtt = res.srtt_ms.mean() / 1e3
    print(f"\n# 5.2: simula_aimd usa {RTTS_SIMULA:.0e} RTTs por ponto = {RTTS_SIMULA * rtt:.0f} s "
          f"= {RTTS_SIMULA * rtt / 3600:.1f} h com RTT de {rtt * 1e3:.1f} ms")
    print(f"cada rodada aqui: {res.rtts.mean():.0f} RTTs uteis ({res.duracao_s.mean():.0f} s), "
          f"{RTTS_SIMULA / res.rtts.mean():.0f}x menos")

    # ---- figura
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": CINZA, "axes.labelcolor": TEXTO,
                         "xtick.color": CINZA, "ytick.color": CINZA})
    fig, ax = plt.subplots(figsize=(7, 5))
    pp = np.logspace(np.log10(1e-4), np.log10(4e-2), 200)
    ax.plot(pp, 1.22 / np.sqrt(pp), "--", color=CINZA, lw=1.5, label=r"Mathis: $1{,}22/\sqrt{p}$ (inclinação $-1/2$)")
    ax.plot(pp, C * pp ** incl, "-", color=LARANJA, lw=2,
            label=rf"ajuste (12 rodadas): inclinação ${incl:.3f}\pm{h:.3f}$, $\hat\alpha={alfa:.2f}$ [{lo:.2f}, {hi:.2f}]")
    ax.scatter(res.p * 1.12, res.w_medio, s=16, color=AZUL, alpha=0.5, lw=0, zorder=3, label="rodadas individuais (deslocadas à direita)")
    ax.errorbar(g.p, g.w, yerr=g.ic, fmt="o", ms=7, color=AZUL, mec="white", mew=1.5, capsize=4,
                elinewidth=1.5, zorder=4, label="média ± IC 95% (t, 2 g.l.)")
    for _, r in g.iterrows():
        ax.annotate(f"{r.w:.1f}  ({r.red:.0f} eventos de perda)", (r.p, r.w), xytext=(12, 4), textcoords="offset points",
                    fontsize=8, color=TEXTO)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("probabilidade de perda $p$")
    ax.set_ylabel(r"janela média $\bar w$ (pacotes, $t \geq 20$ s)")
    ax.set_title(f"Reno, 1 fluxo, RTT 100 ms, C = 50 Mb/s, B = 2000 — R² = {r2:.4f}", fontsize=10, color=TEXTO)
    ax.grid(True, which="major", color="#e5e5e5", lw=0.8)
    ax.grid(True, which="minor", color="#f2f2f2", lw=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=8, frameon=False, loc="lower left")
    fig.tight_layout()
    fig.savefig(a.o, dpi=150)


if __name__ == "__main__":
    sys.exit(main())
