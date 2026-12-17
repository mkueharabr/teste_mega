# Painel Estatistico de Loterias

Aplicacao web em Streamlit para explorar historicos da Mega-Sena e da Lotofacil, analisar frequencias e padroes combinatorios e gerar sugestoes de jogos.

## Funcionalidades

### Mega-Sena

- Uso automatico do historico incluido em `dados/megasena.csv`
- Frequencia das dezenas e rankings das mais e menos sorteadas
- Mapa de calor do volante 6 x 10
- Analise de pares, impares, soma, dezenas baixas e altas
- Identificacao de primos, Fibonacci, moldura e miolo
- Linhas e colunas distintas
- Ciclo de sorteio e atraso das dezenas
- Coocorrencia de duques e ternos, incluindo sequencias consecutivas
- Sugestoes experimentais ancoradas em duques e ternos frequentes
- Sugestao de jogos baseada em frequencia e atraso
- Fechamento reduzido para Quadra, Quina ou Sena
- Probabilidades combinatorias e informacoes sobre apostas

### Lotofacil

- Uso automatico do historico incluido em `dados/lotofacil-todos-os-resultados.csv`
- Frequencia e atraso das dezenas
- Mapa de calor da matriz 5 x 5
- Analise de pares, impares, dezenas baixas e altas
- Media de soma e quantidade de numeros repetidos
- Sugestao de jogos com 15 a 20 dezenas
- Probabilidades combinatorias por quantidade de dezenas marcadas

## Tecnologias

- Python
- Streamlit
- Pandas
- NumPy
- Plotly

## Estrutura do projeto

```text
megasena/
|-- app.py
|-- README.md
|-- requirements.txt
|-- .gitignore
|-- dados/
|   |-- megasena.csv
|   `-- lotofacil-todos-os-resultados.csv
`-- .streamlit/
    `-- config.toml
```

## Requisitos

- Python 3.11 ou superior
- Pip

## Instalacao

1. Entre na pasta do projeto:

```powershell
cd E:\projetos\megasena
```

2. Crie e ative um ambiente virtual:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

3. Instale as dependencias:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Executando o aplicativo

```powershell
streamlit run app.py
```

O Streamlit exibira o endereco local do aplicativo, normalmente `http://localhost:8501`.

## Publicar no GitHub pelo VS Code

1. Abra a pasta raiz do projeto no VS Code: `E:\projetos\megasena`.
2. Abra **Terminal > New Terminal** e confirme que o terminal esta nessa pasta:

```powershell
Get-Location
```

3. No GitHub, copie a URL HTTPS do repositorio criado. Se o repositorio estiver
   vazio, execute no terminal integrado:

```powershell
git init
git add .
git status
git commit -m "Publica painel de loterias"
git branch -M main
git remote add origin https://github.com/mkueharabr/teste_mega.git
git push -u origin main
```

Substitua a URL de exemplo pela URL HTTPS copiada do GitHub. Revise a saida de
`git status` antes do commit para confirmar quais arquivos serao enviados. Na
primeira conexao, o GitHub pode solicitar autenticacao no navegador.

Se o repositorio do GitHub ja tiver um commit inicial (por exemplo, um README
criado durante sua criacao), conecte-o e integre esse historico antes de enviar:

```powershell
git init
git add .
git commit -m "Publica painel de loterias"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/NOME_DO_REPOSITORIO.git
git pull origin main --allow-unrelated-histories
```

Se houver conflito, resolva-o no VS Code, salve os arquivos e conclua a integracao:

```powershell
git add .
git commit -m "Integra projeto com repositorio do GitHub"
git push -u origin main
```

No painel **Source Control** do VS Code tambem e possivel revisar as alteracoes,
preparar arquivos, criar commits e fazer push. O comando de push envia os commits
locais para o repositorio remoto.

### Privacidade dos arquivos

Como o projeto inclui os CSVs em `dados/`, qualquer pessoa pode baixa-los se o
repositorio do GitHub for publico. Se quiser manter os arquivos e o codigo
privados, configure o repositorio como **Private**. Isso nao oculta os dados que
o proprio aplicativo mostra em tabelas e graficos; se o app publicado for publico,
os visitantes continuarao vendo esse conteudo.

## Uso

Na barra lateral, selecione **Mega-Sena** ou **Lotofacil**. O aplicativo carrega
automaticamente o CSV correspondente da pasta `dados/`; nao e necessario enviar
um arquivo pela interface.

### Mega-Sena

O aplicativo carrega `dados/megasena.csv`, usando ponto e virgula (`;`) como separador.

Formato simples recomendado:

```csv
concurso;data;dezenas
3094;2026-12-03;01 09 17 22 28 53
3095;2026-12-06;33 36 44 46 47 60
```

Tambem pode ser usado o formato separado em colunas:

```csv
concurso;data;D1;D2;D3;D4;D5;D6
3094;2026-12-03;01;09;17;22;28;53
```

O arquivo de exemplo fica em `dados/megasena.csv`.

Na aba **Afinidade**, o painel mostra duques e ternos que sairam juntos, alem
das sequencias estritamente consecutivas. Tambem gera sugestoes experimentais
ancoradas nas combinacoes frequentes do recorte escolhido. Isso nao aumenta a
chance de acerto: cada combinacao de seis dezenas tem a mesma probabilidade.

### Lotofacil

O aplicativo carrega automaticamente o arquivo `dados/lotofacil-todos-os-resultados.csv`.

Formato esperado:

```text
Concurso;Data;Bola 1;Bola 2;...;Bola 15
```

## Dados incluidos

- `dados/megasena.csv`: historico de concursos da Mega-Sena
- `dados/lotofacil-todos-os-resultados.csv`: historico de concursos da Lotofacil

Os arquivos CSV podem ser atualizados manualmente no projeto. Para manter esses
arquivos privados, use um repositorio privado no GitHub; em um repositorio publico,
qualquer pessoa pode baixar os CSVs.

## Aviso

Este projeto tem finalidade educativa e estatistica. Frequencias, atrasos, coocorrencias e outros padroes historicos nao aumentam a probabilidade de um sorteio futuro.

As loterias sao jogos aleatorios e todas as combinações possuem chances determinadas pelas regras combinatorias. As sugestoes geradas pelo aplicativo nao constituem garantia de premio.
