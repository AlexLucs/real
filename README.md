<div align="center">

# Quanto vale o Real

**O que R$ 100 ainda compram desde o Plano Real, medido pelo IPCA.**

[![Testes](https://github.com/AlexLucs/real/actions/workflows/testes.yml/badge.svg)](https://github.com/AlexLucs/real/actions/workflows/testes.yml)
[![Atualizar IPCA](https://github.com/AlexLucs/real/actions/workflows/atualizar-ipca.yml/badge.svg)](https://github.com/AlexLucs/real/actions/workflows/atualizar-ipca.yml)

### [Abrir a página: scire.win/real](https://scire.win/real/)

<a href="https://scire.win/real/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/imagens/cedula-cortada-escuro.webp">
    <img src=".github/imagens/cedula-cortada-claro.webp" alt="Página com uma cédula de R$ 100 cortada: só uma faixa à esquerda continua colorida, a parte que ainda compra; o resto está desbotado, com a perda em destaque">
  </picture>
</a>

</div>

## A mesma perda, de três jeitos

Escolha um período, de julho de 1994 ao último mês divulgado, e a página mostra quanto do valor sobrou.

- **Cédula cortada:** a largura da parte colorida é o que os R$ 100 ainda compram.
- **Cédula encolhida:** a cédula inteira ao lado da mesma cédula, com a área reduzida ao que ela ainda vale.
- **Gráfico no tempo:** a perda mês a mês, com a cédula como fundo.

<table>
  <tr>
    <th>Cédula encolhida</th>
    <th>Gráfico no tempo</th>
  </tr>
  <tr>
    <td>
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset=".github/imagens/cedula-encolhida-escuro.webp">
        <img src=".github/imagens/cedula-encolhida-claro.webp" alt="Duas cédulas de R$ 100 lado a lado: a de julho de 1994 em tamanho inteiro e a atual, bem menor">
      </picture>
    </td>
    <td>
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset=".github/imagens/grafico-no-tempo-escuro.webp">
        <img src=".github/imagens/grafico-no-tempo-claro.webp" alt="Curva do poder de compra caindo desde 1994 sobre a cédula de R$ 100, colorida abaixo da curva e desbotada acima">
      </picture>
    </td>
  </tr>
</table>

A página tem tema claro e escuro e foi feita para telas de 1920 px ou maiores.

## Como os dados chegam à página

```mermaid
flowchart LR
  bcb["Banco Central<br>variação mensal"] --> script["atualizar_ipca.py"]
  ibge["IBGE<br>conferência e reserva"] --> script
  script --> ods["Planilha .ods<br>série e gráfico"]
  ods --> html["index.html"]
  modelo["modelo.html<br>visual"] --> html
```

Todo mês, depois que o IBGE divulga o IPCA, o GitHub Actions roda o script, compara a série inteira com o índice oficial e só então publica. Se os números divergem, nada vai ao ar.

O período segue a convenção da calculadora do IBGE: do início do mês inicial ao fim do mês final.

## Usar no seu computador

Precisa só do Python 3, sem instalar mais nada.

| Comando | O que faz |
|---|---|
| `python atualizar_ipca.py` | Atualiza a planilha e a página |
| `python atualizar_ipca.py --simular` | Mostra os meses que entrariam, sem gravar |
| `python atualizar_ipca.py --so-html` | Gera a página de novo, sem mexer na planilha |
| `python atualizar_ipca.py --verificar` | Confere se a página corresponde à planilha |
| `python atualizar_ipca.py --auditar` | Compara a série com o índice oficial do IBGE |
| `python -m unittest discover -s testes -v` | Roda os testes, sem usar a rede |

Para mudar o visual, edite o `modelo.html` e rode `--so-html`. O `index.html` é gerado, então o que for editado nele se perde.

## Fontes e licenças

- **Dados:** IPCA, do IBGE, obtido pela [série 433 do Banco Central](https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados/ultimos/12?formato=json) e pela [tabela 1737 do SIDRA](https://sidra.ibge.gov.br/tabela/1737).
- **Tipografia:** Archivo, IBM Plex Mono, Fraunces e JetBrains Mono, sob a [SIL Open Font License](fonts/OFL.txt).
