import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from collections import Counter
from itertools import combinations
from math import comb
import re
from pathlib import Path

CAMINHO_DADOS = Path(__file__).resolve().parent / "dados"
CAMINHO_MEGASENA = CAMINHO_DADOS / "megasena.csv"
CAMINHO_LOTOFACIL = CAMINHO_DADOS / "lotofacil-todos-os-resultados.csv"

# Configuração da página
st.set_page_config(
    page_title="Loterias | Painel estatístico",
    page_icon=":material/analytics:",
    layout="wide"
)

# --- CONSTANTES MATEMÁTICAS DO VOLANTE ---
PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}
FIBONACCI = {1, 2, 3, 5, 8, 13, 21, 34, 55}
MOLDURA = {
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
    11, 20, 21, 30, 31, 40, 41, 50,
    51, 52, 53, 54, 55, 56, 57, 58, 59, 60
}

def get_quadrante(n):
    linha = (n - 1) // 10
    coluna = (n - 1) % 10
    if linha < 3 and coluna < 5:
        return "Q1 (Sup. Esq)"
    elif linha < 3 and coluna >= 5:
        return "Q2 (Sup. Dir)"
    elif linha >= 3 and coluna < 5:
        return "Q3 (Inf. Esq)"
    else:
        return "Q4 (Inf. Dir)"


lotofacil_linhas = [
    ("Lotofácil", "Lotofácil"),
]

def processar_lotofacil(source):
    if hasattr(source, "seek"):
        source.seek(0)
    df_raw = pd.read_csv(source, sep=";", encoding="utf-8-sig")
    df_raw.columns = [str(col).strip().lower() for col in df_raw.columns]

    registros = []
    for _, row in df_raw.iterrows():
        try:
            concurso = int(row["concurso"])
            data = str(row["data"]).strip()
            bolas = [
                int(row[f"bola {indice}"])
                for indice in range(1, 16)
                if f"bola {indice}" in df_raw.columns
            ]
            if len(bolas) != 15 or len(set(bolas)) != 15:
                continue
            bolas = sorted(bolas)
            if not all(1 <= numero <= 25 for numero in bolas):
                continue
            registros.append({
                "Concurso": concurso,
                "Data": data,
                "Dezenas": bolas,
                "Pares": sum(numero % 2 == 0 for numero in bolas),
                "Ímpares": sum(numero % 2 != 0 for numero in bolas),
                "Baixas (01-13)": sum(numero <= 13 for numero in bolas),
                "Altas (14-25)": sum(numero > 13 for numero in bolas),
                "Soma": sum(bolas),
                "Primos": sum(numero in {2, 3, 5, 7, 11, 13, 17, 19, 23} for numero in bolas),
            })
        except (KeyError, TypeError, ValueError):
            continue

    df_limpo = pd.DataFrame(registros)
    if df_limpo.empty:
        raise ValueError("Nenhum concurso válido foi encontrado no arquivo da Lotofácil.")

    df_limpo = df_limpo.sort_values("Concurso", ascending=False).reset_index(drop=True)
    repetidas = []
    for indice in range(len(df_limpo)):
        if indice + 1 < len(df_limpo):
            atual = set(df_limpo.loc[indice, "Dezenas"])
            anterior = set(df_limpo.loc[indice + 1, "Dezenas"])
            repetidas.append(len(atual.intersection(anterior)))
        else:
            repetidas.append(0)
    df_limpo["Repetidas"] = repetidas

    atrasos = {}
    for numero in range(1, 26):
        atraso = 0
        for dezenas in df_limpo["Dezenas"]:
            if numero in dezenas:
                break
            atraso += 1
        atrasos[numero] = atraso
    df_limpo.attrs["atrasos"] = atrasos
    return df_limpo


def gerar_sugestoes_lotofacil(df, df_recente, seed, quantidade_jogos, dezenas_por_jogo):
    frequencias = Counter(
        numero
        for dezenas in df_recente["Dezenas"]
        for numero in dezenas
    )
    atrasos = df.attrs["atrasos"]
    frequencia_maxima = max(frequencias.values(), default=1)
    atraso_maximo = max(atrasos.values(), default=1)
    pesos = np.array([
        1
        + 0.30 * frequencias.get(numero, 0) / frequencia_maxima
        + 0.20 * atrasos.get(numero, 0) / atraso_maximo
        for numero in range(1, 26)
    ], dtype=float)
    probabilidades = pesos / pesos.sum()

    rng = np.random.default_rng(seed)
    sugestoes = []
    jogos_escolhidos = set()
    soma_minima = int(df["Soma"].quantile(0.10))
    soma_maxima = int(df["Soma"].quantile(0.90))

    while len(sugestoes) < quantidade_jogos:
        candidatos = rng.choice(
            np.arange(1, 26),
            size=dezenas_por_jogo,
            replace=False,
            p=probabilidades,
        )
        jogo = sorted(int(numero) for numero in candidatos)
        chave = tuple(jogo)
        pares = sum(numero % 2 == 0 for numero in jogo)
        impares = dezenas_por_jogo - pares
        soma = sum(jogo)
        if chave in jogos_escolhidos:
            continue
        if abs(pares - impares) > 2:
            continue
        if not (soma_minima <= soma <= soma_maxima):
            continue
        jogos_escolhidos.add(chave)
        sugestoes.append(jogo)

    return sugestoes


modo_loteria = st.sidebar.segmented_control(
    "Loteria",
    options=["Mega-Sena", "Lotofácil"],
    default="Mega-Sena",
    key="modo_loteria",
)

