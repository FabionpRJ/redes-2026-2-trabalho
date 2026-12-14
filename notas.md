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
