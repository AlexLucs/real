# Desvalorização do Real

Quanto R$ 100 perderam de poder de compra desde o Plano Real (1º de julho de 1994), medido pelo IPCA.

**Página:** https://scire.win/real/

Escolha um período e veja a perda de três jeitos: na cédula cortada, na cédula encolhida e no gráfico ao longo do tempo. A página foi feita para telas de 1920 px ou maiores.

## Como funciona

- **Planilha** (`Desvalorização_Real_Gráfico.ods`): guarda o número-índice do IPCA mês a mês e um gráfico.
- **Script** (`atualizar_ipca.py`): busca os meses novos no Banco Central, confere com o IBGE, atualiza a planilha e gera a página.
- **Página** (`index.html`): é gerada a partir do `modelo.html`. Para mudar o visual, edite o modelo, nunca o `index.html`.
- **Automação** (GitHub Actions): atualiza tudo uma vez por mês, depois que o IBGE divulga o IPCA, e roda os testes a cada push.

O período segue a convenção da calculadora do IBGE: do início do mês inicial ao fim do mês final.

## Comandos

Precisa só do Python 3, sem instalar mais nada.

```
python atualizar_ipca.py                   # atualiza a planilha e a página
python atualizar_ipca.py --simular         # mostra os meses que entrariam, sem gravar
python atualizar_ipca.py --so-html         # gera a página de novo, sem mexer na planilha
python atualizar_ipca.py --verificar       # confere se a página corresponde à planilha
python atualizar_ipca.py --auditar         # compara a série com o índice oficial do IBGE
python -m unittest discover -s testes -v   # testes, sem rede
```

## Fontes

- **Dados:** IPCA/IBGE, pela série 433 do Banco Central (SGS) e pela tabela 1737 do IBGE (SIDRA).
- **Letras:** Archivo, IBM Plex Mono, Fraunces e JetBrains Mono, sob a licença em `fonts/OFL.txt`.

## Capturas de tela

<img width="1920" height="1080" alt="Captura de tela 1 da página Quanto vale o Real" src="https://github.com/user-attachments/assets/6c95681e-2ae0-4182-bcf1-e1aa4d8cf9ca" />
<img width="1920" height="1080" alt="Captura de tela 2 da página Quanto vale o Real" src="https://github.com/user-attachments/assets/48c204ff-108d-46f2-b242-66332bbdaf62" />
<img width="1920" height="1080" alt="Captura de tela 3 da página Quanto vale o Real" src="https://github.com/user-attachments/assets/14fd7349-4a69-4aae-b6a9-780bfde60e4b" />
<img width="1920" height="1080" alt="Captura de tela 4 da página Quanto vale o Real" src="https://github.com/user-attachments/assets/4ecb72fc-4c37-4da6-b053-bc5edd0059b1" />
<img width="1920" height="1080" alt="Captura de tela 5 da página Quanto vale o Real" src="https://github.com/user-attachments/assets/6fcdf3bd-cace-4ebc-994b-51045288234a" />
<img width="1920" height="1080" alt="Captura de tela 6 da página Quanto vale o Real" src="https://github.com/user-attachments/assets/781aadc1-06e0-4fa8-b05f-5d8a63c10f4d" />
