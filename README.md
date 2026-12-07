# 🔎 Lupa dos Juros — Comparador de juros por banco

Painel que mostra **quanto cada banco cobra de juros no Brasil**, por modalidade, com dados oficiais do **Banco Central**. A atualização é automática, todo dia.

**👉 Acesse:** https://jmarcelogomesparreira-ship-it.github.io/lupa-dos-juros/

![Visão geral do painel](geral.png)

![Simulador de parcelas por banco](simulador.png)

## O que dá pra fazer

| Tela | Para quê |
|---|---|
| **Visão geral** | Indicadores com tendência dos últimos 24 meses e a faixa "mais barato → mediana → mais caro" de cada modalidade |
| **Ranking por modalidade** | Todos os bancos, do mais barato ao mais caro, com busca e filtro "só bancos conhecidos" |
| **Simulador** | Valor + prazo → parcela, total pago e juros em cada banco (tabela Price) e quanto você economiza trocando de banco |
| **Evolução** | Taxa de até 3 bancos contra a mediana e a faixa do mercado, mês a mês; spread sobre a Selic |
| **Raio-X do banco** | Onde um banco é barato e onde é caro, em todas as modalidades |
| **Tabela completa** | Todas as taxas, com ordenação, filtro e download em CSV |

Também tem **modo TV** (as telas giram sozinhas, para deixar numa televisão) e **tema escuro**.

## Dados

- **Fonte:** Banco Central do Brasil, API pública [Olinda](https://dadosabertos.bcb.gov.br) (serviço `taxaJuros` v2) e a série 432 do SGS (meta Selic).
- **Cobertura:** cerca de 170 instituições e 28 modalidades (pessoa física e empresa).
- **Período:** a semana mais recente (média de 5 dias úteis) e o histórico de 24 meses (uma semana por mês). O financiamento imobiliário é mensal.
- **Tratamentos:** taxas zeradas são descartadas. Taxas abaixo de 1/5 da mediana ficam marcadas como *atípicas*. Os nomes das instituições foram padronizados.

> A taxa é a média do que o banco cobrou e não inclui IOF, seguros e tarifas. Para uma proposta real, compare o **CET**.

## Como funciona

```
GitHub Actions (todo dia)
   └── coleta.py  ──►  API Olinda + SGS  ──►  dados.js / dados.json
                                                   │
                                     index.html ◄──┘  (GitHub Pages)
```

- `coleta.py`: Python puro, sem dependências. Busca, limpa e resume os dados.
- `dados.js`: os dados prontos para o painel. Com ele, o `index.html` abre até com duplo clique, sem servidor.
- `index.html`: o painel inteiro num arquivo só (HTML, CSS e JS, gráficos em SVG próprio, sem bibliotecas).
- `.github/workflows/atualizar.yml`: o robô que roda a coleta todo dia e salva os dados novos.

### Rodar no seu computador

```bash
python coleta.py      # gera dados.js e dados.json
# depois é só abrir o index.html no navegador
```

## Tecnologias

Python · API REST/OData · GitHub Actions · HTML · CSS · JavaScript · SVG

---

Feito por **Marcelo José Gomes Parreira** · [LinkedIn](https://www.linkedin.com/in/marcelo-jos%C3%A9-gomes-parreira-101b352ab) · [GitHub](https://github.com/jmarcelogomesparreira-ship-it)
