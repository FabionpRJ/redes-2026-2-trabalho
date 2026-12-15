# Notas de laboratório

## 2026-12-13 — primeira rodada da Parte 2 (teste)

Comando (em `ig_starter/`):

```bash
sudo python3 dumbbell.py --n 1 --cc reno --rtt-ms 20 --bw 1.5 --buffer 100 \
  --duration 200 --qmon --ping --out dados/p2/q100-teste
python3 plot_cwnd.py dados/p2/q100-teste -o p2-q100-teste.png
```

Os dados de teste ficam em `ig_starter/dados/p2/q100-teste/` e não estão no git.
`ci/check_run.py` passou: 19 829 amostras, 7 reduções de janela, iperf3 1,42 Mb/s,
116 retransmissões, 124 descartes na fila.

### Conferência com os valores esperados

| item | esperado | medido | ok? |
|---|---|---|---|
| RTT do ping | 20 a ~820 ms | 20,1 a 841 ms (no regime: ~390 a ~775 ms) | sim |
| máximo da fila | ≈ 100 pkts | 100 (média 75,4) | sim |
| pico da cwnd | ≈ 102 pkts | 95 a 97 | quase (ver abaixo) |
| vale / pico | ≈ 0,5 | 0,49 a 0,50 (vales 47-48) | sim |
| duração do dente | ≈ 30 s | 27,9 a 30,4 s (média ≈ 29 s) | sim |

* **Pico de 96 e não 102:** os pings (h1 → r, 10 Hz) passam pelo mesmo gargalo.
  Com a fila cheia, o RTT fica em ~0,8 s, então há ~8 pacotes ICMP na fila
  competindo pelas 100 vagas: 100 + 2,5 − 8 ≈ 95. Conferir com uma rodada sem `--ping`.
* **Início:** o slow start leva a cwnd a 197, a fila transborda e há uma rajada
  de perdas; o regime começa por volta de t ≈ 5 s. Cortar esse trecho nas métricas.
* **RTT máximo de 841 ms** só no transitório do slow start. Por pacote: 1514 B a
  1,5 Mb/s ≈ 8,1 ms, então a fila cheia dá 20 + 807 ≈ 827 ms.
* **CPU:** a máquina tem 2 núcleos e o `loadavg` no fim da rodada era 1,67.
  O `top` não foi acompanhado durante a rodada. **Conferir isso na próxima.**

### Comandos `tc` (do `metadata.json`, para a pergunta 2.1)

```
tc qdisc add dev s1-eth2 root handle 1: htb default 10
tc class add dev s1-eth2 parent 1: classid 1:10 htb rate 1.5mbit     # gargalo de 1,5 Mb/s
tc qdisc add dev s1-eth2 parent 1:10 handle 20: pfifo limit 100      # buffer drop-tail de 100 pkts
[h1] tc qdisc add dev h1-eth0 root netem delay 20.0ms limit 100000   # atraso de propagação no emissor
```

O gargalo é a saída `s1-eth2` do switch (`ovsbr`). O atraso fica todo no emissor,
com `netem`, e tem um limite grande para que o netem nunca descarte nada.

### Próximo passo

`ig_starter/run_p2.sh` (rascunho): q = 20 e q = 100, 3 repetições cada, com saída
em `dados/p2/q{20,100}/rep{1,2,3}` na raiz do repositório (pasta versionada).
O script roda `check_run.py` depois de cada rodada.

## 2026-12-13 — Parte 3 conferida com o `ig_metrics.py`

```
x* [5. 5.]
(8, 2) rho=1.0000 U=0.4463 I=0.0000 D=0.4463 termos=[0.13   0.3163] U+I=0.4463
(4, 1) rho=0.5000 U=0.4463 I=0.3863 D=0.8326 termos=[0.0231 0.8094] U+I=0.8326
lambda 0.5 0.44628710262841964
lambda 2 0.4462871026284203
lambda 7.3 0.4462871026284203
u=0.2 U=0.04082 u2=0.04000 u2+u4/2=0.040800 U/u2=1.0205
u=0.1 U=0.01005 u2=0.01000 u2+u4/2=0.010050 U/u2=1.0050
u=0.05 U=0.00250 u2=0.00250 u2+u4/2=0.002503 U/u2=1.0013
```

Bate com a tabela do plano e com o enunciado.

## 2026-12-13 — reorganização da Parte 2

