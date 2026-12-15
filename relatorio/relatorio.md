# Bufferbloat e a geometria da informação do AIMD — relatório

**Autor:** Fabio Patão
**Código e dados:** <https://github.com/FabionpRJ/redes-2026-2-trabalho>

> **Rascunho.** Partes 2, 3, 4 e 5 completas.

## Como reproduzir

```bash
sudo ./run_p2.sh 2>&1 | tee run_p2.log    # Parte 2: 6 rodadas, ~25 min
sudo ./run_p4.sh 2>&1 | tee run_p4.log    # Parte 4: 5 rodadas, ~15 min
sudo ./run_p5.sh 2>&1 | tee run_p5.log    # Parte 5: 12 rodadas, ~45 min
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

Gráficos das 6 rodadas: `figuras/p2-q{20,100}-rep{1,2,3}.png`. Os gráficos acima são os
da rep1. Em todas as rodadas o máximo da fila é 20 ou 100, igual ao `--buffer` (conferido
pelo `ci/check_run.py`). Nenhuma rodada foi descartada.

### Tabela de RTT (ping a 10 Hz, h1 → r)

O RTT médio ± dp de cada repetição é a saída do `plot_cwnd.py` (`dados/p2/q*/rep*/rtt.txt`),
com todas as amostras do ping, inclusive o slow start inicial. A tabela completa, com a
coluna "regime" (t ≥ 10 s), está em `dados/p2/resumo.md`.

| q | rep | RTT médio ± dp (ms) | RTT no regime ± dp (ms) | RTT no regime, mín–máx (ms) | vazão (Mb/s) |
|---|---|---|---|---|---|
| 20 | 1 | 132,3 ± 28,5 | 133,5 ± 25,8 | 69–190 | 1,424 |
| 20 | 2 | 132,9 ± 27,9 | 134,1 ± 25,4 | 78–214 | 1,424 |
| 20 | 3 | 132,3 ± 28,3 | 133,4 ± 25,7 | 76–192 | 1,425 |
| 100 | 1 | 591,4 ± 127,8 | 601,0 ± 108,9 | 378–793 | 1,425 |
| 100 | 2 | 578,8 ± 138,7 | 591,6 ± 115,5 | 317–777 | 1,425 |
| 100 | 3 | 593,1 ± 126,8 | 602,1 ± 107,9 | 378–800 | 1,425 |

Média das 3 repetições, com IC de 95% (média ± 4,303 · s/√3, em que s é o desvio padrão
entre as médias das repetições e 4,303 é o t de Student com 2 graus de liberdade):

| q | RTT médio (ms) | RTT no regime (ms) | fila média no regime (pkts) | vazão (Mb/s) |
|---|---|---|---|---|
| 20 | 132,5 ± 0,9 | 133,7 ± 0,9 | 14,6 ± 0,1 | 1,425 ± 0,002 |
| 100 | 587,8 ± 19,4 | 598,2 ± 14,3 | 76,3 ± 2,0 | 1,425 ± 0,001 |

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
  Os descartes contados por esse pfifo são as perdas que o Reno vê: 223 a 260 por rodada
  com q = 20 e 124 a 125 com q = 100.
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

O `queue.csv` permite medir t_pkt diretamente: dividindo `backlog_bytes` por
`backlog_pkts`, o tamanho médio dos pacotes na fila é ~1407 B, o que dá t_pkt = 7,50 ms.
Esse tamanho fica abaixo de 1514 B porque há pacotes ICMP de 98 B misturados na fila
(ver 2.3). A conferência, com a fila média no regime:

| q | fila média (pkts) | previsto: 20 + fila · 7,5 ms | RTT medido no regime | diferença |
|---|---|---|---|---|
| 20 | 14,6 | 129,5 ms | 133,7 ± 0,9 ms | +3 % |
| 100 | 76,3 | 593 ms | 598,2 ± 14,3 ms | +1 % |

A relação vale também ponto a ponto: o RTT no regime fica entre 69 e 214 ms com q = 20
(a faixa esperada vai até ~180 ms) e entre 317 e 800 ms com q = 100 (até ~820 ms). Os
poucos valores acima de ~180 ms com q = 20 são raros (o máximo, 214 ms, aparece numa
rodada só) e ainda não foram explicados. A sobra sistemática (+3 % e +1 %) tem uma causa
provável, ainda não verificada: o monitor amostra só o pfifo e não vê o pacote que está
em serviço no HTB, o que soma ~1 t_pkt (7,5 ms ≈ 6 % de 130 ms e ≈ 1 % de 600 ms).

O desvio padrão do RTT (~26 ms com q = 20 e ~110 ms com q = 100) é o próprio dente de
serra. A fila oscila entre ~q/2 e q, então o RTT oscila entre ~20 + 4q e ~20 + 8q ms.

### 2.3 Pico e vale do dente de serra

BDP = 1,5 Mb/s × 20 ms = 30 kbit ≈ 2,5 pacotes, então o pico esperado é
BDP + q ≈ **22,5** (q = 20) e **102,5** (q = 100).

Os picos e vales foram medidos em todos os dentes depois de t = 10 s pelo `analise_p2.py`.
Uma redução é uma queda da cwnd. Quedas separadas por menos de 1,5 srtt contam como a mesma
redução, porque no Linux a cwnd cai aos poucos, ao longo de ~1 RTT (PRR). A mudança de
`ssthresh` **não** serve sozinha para isso: com um fluxo só, reduções seguidas costumam dar
o mesmo ssthresh (por exemplo 47 e 47, ou 11 e 11) e a mudança não aparece. A primeira
versão do script contou só 12 das ~110 reduções com q = 20 por causa disso.

| q | rep | pico (faixa) | vale (faixa) | vale/pico | dente (s) | nº de dentes |
|---|---|---|---|---|---|---|
| 20 | 1 | 22,0 (21–23) | 10,9 (5–11) | 0,496 | 1,7 | 112 |
| 20 | 2 | 22,1 (21–23) | 11,0 (10–11) | 0,498 | 1,7 | 114 |
| 20 | 3 | 22,1 (21–23) | 11,0 (10–11) | 0,497 | 1,7 | 111 |
| 100 | 1 | 95,4 (95–96) | 47,6 (47–48) | 0,499 | 28,9 | 5 |
| 100 | 2 | 95,4 (95–97) | 47,4 (47–48) | 0,497 | 29,2 | 5 |
| 100 | 3 | 95,6 (95–96) | 47,8 (47–48) | 0,500 | 28,7 | 5 |
| **20** | média ± IC | **22,1 ± 0,1** (BDP + q = 22,5) | | **0,497 ± 0,002** | **1,7** | |
| **100** | média ± IC | **95,5 ± 0,3** (BDP + q = 102,5) | | **0,499 ± 0,004** | **28,9 ± 0,6** | |

* **Vale/pico** = 0,497 e 0,499: é o β = 1/2 do Reno.
* **Pico com q = 20:** 22,1, praticamente BDP + q = 22,5.
* **Pico com q = 100:** 95,5, ou seja, **7 pacotes abaixo** de BDP + q. A causa é o próprio
  ping. Ele manda 10 pacotes por segundo pelo mesmo gargalo e, com a fila quase cheia,
  cada um fica ~0,77 s nela. Assim há ~8 pacotes ICMP ocupando vagas do pfifo, e sobram
  ~100 − 8 + 2,5 ≈ 95 para o TCP. Com q = 20 o RTT é ~0,15 s no pico, então são só ~1,5
  pings na fila, e o pico fica ~0,4 abaixo. A conta do tamanho médio confirma:
  (92 · 1514 + 8 · 98) / 100 ≈ 1401 B, perto dos ~1407 B medidos na fila (2.2).
  Consequência para a Parte 4: com `--ping`, a "capacidade" efetiva é c ≈ BDP + B − 10 · RTT_fila.
  Na Parte 4 o ping não é usado, então c = BDP + B.
* **Duração do dente:** depois da redução, a cwnd sobe 1 pacote por RTT, e o RTT cresce
  junto com a fila. Com q = 100 são 48 RTTs (de 48 a 96) de ~0,6 s, o que dá ~29 s (medido:
  28,9 ± 0,6 s). Com q = 20 são 11 RTTs de ~0,15 s, o que dá ~1,7 s (medido: 1,7 s). Por isso
  há ~110 dentes com q = 20 e só 5 com q = 100 em 190 s.
* **Uma anomalia:** em q = 20, rep1, em t ≈ 192 s, houve duas reduções seguidas
  (cwnd 19 → 9 → ~5, ssthresh 5). A cwnd caiu pela metade duas vezes em sequência.
  É o vale de 5 na tabela, e foi o único caso nas 6 rodadas.

### 2.4 Buffer grande não aumenta a vazão

Com um único fluxo Reno, o gargalo fica ocupado o tempo todo se a fila não zera nem no
vale do dente. No vale, a cwnd é β · (BDP + q), e a fila vale cwnd − BDP. A fila não
esvazia se β(BDP + q) ≥ BDP, isto é, **q ≥ BDP = RTT · C ≈ 2,5 pacotes** (com β = 1/2).
Os dois buffers testados são muito maiores que isso: q = 20 já deixa ~8,75 pacotes de
fila no vale. Daí para cima, todo pacote a mais no buffer só soma fila parada. A vazão
não muda, porque o enlace já estava 100 % ocupado. O RTT, por outro lado, cresce 8 ms
por pacote.

Nos dados:

| q | fila mínima no regime (pkts), rep1–3 | vazão (Mb/s) | RTT no regime (ms) |
|---|---|---|---|
| 20 | 1, 6, 6 | 1,425 ± 0,002 | 133,7 ± 0,9 |
| 100 | 47, 41, 46 | 1,425 ± 0,001 | 598,2 ± 14,3 |

* **A fila nunca zerou.** Com q = 20, o mínimo típico foi 6 pacotes (a previsão para o vale
  era ~8,75 − 1,5 dos pings). O único mínimo de 1 pacote é a redução dupla de t ≈ 192 s
  da rep1 (2.3): mesmo com cwnd ≈ 5, ainda maior que o BDP de 2,5, o enlace não ficou ocioso.
* **A vazão é a mesma:** 1,425 Mb/s nos dois casos, com ICs que se sobrepõem totalmente
  (± 0,002). Essa é a vazão máxima possível. Dos 1,5 Mb/s de linha, sobram
  1,5 × 1448/1514 ≈ 1,435 Mb/s de payload TCP, e o ping ocupa ~0,008 Mb/s, o que dá
  ≈ 1,427 Mb/s.
* **O RTT é 4,5 vezes maior** com q = 100: 598 ms contra 134 ms, uma diferença muito maior
  que a variação entre repetições. Os 80 pacotes a mais de buffer viraram ~460 ms de fila
  parada, sem nenhum ganho de vazão. Isso é bufferbloat.

O mecanismo, nos termos do Reno: ele só reduz a janela quando há **perda**, ou seja,
quando o buffer transborda. Enquanto não há perda, a janela cresce e o excesso sobre o BDP
fica parado no buffer. Quanto maior o buffer, mais alto o pico do dente e maior a fila
média, mas o enlace não transmite mais rápido do que C. O RTT alto é consequência da fila
cheia, e não um sinal que o Reno use.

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

---

## Parte 4 — Medindo a decomposição pitagórica

Configuração: n = 2 fluxos Reno, RTT de propagação de 40 ms para os dois, C = 10 Mb/s,
B = 100 pacotes (drop-tail, só no gargalo), fluxo 2 entrando em t = 15 s, 150 s por rodada
e 5 repetições (`run_p4.sh`). Todas passaram no `ci/check_run.py`, e nenhuma foi descartada.
Usamos x_r = cwnd_r e μ = (1, 1).

**Capacidade.** BDP = 10 Mb/s × 40 ms / (1514 B · 8) ≈ 33 pacotes, então
c = BDP + B ≈ **133**. A soma das cwnd logo antes de cada evento de perda foi
**127,2 ± 0,8** (IC 95%, 5 repetições), 4% abaixo de c. Parte da diferença vem do
próprio gargalo. A fila **nunca esvaziou** (mínimo de 25 a 29 pacotes em cada rodada),
mas o pfifo enviou só ~8,7 Mb/s, e a vazão TCP somada foi 8,2–8,4 Mb/s, contra
9,56 Mb/s possíveis. A VM (2 núcleos, ~45% de tempo de sistema) não consegue drenar o
HTB a 10 Mb/s. Na Parte 2, a 1,5 Mb/s, a vazão bateu com C. Com C efetivo ≈ 8,7 Mb/s,
BDP_ef ≈ 29 e c_ef ≈ 129, a 1,5% da soma medida. **U não depende de c** (é invariante
por escala), então 4.3 e 4.4 não são afetadas. Só I e D mudam, e pouco.

### 4.1 Janelas de congestionamento

![cwnd](../figuras/p4-cwnd-reno-n2-B100.png)

As 5 repetições estão em `figuras/p4-cwnd-rep{1..5}.png`. O fluxo 1 sai do slow start com
uma rajada (cwnd ≈ 260) e fica sozinho, em dente de serra entre ~60 e ~120 (≈ c_ef), até
t = 15 s. O fluxo 2 entra com cwnd 10 e, como a fila já está cheia, sai do slow start
quase de imediato. A partir daí os dois dentes de serra se aproximam: em ~30 s as janelas
ficam na mesma faixa (30–90 pacotes). A soma no pico fica em ~127.

As perdas aparecem como quedas pela metade, ~30 por fluxo por rodada. Elas são **na maior
parte dessincronizadas**: só 41% dos eventos atingem os dois fluxos (4.3). No gráfico
alternam trechos em que os dois caem juntos (por exemplo, 48–56 s e 108–118 s na rep1) e
trechos em que caem alternadamente.

### 4.2 U, I e D ao longo do tempo

![decomposição](../figuras/p4-decomp-reno-n2-B100.png)

**Identidade D = U + I:** confere com max |D − (U + I)| = **2,0–2,2 × 10⁻¹⁵** nas 5
repetições, ou seja, erro de arredondamento de ponto flutuante (`p4_analise.py`). As
fórmulas vetorizadas do script coincidem exatamente com as do `ig_metrics.py`.

* **U** começa em ~1 (fluxo 2 com cwnd 10 contra ~120 do fluxo 1) e cai em degraus. Entre
  perdas ele diminui continuamente (o aumento aditivo soma o mesmo valor às duas janelas).
  Nas perdas com m = 2, U praticamente não muda. Nas perdas com m = 1, ele **salta para
  cima** (até ~0,1–0,3). Por isso U não converge para o piso e fica entre 10⁻³ e 10⁻¹,
  com mergulhos até o piso de ruído (2w̄)⁻² ≈ 10⁻⁴ nos trechos de perdas sincronizadas.
  U = 0 exatamente em ~3% das amostras (cwnd inteiras iguais), e esses pontos ficam fora
  da escala log.
* **I** é zero logo antes de cada perda (o enlace está "cheio", Σcwnd ≈ c) e salta na
  perda para ~0,4. Esse é o valor de n(β − ln β − 1) = 2(0,5 + 0,693 − 1) = 0,386 da
  previsão (iv) quando os dois fluxos cortam. Saltos menores (~0,1–0,2) são eventos m = 1,
  em que a soma cai menos. Depois do salto, I decai à medida que as janelas crescem.
* **D** = U + I acompanha I, mais a parcela de U.

### 4.3 Uma perda muda U?

`detect_backoffs` (em `ig_metrics.py`) detecta uma redução quando o `ssthresh` muda **ou**
a cwnd cai. Quedas a menos de 1,5 srtt contam como a mesma redução, porque o PRR faz a
cwnd descer ao longo de ~1 RTT. A queda da cwnd é necessária porque reduções seguidas
podem gerar o **mesmo** ssthresh, e aí a mudança não aparece. Na Parte 2, só o ssthresh
detectaria 12 das 113 reduções. A validação no olho está em `figuras/p4-backoffs-rep*.png`
e `figuras/p4-eventos-rep1.png`. Houve **0 timeouts** nas 5 repetições.

Reduções dos dois fluxos a menos de Δ = 0,2 s (≈ 1 RTT com fila cheia) formam um **evento**,
e m é o número de fluxos atingidos. U_antes é medido 20 ms antes da primeira redução. U_depois
é medido de dois jeitos:
(a) cwnd 0,25 s depois da última redução (fim do PRR);
(b) ssthresh novo como janela dos fluxos que cortaram (não depende do fim do PRR).
Script: `p4_ciclos.py`. Saída completa: `resultados_p4.txt`.

| rep | eventos | fração m = 2 | Σcwnd antes (pkts) | \|ΔU\|/U mediana, m = 2 (a / b) | \|ΔU\|/U mediana, m = 1 (a / b) |
|---|---|---|---|---|---|
| 1 | 41 | 41% | 126,6 | 13,6% / 7,4% | 353% / 319% |
| 2 | 42 | 43% | 127,7 | 9,7% / 7,2% | 575% / 561% |
| 3 | 43 | 40% | 127,0 | 14,1% / 2,9% | 443% / 423% |
| 4 | 41 | 41% | 127,9 | 5,9% / 4,0% | 782% / 706% |
| 5 | 42 | 40% | 126,7 | 11,2% / 3,5% | 924% / 888% |
| **todas** | 209 | **0,41 ± 0,02** | **127,2 ± 0,8** | **9,3% / 5,4%** (82 eventos) | **453% / 424%** (118 eventos) |

* **Com m = 2, a previsão (i) vale.** U muda tipicamente 5% (método b) ou 9% (método a). Não
  é exatamente zero por três motivos:
  - as duas reduções não são instantâneas nem simultâneas (até 0,2 s de diferença, com o
    aumento aditivo continuando no meio);
  - a cwnd é inteira (piso de 1 pacote em ~60);
  - no método (a), os dois fluxos terminam o PRR em instantes diferentes.
  O método (b), que elimina o terceiro motivo, dá a menor variação.
* **Com m = 1, a previsão falha, e isso é esperado:** só um fluxo é multiplicado por β, então
  as proporções mudam. A variação mediana é de ~4–5 vezes o próprio U. A direção depende de
  quem cortou:
  - em 40 dos 123 eventos m = 1, cortou o fluxo **menor**, e U subiu em mediana **14×**;
  - nos outros 83, cortou o **maior**. Partindo de janelas quase iguais, isso inverte a
    ordem, e U mudou pouco (mediana 1,06×).
  Como 59% dos eventos são m = 1, as perdas dessincronizadas dominam a dinâmica de U.
* **Sensibilidade:** com Δ ∈ {0,2; 0,4} s e "depois" ∈ {0,15; 0,25; 0,4} s, a fração de m = 2
  fica em 0,41–0,43 e a variação com m = 2 pelo método (b) fica em 4,8–5,4%. Com Δ = 0,1 s,
  menor que o RTT (~145 ms), as reduções de um mesmo transbordamento se separam, e a fração
  de m = 2 cai para 0,27. Por isso Δ ≈ 1 RTT. O método (a) depende do "depois" (de 7% a 35%
  com m = 2), e o (b) não (3,8–5,4%). É um argumento a favor do (b).

### 4.4 Razão U_{k+1}/U_k por ciclo

U é amostrado logo antes de cada evento, e a razão é U_antes[k+1] / U_antes[k]. A previsão
β² = 0,25 vem do raciocínio a seguir. Numa perda **sincronizada**, x ↦ βx, então U não muda,
e a diferença entre as janelas fica multiplicada por β. Depois o aumento aditivo soma o
mesmo valor às duas, então a diferença não muda até a soma voltar a c. O desvio relativo
cai por β, e U ≈ u² cai por β² (Exercício 3.2). A previsão vale, portanto, para ciclos que
**começam numa perda com m = 2**.

Comparamos duas regras de seleção. As duas exigem que os dois fluxos tenham saído do slow
start e que U_antes esteja acima de 10 × (2w̄)⁻² ≈ 6 × 10⁻⁴ nas duas pontas do ciclo:
* **"todos os ciclos":** eventos consecutivos até U cair no piso, qualquer que seja m;
* **"ciclos sincronizados":** só ciclos que começam num evento com m = 2.

| rep | ciclos "todos" | média geom. | ciclos sincronizados | razões (sincronizados) | média geom. |
|---|---|---|---|---|---|
| 1 | 7 | 0,922 | 11 | 0,22–0,36 | **0,257** |
| 2 | 11 | 0,998 | 14 | 0,19–0,31 | **0,242** |
| 3 | 0 | — | 8 | 0,22–0,29 | **0,251** |
| 4 | 24 | 0,850 | 14 | 0,21–0,32 | **0,255** |
| 5 | 1 | 0,023 | 8 | 0,22–0,39 | **0,259** |

**Razão média por ciclo (ciclos sincronizados): 0,253 ± 0,009** (IC 95%, t = 2,776 com 4
graus de liberdade, 5 repetições). O IC contém **β² = 0,25**. São 55 ciclos limpos no total,
de 8 a 14 por repetição. Juntando todos, a média geométrica é 0,252 e a mediana 0,245.
O resultado é robusto:
* entre 0,252 e 0,253 para todo Δ e "depois" testados;
* 0,265 ± 0,028 recuando o "antes" para 0,1 s;
* 0,244 ± 0,014 com o piso exato (2w̄)⁻² em vez de 10×.

Com a regra "todos os ciclos", o resultado é 0,70 ± 0,72 (4 repetições, porque a rep3 não
tem nenhum ciclo antes de U ficar abaixo do piso). O IC formalmente contém 0,25, mas é
inútil. Os ciclos que começam num evento m = 1 têm razões de 0,01 a 85: cortar só o fluxo
menor multiplica U, cortar só o maior pode zerá-lo. O número de ciclos também varia
muito (0 a 24), porque depende de quando um evento m = 1 derruba U no piso. Ou seja, a lei
β² é uma propriedade dos ciclos **sincronizados**. Com ~59% de perdas dessincronizadas, ela
não descreve a evolução de U ciclo a ciclo neste experimento, e sim a parte sincronizada
dela. O bônus de sincronização (Parte 6) é a continuação natural.

**Por que a média geométrica:** as razões se multiplicam ao longo dos ciclos (U após k
ciclos = U₀ · Π rᵢ), então a média que preserva o produto é a geométrica. Ela é também a
média aritmética de ln r, que é simétrica para fatores de subida e de descida. A média
aritmética das razões sincronizadas seria puxada para cima por um ciclo isolado de 0,39.

## Parte 5 — Leis de escala janela × perda

Configuração: 1 fluxo Reno, RTT de propagação de 100 ms, C = 50 Mb/s, B = 2000 pacotes
(pfifo), 200 s por rodada, perda aleatória `netem loss` **na saída do switch** (`s1-eth2`,
abaixo do HTB; o emissor só tem o netem de atraso). Usamos p ∈ {2e-4, 1e-3, 5e-3, 2e-2},
com 3 repetições cada (`run_p5.sh`). Todas as 12 rodadas passaram no
`ci/check_run.py --expect loss`, e nenhuma foi descartada. BDP ≈ 413 pacotes, acima de
todas as janelas medidas, então a capacidade não limita w. A fila média ficou abaixo de
1 pacote. Depois de 20 s, os descartes batem com p × pacotes enviados, ou seja, são as
perdas aleatórias. O transbordamento do slow start inicial (cwnd ≈ 4700 com p = 2e-4)
cai todo nos 20 s descartados. Saída completa em `resultados_p5.txt`, com a tabela por
rodada em `resultados_p5.csv`.

![p5-scaling](../figuras/p5-scaling.png)

| p | w̄ por repetição | w̄ (média ± IC 95%) | Mathis 1,22/√p | w̄ / Mathis | eventos de perda por rodada | timeouts por rodada |
|---|---|---|---|---|---|---|
| 2e-4 | 96,8 / 81,6 / 82,7 | 87,0 ± 21,2 | 86,3 | 1,01 | 30–34 (32) | 0 |
| 1e-3 | 38,1 / 39,1 / 40,9 | 39,4 ± 3,5 | 38,6 | 1,02 | 66–70 (68) | 0 |
| 5e-3 | 17,4 / 19,4 / 18,7 | 18,5 ± 2,6 | 17,3 | 1,07 | 121–133 (125) | 0 |
| 2e-2 | 8,5 / 8,4 / 8,0 | 8,32 ± 0,61 | 8,63 | 0,96 | 218–228 (224) | 12–24 (19) |

w̄ é a média de `cwnd_pkts` com t ≥ 20 s (amostras a cada 10 ms). A média ponderada pelo
tempo dá o mesmo α̂ até a 3ª casa. Os eventos de perda são as reduções de janela do
`detect_backoffs` (o mesmo da Parte 4), que junta numa só as perdas da mesma janela.

### 5.1 Expoente α̂ e a lei de Mathis

Ajuste de mínimos quadrados de log₁₀ w̄ contra log₁₀ p, com **as 12 rodadas como pontos**
(10 graus de liberdade):

* **inclinação = −0,504 ± 0,025** (IC 95%, t = 2,228), R² = 0,995;
* **α̂ = −1/inclinação = 1,98, IC 95% [1,89; 2,09]**. **O IC contém α = 2**, o valor do Reno;
* constante: 10^intercepto = 1,21 [1,03; 1,41]. Fixando a inclinação em −1/2, a média de
  w̄√p dá **1,24 ± 0,05**. As duas contêm o 1,22 de Mathis.

**Escolha do IC.** As 3 repetições de cada p são medições independentes, então cada uma
entra como um ponto do ajuste. Isso usa toda a variação entre repetições para estimar o
erro residual. O IC de α vem da imagem dos extremos do IC da inclinação por α = −1/a,
uma função monótona porque o intervalo da inclinação é todo negativo. Por isso ele é
ligeiramente assimétrico. Para conferir, o ajuste só com as 4 médias (2 g.l.) dá a mesma
inclinação, −0,505. O IC fica mais largo, [1,76; 2,27], porque com 2 g.l. o t vale 4,30,
mas também contém 2.

**A constante.** A previsão era que ela poderia sair diferente de 1,22, porque o modelo
de Mathis não tem ACKs atrasados nem SACK. Não saiu: os pontos ficam a −4% / +7% da
curva. O Linux conta no aumento aditivo os segmentos confirmados, não os ACKs
(`tcp_cong_avoid_ai` com `acked`), então o ACK atrasado não reduz o crescimento a ½
pacote por RTT. O efeito de SACK/PRR, que recupera várias perdas numa janela com um só
corte, também é pequeno aqui.

**Pontos que fogem da reta.**
* **p = 2e-2:** é o único ponto **abaixo** de Mathis (−3,6%). Com janela de ~8 pacotes,
  muitas perdas não geram 3 ACKs duplicados, e há de 12 a 24 **timeouts** por rodada
  (19 em média, ~9% dos eventos de perda). Cada timeout leva a cwnd a 1 e passa por slow
  start, o que puxa w̄ para baixo. Fora desse ponto, a inclinação vai a −0,481 ± 0,038
  (α̂ = 2,08 [1,93; 2,26]). Ou seja, o ponto de p alto deixa a reta mais íngreme. Em
  p = 2e-2, o Reno começa a sair do regime de Mathis puro, mas o IC continua contendo 2.
* **p = 2e-4:** tem só ~32 eventos de perda por rodada e a maior dispersão entre
  repetições (desvio padrão de 9,8% da média, contra 3–6% nos outros pontos). A rep1
  (96,8, +12% de Mathis) teve menos perdas por acaso (30). Não foi descartada. Sem esse
  ponto, a inclinação vai a −0,518 ± 0,037 (α̂ = 1,93 [1,80; 2,08]).

### 5.2 Duração × precisão

**Eventos por ponto:** 32, 68, 125 e 224 eventos de perda por rodada (×3 repetições), de
p = 2e-4 a p = 2e-2. O número de eventos por RTT é p·w̄ ≈ 1,22√p, então, com a mesma
duração, o p mais baixo tem 7 vezes menos eventos que o mais alto.

**Duração equivalente ao `simula_aimd.py`:** 2 × 10⁵ RTTs × 104 ms (srtt médio) ≈
**20 800 s ≈ 5,8 h por ponto**, ou seja, ~17 h para os 4 pontos com 1 repetição e ~52 h
com 3. Cada rodada nossa tem ~1 740 RTTs úteis (180 s), **115 vezes menos**. O simulador
vê de ~3 500 (p = 2e-4) a ~33 000 (p = 2e-2) perdas por ponto.

**O compromisso.** w̄ é uma média sobre ciclos de dente de serra quase independentes,
então o erro relativo cai com ~1/√N, onde N é o número de eventos. Nos dados, o desvio
padrão relativo entre repetições (9,8%, 3,5%, 5,6%, 3,0%) vezes √N dá 0,55, 0,29, 0,62
e 0,44, ou seja, σ_rel ≈ 0,5/√N. Com 3 repetições, cada desvio padrão é incerto por um
fator ~2, o que explica a variação desse produto. O ponto com menos eventos (p = 2e-4)
tem, como esperado, a maior barra relativa (IC de ±24%, contra 7–14% nos outros).
Consequências:
* para reduzir à metade o IC da inclinação (hoje ±0,025, ±5% em α̂), é preciso 4 vezes
  mais eventos, ou seja, 4 vezes mais tempo de máquina: de ~40 min para ~2,7 h;
* **onde gastar o tempo:** os pontos extremos são os que mais pesam na inclinação, e o
  p = 2e-4 é o que tem menos eventos por segundo. Rodar só o p = 2e-4 ~7 vezes mais
  tempo (~21 min por rodada) iguala o N dele ao do p = 2e-2 e cortaria a maior fonte de
  erro, por ~1 h extra. Repetir todos os pontos custa mais pelo mesmo ganho;
* **o limite oposto é de viés, não de variância:** subir p dá mais eventos por segundo,
  mas tira o Reno do regime de Mathis (timeouts em p = 2e-2). Descer p abaixo de ~1e-5
  faria w̄ ≈ 1,22/√p passar do BDP (413), e a capacidade passaria a limitar a janela. A
  faixa útil de p é, portanto, limitada nas duas pontas. Dentro dela, só o tempo melhora
  a precisão.
