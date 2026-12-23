# Regras para trabalhar neste repositório

Série do IPCA em planilha `.ods` e página estática gerada dela. O que entra na `main` é publicado pelo GitHub Pages.

## Comandos

```
python -m unittest discover -s testes -v   # testes, sem rede
python atualizar_ipca.py --so-html         # gera index.html a partir da planilha e do modelo
python atualizar_ipca.py --verificar       # confere index.html x planilha + modelo
python atualizar_ipca.py --simular         # mostra os meses que entrariam, sem gravar
```

Antes de abrir um pull request, rode os testes e o `--verificar`.

## Regras

- Não edite o `index.html`: ele é gerado. Mude o `modelo.html`, rode `--so-html` e commite os dois.
- A cada alteração do `modelo.html`, suba a versão do rodapé (`<span class="versao">`) em 0.0.1, mesmo para recurso novo.
- Preserve os marcadores `/*__SERIE__*/[];` e `/*__META__*/{};` do `modelo.html`, cada um uma única vez.
- Não altere a planilha à mão nem por outra biblioteca: só pelo `atualizar_ipca.py`, que preserva fórmulas e gráfico.
- Use só a biblioteca padrão do Python.
- Na página, use caminhos relativos e não cite GitHub nem `github.io`, nem em comentários.
- O alvo da página são telas de 1920 px ou maiores; não há layout para celular.