* `run_p2.sh` foi para a **raiz** do repositório (o enunciado pede `sudo ./run_p2.sh`) e
  grava em `dados/p2/` da raiz, não em `ig_starter/dados/`, que o `.gitignore` ignora.
  Ele também liga `tcp_no_metrics_save`, roda o `check_run.py` em cada rodada e devolve
  a posse dos arquivos ao usuário no fim.
* `plot_all.sh` (nome pedido no enunciado) gera os 6 gráficos, os `rtt.txt` e o
  `dados/p2/resumo.md`, que vem do `analise_p2.py`.
* Na rodada de teste, o `analise_p2.py` confirma a relação RTT × fila:
  20 + 76,6 × 7,51 ms = 595 ms previstos, contra 600,7 ms medidos.
  Os 7,51 ms por pacote, e não 8,07 ms, vêm dos pacotes ICMP (98 B) misturados na fila.
  Isso reforça a explicação do pico de 96.

## 2026-12-13 — teste da Parte 4 (n = 2, Reno, RTT 40 ms, C = 10 Mb/s, B = 100)

Dados em `ig_starter/dados/p4/teste/` (fora do git). Rodado **sem `--qmon`**.

* Os dois fluxos aparecem. O flow2 começa em t = 15,36 s.
* Houve 31 e 28 mudanças de ssthresh, e 34 e 31 reduções detectadas pela queda da cwnd
  (agrupadas por 1,5 srtt). De novo há ssthresh repetido em reduções seguidas (4 e 3 casos),
  então o `detect_backoffs` não pode usar só a mudança de ssthresh. Na perda, a cwnd cai
  ao longo de ~1 RTT (75 → 61 → 39 → 37 em ~0,25 s, PRR) e o ssthresh muda logo na
  primeira amostra da queda.
* BDP = 10 Mb/s × 40 ms / 1514 B ≈ 33 pkts, então c = BDP + B ≈ 133.
* **Vazão suspeita:** a soma dos dois fluxos de 20 a 160 s foi 8,05 Mb/s (4,02 + 4,03),
  contra um teto de payload de 9,56 Mb/s. Com o flow1 sozinho (2 a 15 s) deu 8,84.
  Em teoria a fila não esvazia (a soma das cwnd no vale fica em ~55 ou mais, acima do BDP
  de 33), então era para dar ~9,5. Hipótese: CPU da VM (2 núcleos, loadavg 1,73).
  **Antes da Parte 4: rodar de novo com `--qmon` e `mpstat 1` ou `top` aberto.**

## 2026-12-13 (noite) — preparação da Parte 4

* `detect_backoffs` foi implementado em `ig_metrics.py`. Usa a mudança de ssthresh **ou** a
  queda da cwnd, agrupadas por 1,5 srtt (passe `srtt_ms`; sem ele, recuperações longas
  como as de q = 100 se partem em duas). O plano sugeria usar só o ssthresh, mas isso
  perde reduções que repetem o valor.
  Validação com dados que já conhecemos:
  - P2, q = 20, rep1: 113 reduções depois de 10 s (só pelo ssthresh seriam 12);
  - P2, q = 100, rep2: 6 reduções depois de 10 s;
  - P4, teste: 34 e 31 reduções, sem timeouts. No gráfico de validação, toda queda tem
    uma linha, e não há linhas em trechos sem queda.
* `p4_analise.py`, no teste: max |D − (U + I)| = 2,0e-15. As fórmulas vetorizadas
  coincidem com as do `ig_metrics` (diferença 0). A soma das cwnd antes das perdas foi
  123,8 ± 7,0, contra c = 133. U = 0 exatamente em 6% das amostras (cwnd iguais).
  60% das reduções têm uma do outro fluxo a menos de 1 RTT.
  U não fica no piso: cada perda isolada de um só fluxo joga U de volta para ~0,1.
* A VM tem 3,3 GB de RAM e 2 núcleos. Às 22h30 havia 2 GB em swap e swap ativo, com o
  Firefox ocupando ~1,5 GB. **Fechar o Firefox antes das rodadas.** Os scripts
  `run_p4.sh` e `run_p5.sh` gravam `vmstat.txt` por rodada e imprimem a CPU ociosa.

## 2026-12-13 (22h32–22h47) — Parte 4, 5 repetições (reno, n = 2, B = 100)

Firefox fechado: o swap caiu de 2,0 para 0,9 GB, mas ainda há algum swap in/out no início
de cada rodada. Todas as rodadas passaram no `check_run.py`. Nenhuma foi descartada.

