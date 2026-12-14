#!/usr/bin/env python3
"""Partes 4.3 e 4.4: U antes e depois de cada evento de perda e razao U_{k+1}/U_k por ciclo.

    python3 p4_ciclos.py ../dados/p4/reno-n2-B100/rep*                 # resultado principal
    python3 p4_ciclos.py --delta 0.4 --depois 0.15 ../dados/p4/reno-n2-B100/rep*
    python3 p4_ciclos.py --fig ../figuras/p4-eventos-rep1.png ../dados/p4/reno-n2-B100/rep1

Evento = reducoes de QUALQUER fluxo a menos de --delta s uma da outra; m = numero de fluxos
distintos atingidos. U_antes: --antes s antes da primeira reducao. U_depois: --depois s
depois da ultima (fim do PRR). U_depois_ss: o mesmo, mas usando o ssthresh novo como janela
dos fluxos que cortaram e a cwnd de antes para os outros (nao depende do fim do PRR).

Ciclo k: do evento k ao evento k+1; razao = U_antes[k+1] / U_antes[k].
  * regra "plano": todos os eventos consecutivos ate U_antes cair abaixo de 10x o piso;
  * regra "sincronizada" (a da teoria): so ciclos que COMECAM num evento com m = n, com
    U_antes[k] e U_antes[k+1] acima de 10x o piso. A previsao beta^2 so vale para estes.
Piso de ruido (enunciado): (2 w)^-2, w = cwnd media antes das perdas (n = 2).
Media por repeticao: geometrica (sao razoes; a aritmetica e puxada por um ciclo isolado
com razao alta). Entre repeticoes: media das medias geometricas com IC 95% (t de Student).
"""
import argparse
import os

import numpy as np

from ig_metrics import aligned, detect_backoffs, load_run, unfairness

T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}
BETA2 = 0.25


def eventos_da_rodada(pasta, delta, antes, depois):
    flows, meta = load_run(pasta)
    nomes = list(flows)
    n = len(nomes)
    t, X, _ = aligned(flows, "cwnd_pkts", dt=0.01)
    _, S, _ = aligned(flows, "ssthresh_pkts", dt=0.01)

    red = []          # (t, fluxo j)
    n_to = 0
    primeira = []
    for j, nome in enumerate(nomes):
        df = flows[nome]
        r, to = detect_backoffs(df["t_s"], df["cwnd_pkts"], df["ssthresh_pkts"], srtt_ms=df["srtt_ms"])
        n_to += len(to)
        primeira.append(r.min() if len(r) else np.inf)
        to_set = set(np.round(to, 4))
        red += [(tt, j) for tt in r if round(tt, 4) not in to_set]
    t_fim_ss = max(primeira)          # todos ja sairam do slow start
    red.sort()

    # agrupa em eventos
    ev = []
    for tt, j in red:
        if ev and tt - ev[-1]["t_fim"] < delta:
            ev[-1]["t_fim"] = tt
            ev[-1]["fluxos"].add(j)
        else:
            ev.append({"t_ini": tt, "t_fim": tt, "fluxos": {j}})
    ev = [e for e in ev if e["t_ini"] > t_fim_ss + 1e-9]

    def idx(tq):
        return int(np.clip(np.searchsorted(t, tq) - 1, 0, len(t) - 1))

    mu = np.ones(n)
    for e in ev:
        e["m"] = len(e["fluxos"])
        xa = X[idx(e["t_ini"] - antes)]
        xd = X[idx(e["t_fim"] + depois)]
        xs = xa.copy()
        sd = S[idx(e["t_fim"] + depois)]
        for j in e["fluxos"]:
            xs[j] = sd[j]
        e["U_antes"] = unfairness(xa, mu)
        e["U_depois"] = unfairness(xd, mu)
        e["U_depois_ss"] = unfairness(xs, mu)
        e["soma_antes"] = float(xa.sum())
    return ev, n_to, n, meta, (t, X)


def razoes(ev, piso, n, regra):
    ua = np.array([e["U_antes"] for e in ev])
    r = []
    if regra == "plano":
        for k in range(len(ev) - 1):
            if ua[k] < piso or ua[k + 1] < piso:
                break
            r.append(ua[k + 1] / ua[k])
    else:
        for k in range(len(ev) - 1):
            if ev[k]["m"] == n and ua[k] >= piso and ua[k + 1] >= piso:
                r.append(ua[k + 1] / ua[k])
    return np.array(r)


def gmean(v):
    return float(np.exp(np.mean(np.log(v)))) if len(v) else np.nan


def ic(v):
    v = np.asarray([x for x in v if np.isfinite(x)])
    if len(v) < 2:
        return (v.mean() if len(v) else np.nan), np.nan, len(v)
    return v.mean(), T975[len(v) - 1] * v.std(ddof=1) / np.sqrt(len(v)), len(v)


