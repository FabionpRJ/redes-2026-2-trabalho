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

_A completar: um comando por gráfico._

## Licenças

* **Código** escrito neste repositório: MIT — ver [`LICENSE`](LICENSE).
* **Dados e figuras** (`dados/`, `figuras/`): CC BY 4.0 — ver [`LICENSE-DADOS.md`](LICENSE-DADOS.md).
* O material fornecido pela disciplina (`ig_starter/`, `enunciado/`, `ci/`) pertence
  aos seus autores e não é relicenciado aqui.