| rep | max \|D−(U+I)\| | reduções f1/f2 | timeouts | Σcwnd antes da perda | frac. sincronizadas (<1 RTT) | fila mín. (20–160 s) | vazão Σ (20–160 s) | CPU ociosa (média / mín.) |
|---|---|---|---|---|---|---|---|---|
| 1 | 2,0e-15 | 32 / 31 | 0 | 124,4 ± 7,1 | 0,52 | 28 | 8,16 Mb/s | 34 % / 0 % |
| 2 | 2,2e-15 | 33 / 31 | 0 | 123,8 ± 10,7 | 0,47 | 29 | 8,43 Mb/s | 42 % / 5 % |
| 3 | 2,0e-15 | 37 / 27 | 0 | 124,7 ± 7,6 | 0,47 | 25 | 8,24 Mb/s | 36 % / 1 % |
| 4 | 2,2e-15 | 33 / 30 | 0 | 124,9 ± 7,8 | 0,55 | 26 | 8,37 Mb/s | 43 % / 7 % |
| 5 | 2,0e-15 | 34 / 29 | 0 | 125,4 ± 9,4 | 0,54 | 28 | 8,39 Mb/s | 40 % / 1 % |

* **Identidade D = U + I:** confere com erro ≤ 2,2e-15 em todas as repetições.
* **Perdas:** a maioria **não** é sincronizada. Só ~50 % das reduções têm uma do outro
  fluxo a menos de 1 RTT. É isso que mantém U em 1e-2–1e-1 em vez de cair até o piso:
  U chega a ~1e-4 em sequências de perdas juntas e volta a ~0,1 a cada perda isolada.
* **Gargalo entrega menos que C = 10 Mb/s:** a fila **nunca** esvaziou (mínimo de 25 a
  29 pacotes), mas a vazão somada foi 8,2–8,4 Mb/s de payload, contra 9,56 possíveis.
  O próprio pfifo registra ~8,7 Mb/s em média ("Sent ... bytes" no metadata). Então
  não é o TCP deixando o enlace ocioso: é o HTB/VM que não drena a 10 Mb/s. Houve
  45 % de tempo de sistema, 2 núcleos e CPU ociosa chegando a 0–7 % em alguns segundos.
  Na Parte 2 (1,5 Mb/s) a vazão bateu exatamente com C.
  - C efetivo ≈ 8,7 Mb/s no fio, o que dá BDP_ef ≈ 29 e c_ef ≈ 129. A Σcwnd medida antes
    das perdas (≈ 124,7) fica 3 % abaixo de c_ef e 6 % abaixo de c = 133.
  - **U não depende de c** (invariância por escala), então 4.3 e 4.4 **não** são afetadas.
    Só I e D mudam com c. Amanhã: reportar I com c = 133 e comentar c_ef (ou rodar com
    `--c 129` para comparar).

## 2026-12-13 — Parte 4, perguntas 4.3 e 4.4 (`p4_ciclos.py`, saída em `resultados_p4.txt`)

* 41% dos eventos são m = 2 (0,41 ± 0,02). Com Δ = 0,1 s cai para 0,27, porque Δ fica
  abaixo do RTT (~145 ms) e separa reduções do mesmo transbordamento. Usar Δ = 0,2.
* |ΔU|/U mediano: m = 2 → 5,4% (método ssthresh) ou 9,3% (cwnd após PRR); m = 1 → ~450%.
  Em m = 1, cortar o fluxo menor multiplica U por ~14 (mediana); cortar o maior mal o muda.
* **Razão por ciclo (só ciclos que começam com m = 2): 0,253 ± 0,009 (IC 95%, 5 rep.),
  55 ciclos.** Bate com β² = 0,25. Fica estável em 0,244–0,265 em toda a sensibilidade.
* A regra do plano (todos os eventos seguidos até o piso) dá 0,70 ± 0,72, com 0 a 24
  ciclos por repetição, porque mistura ciclos m = 1 (razões de 0,01 a 85). Isso é
  argumento para o relatório, não erro.
* Para os slides de sexta ("o que ainda não deu certo"):
  - o gargalo entrega ~8,7 Mb/s em vez de 10 (VM);
  - a Σcwnd antes da perda é 127, contra c = 133.

## 2026-12-13 (22h58–23h40) — Parte 5, 12 rodadas (reno, RTT 100 ms, C = 50 Mb/s, B = 2000)

A perda fica na saída do switch: `netem loss X% limit 2000` em `s1-eth2`, abaixo do HTB.
O emissor tem só o netem de atraso. Todas as rodadas passaram no `check_run.py --expect loss`.
CPU ociosa média de 66–74%.

