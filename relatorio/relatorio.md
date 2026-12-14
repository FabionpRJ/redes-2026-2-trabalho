# Bufferbloat e a geometria da informação do AIMD — relatório

**Autor:** Fabio Patão
**Código e dados:** <https://github.com/FabionpRJ/redes-2026-2-trabalho>

> **Rascunho.** Os trechos marcados com ‹PREENCHER› dependem das 6 rodadas finais da
> Parte 2 (`sudo ./run_p2.sh`). Os números marcados com *(teste)* vêm da rodada de teste
> com q = 100 e devem ser substituídos pelos das repetições.

## Como reproduzir

```bash
sudo ./run_p2.sh 2>&1 | tee run_p2.log    # Parte 2: 6 rodadas, ~25 min
./plot_all.sh                              # gráficos e tabelas, sem Mininet
```

---

## Parte 2 — Bufferbloat e o dente de serra do Reno

Configuração: um fluxo Reno de h1 para r, gargalo com C = 1,5 Mb/s, RTT de propagação de
20 ms, buffer drop-tail de q = 20 e q = 100 pacotes, 200 s por rodada e 3 repetições
de cada. As métricas "de regime" descartam os primeiros 10 s, que são o slow start inicial:
nele a cwnd chega a ~2·(BDP + q) e há uma rajada de perdas.

![q = 20](../figuras/p2-q20.png)
![q = 100](../figuras/p2-q100.png)

### Tabela de RTT (ping a 10 Hz, h1 → r)

‹PREENCHER com `dados/p2/resumo.md`, gerado pelo `./plot_all.sh`›

| q | rep | RTT médio ± dp (ms) |
|---|---|---|
| 20 | 1 | ‹ › |
| 20 | 2 | ‹ › |
| 20 | 3 | ‹ › |
| 100 | 1 | ‹ › |
| 100 | 2 | ‹ › |
| 100 | 3 | ‹ › |

| q | RTT médio, IC 95% (ms) | vazão, IC 95% (Mb/s) |
|---|---|---|
| 20 | ‹ › | ‹ › |
| 100 | ‹ › | ‹ › |

O IC de 95% é média ± t₀,₉₇₅;₂ · s/√3, com t₀,₉₇₅;₂ = 4,303 e s o desvio padrão
entre as médias das 3 repetições.

### 2.1 Onde ficam o buffer e o atraso

A topologia (`class Dumbbell` no `dumbbell.py`) é h1 — s1 — s2 — r, e o gargalo é o enlace
s1 → s2. Os comandos `tc` gravados no `metadata.json` são:

```
tc qdisc add dev s1-eth2 root handle 1: htb default 10
tc class add dev s1-eth2 parent 1: classid 1:10 htb rate 1.5mbit
tc qdisc add dev s1-eth2 parent 1:10 handle 20: pfifo limit 100
[h1] tc qdisc add dev h1-eth0 root netem delay 20.0ms limit 100000
```

* **Buffer de q pacotes:** fica na interface `s1-eth2`, a saída de s1 em direção a s2.
  Um HTB limita a taxa a 1,5 Mb/s e, abaixo dele, um `pfifo limit q` faz a fila drop-tail.
  Os descartes contados por esse pfifo (124 na rodada de teste) são as perdas que o Reno vê.
* **Atraso de propagação:** fica na interface `h1-eth0`, a saída do emissor, com um
  `netem delay 20ms`. O `limit 100000` garante que o netem nunca descarte pacotes.
  Assim o atraso de ida e volta inteiro é aplicado de uma só vez, na ida.
* **Por que no emissor:** o Linux tem o *TCP Small Queues* (TSQ), que limita quantos
  bytes de um socket podem estar parados nas filas da própria máquina. Como todo o Mininet
  roda num só kernel, a fila do gargalo em s1 também contaria como fila "local" do emissor.
  O TSQ então seguraria o fluxo com poucos pacotes no gargalo, e a fila nunca encheria.
  Num roteador de verdade isso não acontece, porque ele está em outra máquina. O netem
  no emissor resolve o problema: ao enfileirar o pacote, ele o "solta" do socket, e o
  TSQ deixa de contá-lo. A partir daí o pacote pode esperar na fila do gargalo à vontade.

