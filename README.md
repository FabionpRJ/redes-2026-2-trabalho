# Trabalho de Redes — Bufferbloat e a geometria da informação do AIMD

**Autor:** Fabio Patão

Repositório do trabalho prático de Redes de Computadores (IC/UFRJ, 2026.2).

## Origem

Este repositório parte do material da disciplina em
<https://github.com/danielsadoc/trabalho-redes-ig>, no commit:

```
03413b9b3e96a29c9909867799f9796c2049c962  (25/11/2026)
Parte 2: caixa com erros comuns de semestres anteriores
```

O enunciado está em [`enunciado/`](enunciado/).

## Ambiente

| item | versão |
|---|---|
| sistema | Ubuntu 26.04.1 LTS |
| kernel (`uname -r`) | 7.0.0-30-generic |
| Python | 3.14.4 |
| iperf3 | 3.20 |

## Estrutura

| pasta | conteúdo |
|---|---|
| [`ig_starter/`](ig_starter/) | código fornecido (topologia haltere, monitor de cwnd, métricas, gráficos) |
| [`dados/p2/`](dados/p2/), [`dados/p4/`](dados/p4/), [`dados/p5/`](dados/p5/) | dados brutos das Partes 2, 4 e 5 (CSV + `metadata.json` por rodada) |
| [`figuras/`](figuras/) | gráficos gerados a partir de `dados/` |
| [`relatorio/`](relatorio/) | relatório em LaTeX/PDF |
| [`enunciado/`](enunciado/), [`ci/`](ci/) | material original da disciplina |

## Como reproduzir

Um comando por parte (precisa de `sudo`, por causa do Mininet) e um para regenerar
os gráficos a partir dos dados brutos (sem `sudo`, sem Mininet):

```bash
sudo ./run_p2.sh 2>&1 | tee run_p2.log   # Parte 2: q = 20 e 100, 3 repetições (~25 min)
sudo ./run_p4.sh 2>&1 | tee run_p4.log   # Parte 4: n = 2, Reno, B = 100, 5 repetições (~15 min)
sudo ./run_p5.sh 2>&1 | tee run_p5.log   # Parte 5: Reno, 4 valores de p, 3 repetições (~45 min)
./plot_all.sh                             # gráficos e tabelas
```

| saída | gerada por | a partir de |
|---|---|---|
| `figuras/p2-q20.png`, `figuras/p2-q100.png` (rep1) e `figuras/p2-q{20,100}-rep{1,2,3}.png` | `plot_all.sh` → `ig_starter/plot_cwnd.py` | `dados/p2/q{20,100}/rep{1,2,3}/` |
| `dados/p2/q*/rep*/rtt.txt` (RTT médio e desvio do ping) | `plot_all.sh` → `ig_starter/plot_cwnd.py` | idem |
| `dados/p2/resumo.md` (RTT, fila, vazão, pico/vale, IC 95%) | `plot_all.sh` → `analise_p2.py` | idem |
| `figuras/p4-cwnd-reno-n2-B100.png` (rep1) e `figuras/p4-cwnd-rep{1..5}.png` | `plot_all.sh` → `ig_starter/plot_cwnd.py` | `dados/p4/reno-n2-B100/rep{1..5}/` |
| `figuras/p4-decomp-reno-n2-B100.png` (rep1), `figuras/p4-decomp-rep*.png`, `figuras/p4-backoffs-rep*.png`, `dados/p4/reno-n2-B100/rep*/analise.json` | `plot_all.sh` → `ig_starter/p4_analise.py` | idem |
| `resultados_p4.txt` (4.3 e 4.4, sensibilidade) e `figuras/p4-eventos-rep1.png` | `plot_all.sh` → `ig_starter/p4_ciclos.py` | `dados/p4/reno-n2-B100/rep{1..5}/` |
| `figuras/p5-scaling.png`, `resultados_p5.txt` (ajuste, α̂ com IC 95%, 5.2) e `resultados_p5.csv` (por rodada) | `plot_all.sh` → `ig_starter/p5_analise.py` | `dados/p5/reno-p{2e-4,1e-3,5e-3,2e-2}/rep{1,2,3}/` |

Só a Parte 5: `cd ig_starter && python3 p5_analise.py ../dados/p5 --csv ../resultados_p5.csv -o ../figuras/p5-scaling.png | tee ../resultados_p5.txt`.

O `run_p2.sh` pula as rodadas que já têm `metadata.json`. Para refazer uma delas, apague a
pasta e rode o script de novo.

## Licenças

* **Código** escrito neste repositório: MIT — ver [`LICENSE`](LICENSE).
* **Dados e figuras** (`dados/`, `figuras/`): CC BY 4.0 — ver [`LICENSE-DADOS.md`](LICENSE-DADOS.md).
* O material fornecido pela disciplina (`ig_starter/`, `enunciado/`, `ci/`) pertence
  aos seus autores e não é relicenciado aqui.