def figura(path, ev, tX, meta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t, X = tX
    fig, (a1, a2) = plt.subplots(2, 1, sharex=True, figsize=(10, 6))
    for j in range(X.shape[1]):
        a1.plot(t, X[:, j], lw=0.8, label=f"flow{j + 1}")
    for e in ev:
        a1.axvspan(e["t_ini"], e["t_fim"] + 0.05, color="tab:red" if e["m"] == 2 else "0.6",
                   alpha=0.5 if e["m"] == 2 else 0.35, lw=0)
    a1.set_ylabel("cwnd (pacotes)")
    a1.set_title("eventos: vermelho = m=2 (os dois fluxos), cinza = m=1", fontsize=10)
    a1.legend(fontsize=8, loc="upper right")
    a1.grid(alpha=0.3)
    ta = [e["t_ini"] for e in ev]
    a2.semilogy(ta, [e["U_antes"] for e in ev], "k.-", lw=0.6, label="U antes do evento")
    for e in ev:
        a2.plot([e["t_ini"], e["t_fim"] + 0.25], [e["U_antes"], max(e["U_depois"], 1e-7)],
                color="tab:red" if e["m"] == 2 else "0.5", lw=1.2)
    a2.set_ylabel("U")
    a2.set_xlabel("tempo (s)")
    a2.legend(fontsize=8)
    a2.grid(alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pastas", nargs="+")
    ap.add_argument("--delta", type=float, default=0.2)
    ap.add_argument("--antes", type=float, default=0.02)
    ap.add_argument("--depois", type=float, default=0.25)
    ap.add_argument("--piso-fator", type=float, default=10.0)
    ap.add_argument("--fig", default=None, help="figura de validacao (so da primeira pasta)")
    ap.add_argument("--curto", action="store_true", help="so a linha-resumo (para sensibilidade)")
    a = ap.parse_args()

    print(f"# delta={a.delta} s, antes={a.antes} s, depois={a.depois} s, piso = {a.piso_fator:g} x (2w)^-2")
    tot = {"m1": [], "m2": [], "m1ss": [], "m2ss": []}
    g_plano, g_sinc, todas_sinc, fr_m2, somas = [], [], [], [], []
    for p in a.pastas:
        ev, nto, n, meta, tX = eventos_da_rodada(p, a.delta, a.antes, a.depois)
        if a.fig and p == a.pastas[0]:
            figura(a.fig, ev, tX, meta)
        soma = np.array([e["soma_antes"] for e in ev])
        w = soma.mean() / n
        piso = a.piso_fator * (2 * w) ** -2
        rp, rs = razoes(ev, piso, n, "plano"), razoes(ev, piso, n, "sinc")
        g_plano.append(gmean(rp))
        g_sinc.append(gmean(rs))
        todas_sinc += list(rs)
        m2 = np.mean([e["m"] == n for e in ev])
        fr_m2.append(m2)
        somas.append(soma.mean())
        var = {}
        for mm in (1, 2):
            g = [e for e in ev if e["m"] == mm and e["U_antes"] > 0]
            vr = [abs(e["U_depois"] / e["U_antes"] - 1) for e in g]
            vs = [abs(e["U_depois_ss"] / e["U_antes"] - 1) for e in g]
            tot[f"m{mm}"] += vr
            tot[f"m{mm}ss"] += vs
            var[mm] = (len(g), np.median(vr) if vr else np.nan, np.median(vs) if vs else np.nan)
        if a.curto:
            continue
        print(f"\n== {os.path.relpath(p)}")
        print(f"eventos: {len(ev)} | m=2: {m2:.0%} | timeouts: {nto} | "
              f"soma das cwnd antes: {soma.mean():.1f} ± {soma.std(ddof=1):.1f} | w = {w:.1f} | piso usado = {piso:.1e}")
        for mm in (1, 2):
            k, vr, vs = var[mm]
            print(f"  m={mm}: {k:2d} eventos | |U_depois/U_antes - 1| mediana = {vr:.1%} (cwnd após PRR), {vs:.1%} (ssthresh)")
        print(f"  regra 'plano'      : {len(rp)} ciclos, razões {np.round(rp, 3).tolist()} -> média geom. {g_plano[-1]:.3f}")
        print(f"  regra 'sincronizada': {len(rs)} ciclos, razões {np.round(rs, 3).tolist()} -> média geom. {g_sinc[-1]:.3f}")

    print("\n== Resumo")
    m, h, k = ic(fr_m2)
    print(f"fração de eventos com m=2: {m:.2f} ± {h:.2f} (IC 95%, {k} rep.)")
    m, h, k = ic(somas)
    print(f"soma das cwnd antes das perdas: {m:.1f} ± {h:.1f} (c = BDP + B = 133)")
    for lab, key in (("m=1", "m1"), ("m=2", "m2")):
        print(f"|ΔU|/U mediana, {lab}: {np.median(tot[key]):.1%} (cwnd após PRR) | {np.median(tot[key + 'ss']):.1%} (ssthresh) | {len(tot[key])} eventos")
    for lab, g in (("plano", g_plano), ("sincronizada", g_sinc)):
        m, h, k = ic(g)
        cont = "sim" if np.isfinite(h) and m - h <= BETA2 <= m + h else "não"
        print(f"razão por ciclo, regra {lab}: {m:.3f} ± {h:.3f} (IC 95%, {k} rep.) | contém β²=0,25? {cont}")
    if todas_sinc:
        print(f"  (regra sincronizada, todos os {len(todas_sinc)} ciclos juntos: média geom. {gmean(todas_sinc):.3f}, "
              f"mediana {np.median(todas_sinc):.3f})")


if __name__ == "__main__":
    main()