### 2.2 RTT × ocupação da fila

O ping atravessa a mesma fila FIFO que o fluxo TCP. Por isso:

**RTT ≈ RTT_prop + Q · t_pkt**, com t_pkt = L / C.

Um pacote de dados ocupa 1514 B no quadro Ethernet, o que dá t_pkt = 1514 · 8 / 1,5 Mb/s
≈ 8,1 ms (com "1500 B", 8 ms). A fila cheia dá então ~20 + 8·20 ≈ 180 ms com q = 20 e
~20 + 8·100 ≈ 820 ms com q = 100.

Na rodada de teste *(teste)*, a fila média no regime foi 76,6 pacotes. O tamanho médio
dos pacotes na fila, medido como `backlog_bytes / backlog_pkts`, foi ~1408 B, o que dá
t_pkt = 7,51 ms. A previsão é então 20 + 76,6 · 7,51 = **595 ms**, e o ping mediu
**600,7 ± 108,5 ms**, uma diferença de 1 %. O tamanho médio fica abaixo de 1514 B porque
há pacotes ICMP de 98 B na fila (ver 2.3).

‹PREENCHER: a mesma conferência para q = 20 e q = 100, com as médias das 3 repetições›

### 2.3 Pico e vale do dente de serra

BDP = 1,5 Mb/s × 20 ms = 30 kbit ≈ 2,5 pacotes, então o pico esperado é
BDP + q ≈ **22,5** (q = 20) e **102,5** (q = 100).

Os picos e vales foram medidos em cada dente, usando como marca de cada redução a mudança
do `ssthresh` (`analise_p2.py`).

| q | pico medido | BDP + q | vale | vale/pico | duração do dente |
|---|---|---|---|---|---|
| 100 *(teste)* | 95,8 (95–97, 6 dentes) | 102,5 | 47,5 | 0,496 | 29,0 s |
| 20 | ‹ › | 22,5 | ‹ › | ‹ › | ‹ › |
| 100 | ‹ › | 102,5 | ‹ › | ‹ › | ‹ › |

A razão vale/pico (0,496) bate com β = 1/2.

O pico fica ~6 pacotes **abaixo** de BDP + q por causa do próprio ping. Ele manda 10
pacotes por segundo pelo mesmo gargalo e, com a fila cheia, cada um fica ~0,8 s nela.
Assim há sempre ~8 pacotes ICMP ocupando vagas do pfifo, e sobram ~100 − 8 + 2,5 ≈ 95
para o TCP. O tamanho médio de ~1408 B por pacote na fila (2.2) confirma isso:
(92 · 1514 + 8 · 98) / 100 ≈ 1401 B. Com q = 20 o RTT é menor, então o efeito deve
cair para ~1–2 pacotes. ‹conferir›

A duração do dente também confere. Depois da redução, a cwnd sobe 1 pacote por RTT, e o
RTT cresce junto com a fila. De ~48 até ~96 pacotes são 48 RTTs, com RTT médio de ~0,6 s,
ou seja, ~29 s.

### 2.4 Buffer grande não aumenta a vazão

Com um único fluxo Reno, o gargalo fica ocupado o tempo todo se a fila não zera nem no
vale do dente. No vale, a cwnd é β · (BDP + q), e a fila vale cwnd − BDP. A fila não
esvazia se β(BDP + q) ≥ BDP, isto é, **q ≥ BDP = RTT · C ≈ 2,5 pacotes** (com β = 1/2).
Os dois buffers testados são muito maiores que isso: q = 20 já deixa ~8,75 pacotes de
fila no vale. Daí para cima, todo pacote a mais no buffer só soma fila parada. A vazão
não muda, porque o enlace já estava 100 % ocupado. O RTT, por outro lado, cresce 8 ms
por pacote.