if modo_loteria == "Lotofácil":
    st.title("Lotofácil")
    st.caption("Painel histórico para explorar padrões e sugerir jogos.")

    try:
        df_lotofacil = processar_lotofacil(CAMINHO_LOTOFACIL)
    except Exception as erro:
        st.error(f"Erro ao carregar a Lotofácil: {erro}")
        st.stop()

    st.sidebar.header("Parâmetros da Lotofácil")
    qtd_lotofacil = st.sidebar.slider(
        "Quantidade dos últimos sorteios",
        min_value=5,
        max_value=len(df_lotofacil),
        value=min(100, len(df_lotofacil)),
        step=5,
        key="qtd_lotofacil",
    )
    df_loto_recente = df_lotofacil.head(qtd_lotofacil).copy()

    contagem_lotofacil = Counter(
        numero
        for dezenas in df_loto_recente["Dezenas"]
        for numero in dezenas
    )
    frequencia_lotofacil = pd.DataFrame({
        "Dezena": [f"{numero:02d}" for numero in range(1, 26)],
        "Número": list(range(1, 26)),
        "Frequência": [contagem_lotofacil.get(numero, 0) for numero in range(1, 26)],
    })

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Último concurso", f"#{df_lotofacil['Concurso'].iloc[0]}", df_lotofacil["Data"].iloc[0])
    col2.metric("Base carregada", f"{len(df_lotofacil)} concursos")
    col3.metric("Soma média no recorte", f"{df_loto_recente['Soma'].mean():.1f}")
    col4.metric("Repetidas no último sorteio", f"{df_lotofacil['Repetidas'].iloc[0]} dezenas")

    aba_freq, aba_padroes, aba_sugestoes, aba_loto_info = st.tabs([
        "Frequência",
        "Padrões históricos",
        "Sugestões",
        "Probabilidades",
    ])

    with aba_freq:
        st.subheader(f"Frequência nos últimos {qtd_lotofacil} sorteios")
        ranking_lotofacil = frequencia_lotofacil.sort_values(
            ["Frequência", "Dezena"],
            ascending=[False, True],
        )
        st.bar_chart(
            ranking_lotofacil,
            x="Dezena",
            y="Frequência",
            alt=f"Frequência das 25 dezenas nos últimos {qtd_lotofacil} concursos",
        )

        mais, menos = st.columns(2)
        atrasos_lotofacil = pd.DataFrame({
            "Dezena": [f"{numero:02d}" for numero in range(1, 26)],
            "Atraso": [df_lotofacil.attrs["atrasos"][numero] for numero in range(1, 26)],
        })
        mais.dataframe(
            ranking_lotofacil.head(10),
            hide_index=True,
            alt="Dezenas mais frequentes no recorte selecionado",
        )
        menos.dataframe(
            atrasos_lotofacil.sort_values(["Atraso", "Dezena"], ascending=[False, True]).head(10),
            hide_index=True,
            alt="Dezenas com maiores atrasos",
        )

    with aba_padroes:
        st.subheader("Distribuição histórica")
        padroes = st.columns(4)
        padroes[0].metric("Pares médios", f"{df_loto_recente['Pares'].mean():.1f}")
        padroes[1].metric("Ímpares médios", f"{df_loto_recente['Ímpares'].mean():.1f}")
        padroes[2].metric("Baixas médias", f"{df_loto_recente['Baixas (01-13)'].mean():.1f}")
        padroes[3].metric("Repetidas médias", f"{df_loto_recente['Repetidas'].mean():.1f}")

        matriz = np.zeros((5, 5), dtype=int)
        texto = np.empty((5, 5), dtype=object)
        for numero in range(1, 26):
            linha = (numero - 1) // 5
            coluna = (numero - 1) % 5
            matriz[linha, coluna] = contagem_lotofacil.get(numero, 0)
            texto[linha, coluna] = f"{numero:02d}<br>{contagem_lotofacil.get(numero, 0)}x"
        figura = go.Figure(go.Heatmap(
            z=matriz,
            text=texto,
            texttemplate="%{text}",
            textfont={"size": 13},
            colorscale="Teal",
            showscale=True,
        ))
        figura.update_layout(
            template="plotly_white",
            xaxis={"visible": False},
            yaxis={"visible": False, "autorange": "reversed"},
            height=420,
        )
        st.plotly_chart(figura, alt=f"Mapa de frequência das dezenas da Lotofácil nos últimos {qtd_lotofacil} concursos")

    with aba_sugestoes:
        st.warning(
            "Os sorteios são aleatórios. Frequência e atraso são heurísticas históricas "
            "e não aumentam a probabilidade de uma combinação específica."
        )
        controle_qtd, controle_dezenas = st.columns(2)
        qtd_jogos_loto = controle_qtd.number_input(
            "Quantidade de jogos",
            min_value=1,
            max_value=20,
            value=5,
            step=1,
            key="qtd_jogos_loto",
        )
        dezenas_jogo_loto = controle_dezenas.number_input(
            "Dezenas por jogo",
            min_value=15,
            max_value=20,
            value=15,
            step=1,
            key="dezenas_jogo_loto",
        )

        gerar_loto = st.button("Gerar sugestões", type="primary", key="gerar_loto")
        assinatura_loto = (
            len(df_lotofacil),
            int(df_lotofacil["Concurso"].iloc[0]),
            qtd_lotofacil,
            int(qtd_jogos_loto),
            int(dezenas_jogo_loto),
        )
        if gerar_loto:
            st.session_state["loto_sugestoes"] = gerar_sugestoes_lotofacil(
                df_lotofacil,
                df_loto_recente,
                int(df_lotofacil["Concurso"].iloc[0]) + qtd_lotofacil,
                int(qtd_jogos_loto),
                int(dezenas_jogo_loto),
            )
            st.session_state["loto_assinatura"] = assinatura_loto

        jogos_loto = st.session_state.get("loto_sugestoes")
        if jogos_loto and st.session_state.get("loto_assinatura") == assinatura_loto:
            linhas_loto = []
            for indice, jogo in enumerate(jogos_loto, start=1):
                pares = sum(numero % 2 == 0 for numero in jogo)
                linhas_loto.append({
                    "Jogo": f"Jogo {indice}",
                    "Dezenas": " - ".join(f"{numero:02d}" for numero in jogo),
                    "Pares/Ímpares": f"{pares}/{len(jogo) - pares}",
                    "Baixas/Altas": (
                        f"{sum(numero <= 13 for numero in jogo)}/"
                        f"{sum(numero > 13 for numero in jogo)}"
                    ),
                    "Soma": sum(jogo),
                })
            st.dataframe(
                pd.DataFrame(linhas_loto),
                hide_index=True,
                alt="Jogos sugeridos para a Lotofácil",
            )

    with aba_loto_info:
        st.subheader("Probabilidades da Lotofácil")
        dados_loto = []
        total = comb(25, 15)
        for dezenas in range(15, 21):
            cobertas = comb(dezenas, 15)
            dados_loto.append({
                "Dezenas marcadas": dezenas,
                "Combinações de 15 dezenas": f"{cobertas:,}".replace(",", "."),
                "Chance teórica de 15 acertos": f"1 em {round(total / cobertas):,}".replace(",", "."),
            })
        st.dataframe(
            pd.DataFrame(dados_loto),
            hide_index=True,
            alt="Tabela de combinações e probabilidades da Lotofácil",
        )
        st.caption(
            f"Há {total:,} combinações possíveis de 15 dezenas entre 25. "
            "As chances são combinatórias e não mudam com padrões históricos.".replace(",", ".")
        )

    with st.expander("Ver tabela completa dos sorteios"):
        st.dataframe(
            df_loto_recente[
                ["Concurso", "Data", "Dezenas", "Pares", "Ímpares",
                 "Baixas (01-13)", "Altas (14-25)", "Soma", "Repetidas"]
            ],
            hide_index=True,
            alt="Resultados históricos da Lotofácil no recorte selecionado",
        )
    st.stop()


st.title("Mega-Sena")
st.caption("Painel estatístico para explorar resultados e padrões históricos.")