Conferência rápida (t ≥ 20 s, como pede o enunciado):

| p | w̄ (rep1 / rep2 / rep3) | Mathis 1,22/√p | descartes medidos vs p·pacotes | reduções por rep. | timeouts |
|---|---|---|---|---|---|
| 2e-4 | 96,8 / 81,6 / 82,7 | 86,3 | 30/34, 35/29, 37/29 | 31–35 | 0 |
| 1e-3 | 38,1 / 39,1 / 40,9 | 38,6 | 76/68, 75/69, 72/73 | 67–71 | 0 |
| 5e-3 | 17,4 / 19,4 / 18,7 | 17,3 | 153/153, 139/169, 141/164 | 122–134 | 0 |
| 2e-2 | 8,5 / 8,4 / 8,0 | 8,6 | 278/288, 289/284, 287/272 | 219–228 | 12–24 |

* **As perdas depois de 20 s são as aleatórias:** os descartes batem com p × pacotes
  enviados, e a fila média é < 1 pacote. O log mostra ~2400 descartes com p = 2e-4
  porque o slow start inicial levou a cwnd a ~4700 (BDP 413 + B 2000) e transbordou o
  buffer. Isso fica todo nos primeiros 20 s, que o enunciado manda descartar.
* w̄ fica a ±12% de Mathis em todos os pontos.
* **p = 2e-4 tem só ~30 eventos de perda por rodada:** a rep1 dá 96,8, 12% acima de Mathis,
  porque teve menos perdas por acaso. Esse é o exemplo para a 5.2 (duração × precisão).
* **p = 2e-2:** de 12 a 24 timeouts por rodada (cwnd ~8, pouca chance de fast retransmit).
  Discutir na 5.1: fica fora do regime de Mathis puro?

## 2026-12-15 — Parte 5, perguntas 5.1 e 5.2 (`p5_analise.py`, saída em `resultados_p5.txt`)

* **inclinação −0,504 ± 0,025 (IC 95%, 12 rodadas como pontos, 10 g.l.), R² = 0,995 →
  α̂ = 1,98 [1,89; 2,09].** Contém 2. Só com as 4 médias: [1,76; 2,27].
* Constante: 1,24 ± 0,05 com inclinação fixa em −1/2, contra 1,22 de Mathis. Não saiu
  diferente porque o Linux conta segmentos confirmados no aumento aditivo (ACK atrasado
  não importa).
* p = 2e-2: −3,6% de Mathis, ~19 timeouts por rodada. Sem esse ponto, α̂ = 2,08 [1,93; 2,26].
  p = 2e-4: maior barra (±24%), só ~32 eventos de perda. Nenhuma rodada descartada.
* 5.2: 2e5 RTTs ≈ 5,8 h por ponto, 115× as nossas rodadas. σ_rel ≈ 0,5/√N nos dados.
* `plot_all.sh` agora cobre as Partes 2, 4 e 5 e roda em ~40 s. As figuras antigas saíram
  idênticas byte a byte.
* Duas "somas antes da perda" na Parte 4: 127,2 (`p4_ciclos.py`, a do relatório) e ~124,7
  (`p4_analise.py`, por redução). São definições diferentes; deixar claro nos slides qual é qual.

**Slides de sexta:** p5-scaling.png + α̂ [IC] é um slide só, se couber (a Parte 5 é
opcional nos slides). Ainda não deu certo/pendente: C efetivo ~8,7 Mb/s na Parte 4 (VM).

## 2026-12-15 — preparação dos slides (plano de quinta)

* Clone novo + `./plot_all.sh`: tudo igual byte a byte, `git status` limpo no clone. Antes do
  ajuste, `rtt.txt` e `analise.json` gravavam o caminho absoluto da pasta e sujavam o clone:
  o `plot_all.sh` agora usa caminhos relativos.
* Slides (12, privados no claude.ai): o slide 6 usa `p4-backoffs-rep1.png`, que marca as
  reduções detectadas, em vez de `p4-cwnd-reno-n2-B100.png`. As respostas às perguntas
  prováveis estão nas notas do orador do último slide.
* Revisão "erros comuns": RTT de 69–214 ms com q = 20 (o 214 é isolado, na rep2, e está no
  slide 11) e de 317–800 ms com q = 100; vazão ≤ C nas Partes 2 e 4; q = 20 é o buffer
  pequeno, com máximo da fila = q; toda comparação traz IC entre repetições.
* A pergunta "constante de Mathis ≠ 1,22?" saiu da lista: deu 1,24 ± 0,05.