Nos dados *(teste, q = 100)*:

* a fila mínima no regime foi **46 pacotes**: nunca zerou;
* a vazão foi **1,425 Mb/s** de payload, contra 1,5 Mb/s de taxa de linha. Os cabeçalhos
  ocupam 1448/1514 ≈ 95,6 % e o ping ocupa 10 × 98 B × 8 ≈ 8 kb/s, o que dá
  ≈ 1,427 Mb/s. Ou seja, o enlace estava cheio.

‹PREENCHER: fila mínima e vazão com q = 20 e q = 100 (média ± IC). Se as vazões forem
iguais dentro do IC e o RTT for ~4× maior com q = 100, isso responde à pergunta.›

---

## Parte 3 — Aquecimento

### 3.1 O exemplo da Seção 3

Com c = 10, n = 2 e x* = (5, 5):

**x = (8, 2):** AM = 5 e GM = √16 = 4.
* U = 2 ln(5/4) = 2 · 0,22314 = **0,4463**
* ρ = 10/10 = 1, então I = 2(1 − 0 − 1) = **0**
* D_IS = [8/5 − ln(8/5) − 1] + [2/5 − ln(2/5) − 1] = 0,1300 + 0,3163 = **0,4463** = U + I ✓

**x = (4, 1):** AM = 2,5 e GM = 2.
* U = 2 ln(1,25) = **0,4463**, igual ao anterior
* ρ = 5/10 = 0,5, então I = 2(0,5 − ln 0,5 − 1) = 2(0,5 + 0,6931 − 1) = **0,3863**
* D_IS = [0,8 − ln 0,8 − 1] + [0,2 − ln 0,2 − 1] = 0,0231 + 0,8094 = **0,8326** = U + I ✓

Saída do `ig_metrics.py`:

```
(8, 2) rho=1.0000 U=0.4463 I=0.0000 D=0.4463 termos=[0.13   0.3163] U+I=0.4463
(4, 1) rho=0.5000 U=0.4463 I=0.3863 D=0.8326 termos=[0.0231 0.8094] U+I=0.8326
```

**U(λx) = U(x):**

AM(λx) = (1/n) Σ λxᵣ = λ · AM(x)

GM(λx) = (Π λxᵣ)^(1/n) = (λⁿ Π xᵣ)^(1/n) = λ · GM(x)

Logo U(λx) = n ln[λ AM(x) / (λ GM(x))] = n ln[AM(x) / GM(x)] = U(x).

Uma perda que atinge todos os fluxos ao mesmo tempo multiplica cada janela pelo mesmo β:
x ↦ βx. Pela invariância, U não muda. Só a distância ao enlace cheio, I, muda. Isso é
o que mostra a passagem de (8, 2) para (4, 1).
Numericamente: U(0,5·x) = U(2·x) = U(7,3·x) = 0,446287 para x = (8, 2).

### 3.2 U se comporta como u²

Para x = (1 + u, 1 − u): AM = 1 e GM = √(1 − u²), então

U = 2 ln[1 / √(1 − u²)] = −ln(1 − u²) = u² + u⁴/2 + u⁶/3 + … ≈ u².

| u | U (`ig_metrics`) | u² | U / u² |
|---|---|---|---|
| 0,2 | 0,04082 | 0,04 | 1,0205 |
| 0,1 | 0,01005 | 0,01 | 1,0050 |
| 0,05 | 0,00250 | 0,0025 | 1,0013 |

Quanto menor u, mais U / u² se aproxima de 1: o erro relativo é ≈ u²/2.

Se o desvio relativo u encolhe por um fator β a cada ciclo, então
U' ≈ (βu)² = β² u² ≈ β² U. **U encolhe por β², e não por β.** Isso acontece porque U é
uma divergência, que localmente se comporta como o *quadrado* de uma distância. No Reno
(β = 1/2), U cai para 1/4 a cada ciclo. No CUBIC (β = 0,7), cai para 0,49.