def gerar_sugestoes(df, df_recente, seed, quantidade_jogos, dezenas_por_jogo):
    frequencias = Counter(num for dezenas in df_recente['Dezenas'] for num in dezenas)
    frequencia_maxima = max(frequencias.values(), default=1)
    atrasos = {}
    for num in range(1, 61):
        concursos_com_numero = [
            indice for indice, dezenas in enumerate(df['Dezenas'])
            if num in dezenas
        ]
        atrasos[num] = concursos_com_numero[0] if concursos_com_numero else len(df)

    atraso_maximo = max(max(atrasos.values()), 1)
    pesos = np.array([
        1 + 0.35 * frequencias.get(num, 0) / frequencia_maxima
        + 0.20 * atrasos[num] / atraso_maximo
        for num in range(1, 61)
    ], dtype=float)
    probabilidades = pesos / pesos.sum()

    somas_historicas = df['Soma']
    escala = dezenas_por_jogo / 6
    soma_minima = max(
        dezenas_por_jogo,
        int((somas_historicas.quantile(0.10) - 10) * escala)
    )
    soma_maxima = min(
        dezenas_por_jogo * 60,
        int((somas_historicas.quantile(0.90) + 10) * escala)
    )
    rng = np.random.default_rng(seed)
    sugestoes = []
    jogos_escolhidos = set()

    criterios = [
        (
            int(np.ceil(dezenas_por_jogo / 3)),
            int(np.floor(2 * dezenas_por_jogo / 3)),
            int(np.ceil(dezenas_por_jogo / 3)),
            int(np.floor(2 * dezenas_por_jogo / 3)),
            soma_minima,
            soma_maxima,
            min(6, max(4, int(np.ceil(4 * escala)))),
            min(10, max(4, int(np.ceil(4 * escala)))),
        ),
        (
            int(np.ceil(dezenas_por_jogo / 6)),
            int(np.floor(5 * dezenas_por_jogo / 6)),
            int(np.ceil(dezenas_por_jogo / 6)),
            int(np.floor(5 * dezenas_por_jogo / 6)),
            int(dezenas_por_jogo * 15),
            int(dezenas_por_jogo * 45),
            min(6, max(3, int(np.ceil(3 * escala)))),
            min(10, max(3, int(np.ceil(3 * escala)))),
        ),
        (0, dezenas_por_jogo, 0, dezenas_por_jogo,
         dezenas_por_jogo, dezenas_por_jogo * 60, 1, 1),
    ]

    for pares_min, pares_max, baixos_min, baixos_max, soma_min, soma_max, linhas_min, colunas_min in criterios:
        for _ in range(30000):
            jogo = tuple(sorted(
                int(numero)
                for numero in rng.choice(
                    np.arange(1, 61),
                    size=dezenas_por_jogo,
                    replace=False,
                    p=probabilidades
                )
            ))
            if jogo in jogos_escolhidos:
                continue
            sobreposicao_maxima = int(np.floor(dezenas_por_jogo / 2))
            if any(len(set(jogo) & set(escolhido)) > sobreposicao_maxima for escolhido in sugestoes):
                continue

            pares = sum(numero % 2 == 0 for numero in jogo)
            baixos = sum(numero <= 30 for numero in jogo)
            soma = sum(jogo)
            linhas = len({(numero - 1) // 10 for numero in jogo})
            colunas = len({(numero - 1) % 10 for numero in jogo})
            if not (
                pares_min <= pares <= pares_max
                and baixos_min <= baixos <= baixos_max
                and soma_min <= soma <= soma_max
                and linhas >= linhas_min
                and colunas >= colunas_min
            ):
                continue

            jogos_escolhidos.add(jogo)
            sugestoes.append(jogo)
            if len(sugestoes) == quantidade_jogos:
                return sugestoes

    raise ValueError(
        "Não foi possível gerar a quantidade solicitada de jogos distintos. "
        "Tente reduzir a quantidade de jogos."
    )


def gerar_sugestoes_por_afinidade(df_alvo, duques, ternos, quantidade, seed):
    frequencias = Counter(
        numero
        for dezenas in df_alvo["Dezenas"]
        for numero in dezenas
    )
    frequencia_maxima = max(frequencias.values(), default=1)
    trios_top = ternos.most_common(max(10, quantidade * 3))
    duques_top = duques.most_common(max(10, quantidade * 3))

    sementes = []
    for indice in range(max(len(trios_top), len(duques_top))):
        if indice < len(trios_top):
            combinacao, ocorrencias = trios_top[indice]
            sementes.append(("Terno", combinacao, ocorrencias))
        if indice < len(duques_top):
            combinacao, ocorrencias = duques_top[indice]
            sementes.append(("Duque", combinacao, ocorrencias))

    rng = np.random.default_rng(seed)
    sugestoes = []
    jogos_usados = set()

    for tipo, combinacao, ocorrencias in sementes:
        numeros_disponiveis = np.array(
            [numero for numero in range(1, 61) if numero not in combinacao]
        )
        pesos = np.array([
            1 + frequencias.get(numero, 0) / frequencia_maxima
            for numero in numeros_disponiveis
        ], dtype=float)
        probabilidades = pesos / pesos.sum()

        for _ in range(20):
            complemento = rng.choice(
                numeros_disponiveis,
                size=6 - len(combinacao),
                replace=False,
                p=probabilidades,
            )
            jogo = tuple(sorted((*combinacao, *(int(numero) for numero in complemento))))
            if jogo in jogos_usados:
                continue

            jogos_usados.add(jogo)
            sugestoes.append({
                "Âncora": f"{tipo}: " + " - ".join(f"{numero:02d}" for numero in combinacao),
                "Vezes juntos": ocorrencias,
                "Jogo sugerido": " - ".join(f"{numero:02d}" for numero in jogo),
            })
            break

        if len(sugestoes) == quantidade:
            break

    return sugestoes


def gerar_fechamento(pool, quantidade_jogos, dezenas_por_cartao, acertos_no_grupo, acertos_premio, seed):
    total_resultados = comb(len(pool), acertos_no_grupo)
    resultados = [
        sum(1 << numero for numero in resultado)
        for resultado in combinations(range(len(pool)), acertos_no_grupo)
    ]
    total_cartoes_possiveis = comb(len(pool), dezenas_por_cartao)
    rng = np.random.default_rng(seed)
    limite_candidatos = min(
        total_cartoes_possiveis,
        max(quantidade_jogos, min(1500, 1_000_000 // total_resultados))
    )

    if total_cartoes_possiveis <= limite_candidatos:
        candidatos = list(combinations(range(len(pool)), dezenas_por_cartao))
    else:
        candidatos_set = set()
        while len(candidatos_set) < limite_candidatos:
            candidatos_set.add(tuple(sorted(
                int(indice)
                for indice in rng.choice(
                    len(pool),
                    size=dezenas_por_cartao,
                    replace=False
                )
            )))
        candidatos = sorted(candidatos_set)

    cobertura_candidatos = []
    for candidato in candidatos:
        mascara_cartao = sum(1 << indice for indice in candidato)
        cobertura = 0
        for indice_resultado, mascara_resultado in enumerate(resultados):
            if (mascara_cartao & mascara_resultado).bit_count() >= acertos_premio:
                cobertura |= 1 << indice_resultado
        cobertura_candidatos.append(cobertura)

    melhor_selecao = []
    melhor_cobertura = 0
    melhor_mascara_cobertura = 0
    for _ in range(12):
        selecionados_tentativa = []
        indices_restantes = set(range(len(candidatos)))
        cobertura_atual = 0
        while len(selecionados_tentativa) < quantidade_jogos and indices_restantes:
            melhor_indice = max(
                indices_restantes,
                key=lambda indice: (
                    (cobertura_candidatos[indice] & ~cobertura_atual).bit_count(),
                    cobertura_candidatos[indice].bit_count(),
                    rng.random()
                )
            )
            selecionados_tentativa.append(candidatos[melhor_indice])
            cobertura_atual |= cobertura_candidatos[melhor_indice]
            indices_restantes.remove(melhor_indice)
        if cobertura_atual.bit_count() > melhor_cobertura:
            melhor_selecao = selecionados_tentativa
            melhor_cobertura = cobertura_atual.bit_count()
            melhor_mascara_cobertura = cobertura_atual

    selecionados = melhor_selecao
    cobertura_atual = melhor_mascara_cobertura

    cartoes = [
        tuple(pool[indice] for indice in candidato)
        for candidato in selecionados
    ]
    quantidade_coberta = cobertura_atual.bit_count()
    return cartoes, quantidade_coberta, total_resultados, total_cartoes_possiveis


@st.cache_data
def processar_csv(file):
    df_raw = pd.read_csv(file, sep=";")

    # Normaliza o nome das colunas para minúsculo sem espaços
    df_raw.columns = [str(c).strip().lower() for c in df_raw.columns]

    col_concurso = next((c for c in df_raw.columns if 'concurso' in c), df_raw.columns[0])
    col_data = next((c for c in df_raw.columns if 'data' in c), df_raw.columns[1] if len(df_raw.columns) > 1 else None)
    col_dezenas = next((c for c in df_raw.columns if 'dezena' in c or 'bola' in c or 'resultado' in c), df_raw.columns[-1])

    registros = []
    for idx, row in df_raw.iterrows():
        try:
            valor_dezenas = str(row[col_dezenas]).strip()
            # Extrai todos os números inteiros separados por espaço, hífen ou vírgula
            dezenas = sorted([int(x) for x in re.findall(r'\d+', valor_dezenas)])
            
            if len(dezenas) == 6 and all(1 <= d <= 60 for d in dezenas):
                concurso = int(row[col_concurso]) if pd.notna(row[col_concurso]) else (idx + 1)
                data = str(row[col_data]).strip() if col_data and pd.notna(row[col_data]) else "-"
                registros.append({
                    'Concurso': concurso,
                    'Data': data,
                    'D1': dezenas[0], 'D2': dezenas[1], 'D3': dezenas[2],
                    'D4': dezenas[3], 'D5': dezenas[4], 'D6': dezenas[5],
                    'Dezenas': dezenas
                })
        except Exception:
            continue

    df_limpo = pd.DataFrame(registros)
    if df_limpo.empty:
        raise ValueError("Nenhuma linha válida encontrada. Verifique se o separador está configurado como ';' (ponto e vírgula).")

    # Ordena do concurso mais recente para o mais antigo
    df_limpo = df_limpo.sort_values(by='Concurso', ascending=False).reset_index(drop=True)
    
    # Enriquecimento com métricas por sorteio
    df_limpo['Pares'] = df_limpo['Dezenas'].apply(lambda x: sum(1 for n in x if n % 2 == 0))
    df_limpo['Impares'] = 6 - df_limpo['Pares']
    df_limpo['Soma'] = df_limpo['Dezenas'].apply(sum)
    df_limpo['Baixos (01-30)'] = df_limpo['Dezenas'].apply(lambda x: sum(1 for n in x if n <= 30))
    df_limpo['Altos (31-60)'] = 6 - df_limpo['Baixos (01-30)']
    df_limpo['Primos'] = df_limpo['Dezenas'].apply(lambda x: sum(1 for n in x if n in PRIMOS))
    df_limpo['Fibonacci'] = df_limpo['Dezenas'].apply(lambda x: sum(1 for n in x if n in FIBONACCI))
    df_limpo['Moldura'] = df_limpo['Dezenas'].apply(lambda x: sum(1 for n in x if n in MOLDURA))
    df_limpo['Miolo'] = 6 - df_limpo['Moldura']
    df_limpo['Linhas_Distintas'] = df_limpo['Dezenas'].apply(lambda x: len(set((n - 1) // 10 for n in x)))
    df_limpo['Colunas_Distintas'] = df_limpo['Dezenas'].apply(lambda x: len(set((n - 1) % 10 for n in x)))
    df_limpo['Consecutivos'] = df_limpo['Dezenas'].apply(lambda x: sum(1 for i in range(5) if x[i+1] - x[i] == 1))

    # Cálculo de repetidas em relação ao concurso imediatamente anterior
    repetidas = []
    for i in range(len(df_limpo)):
        if i + 1 < len(df_limpo):
            atual = set(df_limpo.loc[i, 'Dezenas'])
            anterior = set(df_limpo.loc[i + 1, 'Dezenas'])
            repetidas.append(len(atual.intersection(anterior)))
        else:
            repetidas.append(0)
    df_limpo['Repetidas_Anterior'] = repetidas

    return df_limpo

try:
    df = processar_csv(CAMINHO_MEGASENA)
except Exception as e:
    st.error(f"Erro ao ler o arquivo CSV: {e}")
    st.stop()

# --- BARRA LATERAL: PARÂMETROS ---
st.sidebar.header("⚙️ 2. Parâmetros da Análise")
max_sorteios = len(df)
qtd_sorteios = st.sidebar.slider(
    "Quantidade de últimos sorteios (Recorte):",
    min_value=min(5, max_sorteios),
    max_value=max_sorteios,
    value=min(10, max_sorteios),
    step=1
)
top_n_dezenas = st.sidebar.slider(
    "Quantidade de dezenas nos Rankings:",
    min_value=5,
    max_value=30,
    value=10
)

df_recente = df.head(qtd_sorteios).copy()
todas_dezenas_recentes = [num for lista in df_recente['Dezenas'] for num in lista]
contagem_recente = Counter(todas_dezenas_recentes)

freq_df = pd.DataFrame({
    'Dezena': [f"{i:02d}" for i in range(1, 61)],
    'Numero': list(range(1, 61)),
    'Frequencia': [contagem_recente.get(i, 0) for i in range(1, 61)]
})

# --- KPIs SUPERIORES ---
col1, col2, col3, col4 = st.columns(4)
col1.metric("Último Concurso no Arquivo", f"#{df_recente['Concurso'].iloc[0]}", df_recente['Data'].iloc[0])
col2.metric("Base Total Carregada", f"{len(df)} concursos")
col3.metric("Recorte Ativo", f"Últimos {qtd_sorteios} sorteios")
col4.metric("Média de Soma no Recorte", f"{df_recente['Soma'].mean():.1f}", "Teórica: 183.0")

st.divider()

# --- ORGANIZAÇÃO EM ABAS ---
aba1, aba2, aba3, aba4, aba5, aba6, aba_fechamento, aba_info = st.tabs([
    "🔥 Frequência & Rankings",
    "🗺️ Mapa de Calor & Volante",
    "⚖️ Equilíbrio Combinatório",
    "🔄 Ciclo & Atrasos",
    "🤝 Afinidade (Duques & Ternos)",
    "🎯 Sugestões de Jogos",
    "🧩 Fechamento",
    "ℹ️ Informações"
])

# ==============================================================================
# ABA 1: FREQUÊNCIA E RANKINGS
# ==============================================================================
with aba1:
    st.subheader(f"Frequência das Dezenas nos Últimos {qtd_sorteios} Sorteios")
    fig_geral = px.bar(
        freq_df.sort_values(by=['Frequencia', 'Dezena'], ascending=[False, True]),
        x='Dezena', y='Frequencia',
        text='Frequencia',
        color_discrete_sequence=['#0F766E']
    )
    fig_geral.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Dezena",
        yaxis_title="Vezes sorteada",
        showlegend=False
    )
    st.plotly_chart(fig_geral, use_container_width=True)

    st.subheader(f"🏆 Top {top_n_dezenas} Mais e Menos Sorteadas (Recorte de {qtd_sorteios} concursos)")
    c_mais, c_menos = st.columns(2)

    mais_sorteadas = freq_df[['Dezena', 'Frequencia']].sort_values(by=['Frequencia', 'Dezena'], ascending=[False, True]).head(top_n_dezenas)
    menos_sorteadas = freq_df[['Dezena', 'Frequencia']].sort_values(by=['Frequencia', 'Dezena'], ascending=[True, True]).head(top_n_dezenas)

    with c_mais:
        st.markdown(f"**📈 As {top_n_dezenas} que MAIS saíram**")
        st.dataframe(mais_sorteadas, hide_index=True, use_container_width=True)

    with c_menos:
        st.markdown(f"**📉 As {top_n_dezenas} que MENOS saíram (ou zeradas)**")
        st.dataframe(menos_sorteadas, hide_index=True, use_container_width=True)

# ==============================================================================
# ABA 2: MAPA DE CALOR E GEOMETRIA DO VOLANTE
# ==============================================================================
with aba2:
    st.subheader(f"🗺️ Mapa de Calor do Volante 6x10 (Últimos {qtd_sorteios} Sorteios)")
    
    matriz_freq = np.zeros((6, 10), dtype=int)
    matriz_texto = np.empty((6, 10), dtype=object)

    for num in range(1, 61):
        r = (num - 1) // 10
        c = (num - 1) % 10
        f = contagem_recente.get(num, 0)
        matriz_freq[r, c] = f
        matriz_texto[r, c] = f"<b>{num:02d}</b><br>({f}x)"

    paleta_heatmap = ["#E8EEF3", "#C7DAD8", "#9FC3BE", "#70A79F", "#438A81", "#176D65"]
    escala_heatmap = []
    for indice, cor in enumerate(paleta_heatmap):
        escala_heatmap.extend([
            (indice / len(paleta_heatmap), cor),
            ((indice + 1) / len(paleta_heatmap), cor)
        ])
    frequencia_maxima = max(int(matriz_freq.max()), 1)
    frequencias_rotulo = [
        str(round(frequencia_maxima * indice / (len(paleta_heatmap) - 1)))
        for indice in range(len(paleta_heatmap))
    ]
    matriz_niveis = np.minimum(
        (matriz_freq / frequencia_maxima * (len(paleta_heatmap) - 1)).astype(int),
        len(paleta_heatmap) - 1
    )

    fig_heatmap = go.Figure(data=go.Heatmap(
        z=matriz_niveis,
        text=matriz_texto,
        texttemplate="%{text}",
        textfont={"size": 14},
        colorscale=escala_heatmap,
        showscale=True,
        colorbar=dict(
            title="Frequência",
            tickvals=list(range(len(paleta_heatmap))),
            ticktext=frequencias_rotulo
        )
    ))
    fig_heatmap.update_yaxes(
        autorange="reversed",
        tickvals=list(range(6)),
        ticktext=["Linha 1 (01-10)", "Linha 2 (11-20)", "Linha 3 (21-30)", "Linha 4 (31-40)", "Linha 5 (41-50)", "Linha 6 (51-60)"]
    )
    fig_heatmap.update_xaxes(
        tickvals=list(range(10)),
        ticktext=[f"Col {i}" for i in range(1, 11)]
    )
    fig_heatmap.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=420,
        margin=dict(l=20, r=20, t=30, b=20)
    )
    st.plotly_chart(fig_heatmap, use_container_width=True)

    g1, g2, g3 = st.columns(3)
    with g1:
        st.markdown("**🧭 Distribuição por Quadrantes**")
        quads = Counter(get_quadrante(n) for n in todas_dezenas_recentes)
        df_quads = pd.DataFrame(list(quads.items()), columns=['Quadrante', 'Ocorrências']).sort_values('Quadrante')
        fig_q = px.bar(df_quads, x='Quadrante', y='Ocorrências', text='Ocorrências', color='Quadrante')
        fig_q.update_layout(showlegend=False)
        st.plotly_chart(fig_q, use_container_width=True)

    with g2:
        st.markdown("**🖼️ Moldura vs. Miolo**")
        total_moldura = df_recente['Moldura'].sum()
        total_miolo = df_recente['Miolo'].sum()
        fig_mm = px.pie(
            names=['Moldura (28 nums)', 'Miolo (32 nums)'],
            values=[total_moldura, total_miolo],
            hole=0.4,
            color_discrete_sequence=['#0F766E', '#D97706']
        )
        st.plotly_chart(fig_mm, use_container_width=True)

    with g3:
        st.markdown("**📏 Dispersão de Linhas e Colunas Ocupadas**")
        disp_df = pd.DataFrame({
            'Métrica': ['Média de Linhas Distintas (máx 6)', 'Média de Colunas Distintas (máx 6)'],
            'Média no Recorte': [round(df_recente['Linhas_Distintas'].mean(), 2), round(df_recente['Colunas_Distintas'].mean(), 2)]
        })
        st.dataframe(disp_df, hide_index=True, use_container_width=True)
        st.caption("Historicamente, a maioria dos sorteios ocupa entre 4 e 5 linhas e 4 a 5 colunas diferentes.")

# ==============================================================================
# ABA 3: EQUILÍBRIO COMBINATÓRIO E TENDÊNCIAS
# ==============================================================================
with aba3:
    st.subheader(f"⚖️ Padrões Combinatórios nos Últimos {qtd_sorteios} Sorteios")
    
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Proporção Par vs. Ímpar por Sorteio**")
        df_recente['Padrao_PI'] = df_recente.apply(lambda r: f"{r['Pares']}P / {r['Impares']}I", axis=1)
        pi_counts = df_recente['Padrao_PI'].value_counts().reset_index()
        pi_counts.columns = ['Padrão', 'Concursos']
        fig_pi = px.bar(pi_counts, x='Padrão', y='Concursos', text='Concursos', color='Padrão')
        fig_pi.update_layout(showlegend=False)
        st.plotly_chart(fig_pi, use_container_width=True)

    with c2:
        st.markdown("**Baixos (01-30) vs. Altos (31-60) por Sorteio**")
        df_recente['Padrao_BA'] = df_recente.apply(lambda r: f"{r['Baixos (01-30)']}B / {r['Altos (31-60)']}A", axis=1)
        ba_counts = df_recente['Padrao_BA'].value_counts().reset_index()
        ba_counts.columns = ['Padrão', 'Concursos']
        fig_ba = px.bar(ba_counts, x='Padrão', y='Concursos', text='Concursos', color='Padrão')
        fig_ba.update_layout(showlegend=False)
        st.plotly_chart(fig_ba, use_container_width=True)

    st.markdown("**➕ Evolução da Soma das 6 Dezenas (Faixa Ideal Histórica: 140 a 225)**")
    fig_soma = px.line(df_recente.sort_values('Concurso'), x='Concurso', y='Soma', markers=True)
    fig_soma.add_hrect(y0=140, y1=225, fillcolor="green", opacity=0.1, line_width=0, annotation_text="Zona de 70% dos sorteios (140-225)")
    fig_soma.add_hline(y=183, line_dash="dash", line_color="red", annotation_text="Média Teórica (183)")
    st.plotly_chart(fig_soma, use_container_width=True)

    st.markdown("**🔢 Ocorrências Especiais no Recorte**")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Média de Primos / Jogo", f"{df_recente['Primos'].mean():.2f}")
    m2.metric("Média de Fibonacci / Jogo", f"{df_recente['Fibonacci'].mean():.2f}")
    m3.metric("Jogos c/ Sequência (ex: 27-28)", f"{(df_recente['Consecutivos'] > 0).sum()} de {qtd_sorteios}")
    m4.metric("Jogos c/ Repetição do Anterior", f"{(df_recente['Repetidas_Anterior'] > 0).sum()} de {qtd_sorteios}")

# ==============================================================================
# ABA 4: RASTREADOR DE CICLO E ATRASOS
# ==============================================================================
with aba4:
    st.subheader("🔄 Rastreador de Ciclo das Dezenas (Base Completa)")
    st.caption("Um ciclo fecha quando todas as 60 dezenas são sorteadas ao menos uma vez.")

    df_cronologico = df.sort_values('Concurso', ascending=True).reset_index(drop=True)
    ciclos_historico = []
    vistas_no_ciclo = set()
    dezenas_ultimo_ciclo = set()
    ciclo_fechado_no_ultimo_concurso = False
    inicio_ciclo = df_cronologico.loc[0, 'Concurso']
    num_ciclo = 1

    for idx, row in df_cronologico.iterrows():
        vistas_no_ciclo.update(row['Dezenas'])
        if len(vistas_no_ciclo) == 60:
            fim_ciclo = row['Concurso']
            duracao = fim_ciclo - inicio_ciclo + 1
            ciclos_historico.append({
                'Ciclo': num_ciclo,
                'Início': inicio_ciclo,
                'Fim': fim_ciclo,
                'Duração (Concursos)': duracao
            })
            num_ciclo += 1
            dezenas_ultimo_ciclo = vistas_no_ciclo.copy()
            ciclo_fechado_no_ultimo_concurso = idx == len(df_cronologico) - 1
            vistas_no_ciclo = set()
            if idx + 1 < len(df_cronologico):
                inicio_ciclo = df_cronologico.loc[idx + 1, 'Concurso']

    dezenas_sorteadas_ciclo = sorted(
        dezenas_ultimo_ciclo if ciclo_fechado_no_ultimo_concurso else vistas_no_ciclo
    )
    faltam_no_ciclo = sorted(list(set(range(1, 61)) - vistas_no_ciclo))
    concursos_ciclo_atual = df_cronologico['Concurso'].iloc[-1] - inicio_ciclo + 1 if len(vistas_no_ciclo) > 0 else 0

    col_c1, col_c2, col_c3 = st.columns(3)
    col_c1.metric("Ciclo Atual", f"Ciclo #{num_ciclo}", f"Iniciado no conc. #{inicio_ciclo}")
    col_c2.metric("Progresso do Ciclo Atual", f"{len(vistas_no_ciclo)} / 60 dezenas", f"{concursos_ciclo_atual} concursos decorridos")
    media_duracao = np.mean([c['Duração (Concursos)'] for c in ciclos_historico]) if ciclos_historico else 0
    col_c3.metric("Duração Média Histórica", f"{media_duracao:.1f} concursos", f"{len(ciclos_historico)} ciclos fechados")

    if faltam_no_ciclo:
        st.warning(f"**Dezenas que FALTAM para fechar o Ciclo #{num_ciclo} ({len(faltam_no_ciclo)} números):** " + ", ".join(f"{n:02d}" for n in faltam_no_ciclo))
    else:
        st.success("O ciclo acabou de fechar no último concurso!")

    titulo_dezenas_ciclo = (
        "Dezenas sorteadas no ciclo recém-fechado"
        if ciclo_fechado_no_ultimo_concurso
        else "Dezenas que já saíram neste ciclo"
    )
    st.success(
        f"**{titulo_dezenas_ciclo} ({len(dezenas_sorteadas_ciclo)} números):** "
        + (", ".join(f"{dezena:02d}" for dezena in dezenas_sorteadas_ciclo)
           or "Nenhuma dezena sorteada ainda.")
    )

    st.divider()
    st.subheader("⏳ Ranking Geral de Atraso (Latência Atual)")
    atrasos = []
    for num in range(1, 61):
        idx = df[df['Dezenas'].apply(lambda x: num in x)].index
        atraso = int(idx[0]) if len(idx) > 0 else len(df)
        atrasos.append({'Dezena': f"{num:02d}", 'Concursos em Atraso': atraso})
    
    df_atraso = pd.DataFrame(atrasos).sort_values(by=['Concursos em Atraso', 'Dezena'], ascending=[False, True])
    st.dataframe(df_atraso.head(top_n_dezenas), hide_index=True, use_container_width=True)

# ==============================================================================
# ABA 5: AFINIDADE (DUQUES E TERNOS)
# ==============================================================================
with aba5:
    st.subheader("🤝 Análise de Coocorrência (Duques e Ternos Mais Frequentes)")
    escopo_afinidade = st.radio(
        "Selecione a base para calcular duques e ternos:",
        options=[f"Apenas os últimos {qtd_sorteios} sorteios", f"Toda a base histórica ({len(df)} sorteios)"],
        horizontal=True
    )

    df_alvo = df_recente if "últimos" in escopo_afinidade else df

    duques = Counter()
    ternos = Counter()
    duques_consecutivos = Counter()
    ternos_consecutivos = Counter()

    for dezenas in df_alvo['Dezenas']:
        duques.update(combinations(dezenas, 2))
        ternos.update(combinations(dezenas, 3))
        duques_consecutivos.update(
            (dezenas[indice], dezenas[indice + 1])
            for indice in range(len(dezenas) - 1)
            if dezenas[indice + 1] == dezenas[indice] + 1
        )
        ternos_consecutivos.update(
            (dezenas[indice], dezenas[indice + 1], dezenas[indice + 2])
            for indice in range(len(dezenas) - 2)
            if dezenas[indice + 1] == dezenas[indice] + 1
            and dezenas[indice + 2] == dezenas[indice + 1] + 1
        )

    col_d, col_t = st.columns(2)
    with col_d:
        st.markdown(f"**👯 Top {top_n_dezenas} Duques (Pares) Mais Sorteados**")
        df_duques = pd.DataFrame([
            {'Duque': f"{d[0]:02d} - {d[1]:02d}", 'Vezes Juntos': count}
            for d, count in duques.most_common(top_n_dezenas)
        ])
        st.dataframe(df_duques, hide_index=True, use_container_width=True)

    with col_t:
        st.markdown(f"**👨‍👩‍👦 Top {top_n_dezenas} Ternos (Trios) Mais Sorteados**")
        df_ternos = pd.DataFrame([
            {'Terno': f"{t[0]:02d} - {t[1]:02d} - {t[2]:02d}", 'Vezes Juntos': count}
            for t, count in ternos.most_common(top_n_dezenas)
        ])
        st.dataframe(df_ternos, hide_index=True, use_container_width=True)

    st.subheader("🔢 Sequências de números consecutivos")
    st.caption(
        "Aqui aparecem apenas duplas consecutivas (como 21–22) e trios consecutivos "
        "(como 21–22–23). A análise acima também inclui números não consecutivos."
    )
    col_seq_d, col_seq_t = st.columns(2)
    with col_seq_d:
        st.markdown(f"**Top {top_n_dezenas} duplas consecutivas**")
        df_duques_consecutivos = pd.DataFrame([
            {
                "Sequência": f"{duque[0]:02d} - {duque[1]:02d}",
                "Concursos": ocorrencias,
            }
            for duque, ocorrencias in duques_consecutivos.most_common(top_n_dezenas)
        ])
        st.dataframe(
            df_duques_consecutivos,
            hide_index=True,
            use_container_width=True,
            alt="Duplas consecutivas mais frequentes na base selecionada",
        )

    with col_seq_t:
        st.markdown(f"**Top {top_n_dezenas} trios consecutivos**")
        df_ternos_consecutivos = pd.DataFrame([
            {
                "Sequência": f"{terno[0]:02d} - {terno[1]:02d} - {terno[2]:02d}",
                "Concursos": ocorrencias,
            }
            for terno, ocorrencias in ternos_consecutivos.most_common(top_n_dezenas)
        ])
        st.dataframe(
            df_ternos_consecutivos,
            hide_index=True,
            use_container_width=True,
            alt="Trios consecutivos mais frequentes na base selecionada",
        )

    st.subheader("🎲 Sugestões experimentais com duques e ternos")
    st.caption(
        "Cada jogo inclui uma das combinações mais frequentes da base selecionada; "
        "as dezenas restantes são sorteadas com pesos leves pela frequência individual."
    )
    st.warning(
        "Isso é apenas uma curiosidade estatística, não uma previsão. Em um sorteio "
        "justo, cada combinação de seis dezenas tem a mesma chance: 1 em 50.063.860."
    )
    quantidade_sugestoes_afinidade = st.slider(
        "Quantidade de sugestões",
        min_value=1,
        max_value=10,
        value=5,
        key="quantidade_sugestoes_afinidade",
    )
    sugestoes_afinidade = gerar_sugestoes_por_afinidade(
        df_alvo,
        duques,
        ternos,
        quantidade_sugestoes_afinidade,
        seed=int(df_alvo["Concurso"].iloc[0]) + len(df_alvo),
    )
    st.dataframe(
        pd.DataFrame(sugestoes_afinidade),
        hide_index=True,
        use_container_width=True,
        alt="Jogos experimentais ancorados em duques e ternos frequentes",
    )

# ==============================================================================
# ABA 6: SUGESTÕES DE JOGOS
# ==============================================================================
with aba6:
    st.subheader("🎯 Sugestões de jogos")
    st.caption(
        "As sugestões usam frequência e atraso como pesos leves, além de equilíbrio "
        "par/ímpar, baixos/altos, soma histórica e distribuição pelo volante. "
        "Os cartões são variados para compartilhar no máximo metade das dezenas entre si."
    )
    st.warning(
        "Estas regras são apenas heurísticas de organização. Sorteios são aleatórios: "
        "nenhuma combinação tem maior chance de ser sorteada. Um jogo simples de 6 "
        "dezenas tem chance de 1 em 50.063.860; cartões com mais dezenas representam "
        "várias combinações de seis dezenas."
    )

    controle_jogos, controle_dezenas = st.columns(2)
    quantidade_jogos = controle_jogos.number_input(
        "Quantidade de jogos",
        min_value=1,
        max_value=20,
        value=5,
        step=1,
        key="quantidade_jogos_sugeridos"
    )
    dezenas_por_jogo = controle_dezenas.number_input(
        "Dezenas por cartão",
        min_value=6,
        max_value=20,
        value=6,
        step=1,
        key="dezenas_por_jogo_sugerido",
        help="A Mega-Sena permite marcar de 6 a 20 dezenas por cartão."
    )

    assinatura_sugestoes = (
        len(df),
        int(df['Concurso'].iloc[0]),
        str(df['Data'].iloc[0]),
        qtd_sorteios,
        int(quantidade_jogos),
        int(dezenas_por_jogo)
    )
    if "assinatura_sugestoes" not in st.session_state:
        st.session_state["assinatura_sugestoes"] = None
    if "semente_sugestoes" not in st.session_state:
        st.session_state["semente_sugestoes"] = 0

    gerar_novamente = st.button("Gerar outras sugestões", key="gerar_sugestoes")
    if gerar_novamente:
        st.session_state["semente_sugestoes"] += 1

    if (
        st.session_state["assinatura_sugestoes"] != assinatura_sugestoes
        or gerar_novamente
    ):
        semente = int(df['Concurso'].iloc[0]) + qtd_sorteios + st.session_state["semente_sugestoes"]
        try:
            st.session_state["jogos_sugeridos"] = gerar_sugestoes(
                df,
                df_recente,
                semente,
                int(quantidade_jogos),
                int(dezenas_por_jogo)
            )
        except ValueError as erro:
            st.error(str(erro))
        else:
            st.session_state["assinatura_sugestoes"] = assinatura_sugestoes

    if st.session_state["assinatura_sugestoes"] == assinatura_sugestoes:
        linhas_sugestoes = []
        for indice, jogo in enumerate(st.session_state["jogos_sugeridos"], start=1):
            linhas_sugestoes.append({
                "Jogo": f"Jogo {indice}",
                "Dezenas": " - ".join(f"{numero:02d}" for numero in jogo),
                "Pares/Ímpares": f"{sum(numero % 2 == 0 for numero in jogo)}/{sum(numero % 2 != 0 for numero in jogo)}",
                "Baixos/Altos": f"{sum(numero <= 30 for numero in jogo)}/{sum(numero > 30 for numero in jogo)}",
                "Soma": sum(jogo),
                "Primos": sum(numero in PRIMOS for numero in jogo),
                "Moldura": sum(numero in MOLDURA for numero in jogo),
                "Linhas": len({(numero - 1) // 10 for numero in jogo}),
                "Colunas": len({(numero - 1) % 10 for numero in jogo}),
            })

        st.dataframe(
            pd.DataFrame(linhas_sugestoes),
            hide_index=True,
            use_container_width=True
        )

# ==============================================================================
# ABA: FECHAMENTO REDUZIDO
# ==============================================================================
with aba_fechamento:
    st.subheader("🧩 Fechamento reduzido")
    st.write(
        "Monte cartões a partir de um grupo de dezenas e reduza a quantidade de "
        "combinações em relação a jogar o grupo completo em um único cartão. "
        "A cobertura é calculada para o conjunto de cartões gerado."
    )
    st.info(
        "O grupo é formado pelas dezenas mais frequentes no recorte selecionado. "
        "A cobertura informada considera exatamente a quantidade de acertos dentro "
        "desse grupo e o prêmio escolhido; não garante prêmio se essa condição não ocorrer."
    )

    with st.form("form_fechamento"):
        col_grupo, col_cartoes, col_tamanho = st.columns(3)
        quantidade_dezenas_grupo = col_grupo.number_input(
            "Dezenas no grupo analisado",
            min_value=6,
            max_value=20,
            value=10,
            step=1,
            help="O grupo será composto pelas dezenas mais frequentes nos últimos sorteios selecionados."
        )
        quantidade_cartoes = col_cartoes.number_input(
            "Quantidade de cartões",
            min_value=1,
            max_value=50,
            value=15,
            step=1
        )
        dezenas_por_cartao_fechamento = col_tamanho.number_input(
            "Dezenas por cartão",
            min_value=6,
            max_value=20,
            value=6,
            step=1
        )

        col_premio, col_acertos = st.columns(2)
        premio_fechamento = col_premio.selectbox(
            "Prêmio que deseja cobrir",
            options=["Quadra", "Quina", "Sena"]
        )
        acertos_no_grupo = col_acertos.selectbox(
            "Acertos considerados dentro do grupo",
            options=[4, 5, 6],
            index=1,
            format_func=lambda quantidade: f"{quantidade} dezenas"
        )
        gerar_fechamento_button = st.form_submit_button(
            "Gerar fechamento",
            type="primary"
        )

    acertos_premio = {"Quadra": 4, "Quina": 5, "Sena": 6}[premio_fechamento]
    assinatura_fechamento = (
        len(df),
        int(df["Concurso"].iloc[0]),
        str(df["Data"].iloc[0]),
        qtd_sorteios,
        int(quantidade_dezenas_grupo),
        int(quantidade_cartoes),
        int(dezenas_por_cartao_fechamento),
        int(acertos_no_grupo),
        acertos_premio
    )

    if gerar_fechamento_button:
        if dezenas_por_cartao_fechamento > quantidade_dezenas_grupo:
            st.error("As dezenas por cartão não podem exceder o tamanho do grupo analisado.")
        elif quantidade_cartoes > comb(quantidade_dezenas_grupo, dezenas_por_cartao_fechamento):
            st.error(
                "A quantidade de cartões excede o número de cartões distintos possíveis "
                "com esse tamanho de grupo."
            )
        elif acertos_no_grupo > quantidade_dezenas_grupo:
            st.error("A quantidade de acertos considerada não pode exceder o tamanho do grupo.")
        elif acertos_no_grupo < acertos_premio:
            st.error(
                f"Para cobrir {premio_fechamento.lower()}, escolha pelo menos "
                f"{acertos_premio} acertos dentro do grupo."
            )
        else:
            grupo = (
                freq_df.sort_values(
                    ["Frequencia", "Numero"],
                    ascending=[False, True]
                )
                .head(int(quantidade_dezenas_grupo))["Numero"]
                .astype(int)
                .sort_values()
                .tolist()
            )
            seed_fechamento = (
                int(df["Concurso"].iloc[0])
                + qtd_sorteios
                + int(quantidade_dezenas_grupo) * 100
                + int(quantidade_cartoes) * 10
                + int(dezenas_por_cartao_fechamento)
                + int(acertos_no_grupo)
            )
            cartoes, cobertos, total_resultados, total_cartoes_possiveis = gerar_fechamento(
                grupo,
                int(quantidade_cartoes),
                int(dezenas_por_cartao_fechamento),
                int(acertos_no_grupo),
                acertos_premio,
                seed_fechamento
            )
            st.session_state["resultado_fechamento"] = {
                "assinatura": assinatura_fechamento,
                "grupo": grupo,
                "cartoes": cartoes,
                "cobertos": cobertos,
                "total_resultados": total_resultados,
                "total_cartoes_possiveis": total_cartoes_possiveis
            }

    resultado_fechamento = st.session_state.get("resultado_fechamento")
    if resultado_fechamento and resultado_fechamento["assinatura"] == assinatura_fechamento:
        grupo = resultado_fechamento["grupo"]
        cartoes = resultado_fechamento["cartoes"]
        cobertos = resultado_fechamento["cobertos"]
        total_resultados = resultado_fechamento["total_resultados"]
        total_cartoes_possiveis = resultado_fechamento["total_cartoes_possiveis"]
        cobertura_pct = 100 * cobertos / total_resultados
        linhas_completas = len(cartoes) * comb(int(dezenas_por_cartao_fechamento), 6)
        linhas_grupo_completo = comb(int(quantidade_dezenas_grupo), 6)
        reducao_pct = 100 * (1 - linhas_completas / linhas_grupo_completo)

        metrica_cobertura, metrica_reducao, metrica_combinacoes = st.columns(3)
        metrica_cobertura.metric(
            "Cobertura dos resultados possíveis",
            f"{cobertos:,} / {total_resultados:,}".replace(",", "."),
            f"{cobertura_pct:.2f}%"
        )
        metrica_reducao.metric(
            "Redução de combinações",
            f"{reducao_pct:.2f}%",
            f"{linhas_completas:,} linhas simples equivalentes".replace(",", ".")
        )
        metrica_combinacoes.metric(
            "Cartões gerados",
            f"{len(cartoes)}",
            f"{total_cartoes_possiveis:,} cartões distintos possíveis".replace(",", ".")
        )

        if cobertos == total_resultados:
            st.success(
                f"Fechamento completo: se exatamente {acertos_no_grupo} das dezenas sorteadas "
                f"estiverem no grupo exibido, ao menos um cartão terá {acertos_premio} acertos "
                f"({premio_fechamento.lower()})."
            )
        else:
            st.warning(
                f"Este fechamento cobre {cobertura_pct:.2f}% dos cenários em que exatamente "
                f"{acertos_no_grupo} dezenas sorteadas estão no grupo. Não há garantia para "
                f"os cenários restantes."
            )

        st.markdown(
            "**Grupo analisado:** "
            + ", ".join(f"{dezena:02d}" for dezena in grupo)
        )
        st.dataframe(
            pd.DataFrame([
                {
                    "Cartão": f"Cartão {indice}",
                    "Dezenas": " - ".join(f"{dezena:02d}" for dezena in cartao)
                }
                for indice, cartao in enumerate(cartoes, start=1)
            ]),
            hide_index=True,
            use_container_width=True
        )

# ==============================================================================
# ABA DE INFORMAÇÕES: PREÇOS E PROBABILIDADES
# ==============================================================================
with aba_info:
    st.subheader("ℹ️ Preços e probabilidades da Mega-Sena")
    st.write(
        "A tabela mostra o valor de uma aposta simples por cartão e a probabilidade "
        "de acertar as seis dezenas (Sena). Marcar mais dezenas cobre várias "
        "combinações de seis números."
    )

    total_combinacoes = comb(60, 6)
    preco_aposta_simples = 6.00
    dados_probabilidade = []
    for quantidade in range(6, 21):
        combinacoes_cobertas = comb(quantidade, 6)
        denominador = round(total_combinacoes / combinacoes_cobertas)
        valor = preco_aposta_simples * combinacoes_cobertas
        dados_probabilidade.append({
            "Dezenas no cartão": quantidade,
            "Combinações de 6 dezenas": f"{combinacoes_cobertas:,}".replace(",", "."),
            "Valor da aposta": f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
            "Chance de acertar a Sena": f"1 em {denominador:,}".replace(",", "."),
        })

    st.dataframe(
        pd.DataFrame(dados_probabilidade),
        hide_index=True,
        use_container_width=True
    )
    st.caption(
        "As probabilidades são combinatórias: chance = combinações cobertas pelo "
        "cartão ÷ 50.063.860 combinações possíveis. Os valores usam a aposta mínima "
        "de R$ 6,00 por combinação, conforme a página oficial consultada em "
        "26/11/2026. Confirme o preço vigente antes de apostar."
    )
    st.markdown(
        "Fonte: [Mega-Sena — Loterias CAIXA](https://loterias.caixa.gov.br/Paginas/Mega-Sena.aspx)"
    )

# --- TABELA DE DADOS BRUTOS E MÉTRICAS ---
with st.expander("📋 Ver Tabela Completa com Todas as Métricas Calculadas"):
    st.dataframe(
        df_recente[[
            'Concurso', 'Data', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6',
            'Pares', 'Impares', 'Soma', 'Baixos (01-30)', 'Altos (31-60)',
            'Moldura', 'Miolo', 'Primos', 'Fibonacci', 'Consecutivos', 'Repetidas_Anterior'
        ]],
        hide_index=True,
        use_container_width=True
    )
