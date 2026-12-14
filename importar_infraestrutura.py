from pathlib import Path

import pandas as pd
import psycopg2

from psycopg2.extras import execute_values

from config import (
    DB_HOST,
    DB_NAME,
    DB_USER,
    DB_PASSWORD,
    DB_PORT,
    ESTADOS
)


BASE_DIR = Path(__file__).resolve().parent

ARQUIVO_CSV = BASE_DIR / "Tabela_Escola_2025_V2.csv"

TAMANHO_PAGINA = 10000

ANO_CENSO = 2025


MAPEAMENTO = {
    "IN_INTERNET": "in_internet",
    "IN_BIBLIOTECA": "in_biblioteca",
    "IN_LABORATORIO_INFORMATICA": "in_laboratorio_informatica",
    "IN_QUADRA_ESPORTES": "in_quadra_esportes",
    "IN_ACESSIBILIDADE_INEXISTENTE": "in_acessibilidade",
    "IN_AGUA_POTAVEL": "in_agua_potavel",
    "IN_ESGOTO_INEXISTENTE": "in_esgoto_inexistente"
}


COLUNAS_CSV = [
    "CO_ENTIDADE",
    "NU_ANO_CENSO",
    "SG_UF"
]

for coluna in MAPEAMENTO.keys():
    COLUNAS_CSV.append(coluna)


COLUNAS_BANCO = list(MAPEAMENTO.values())


SQL_ATUALIZAR = """
    UPDATE tb_instituicao_ensino AS instituicao
    SET
        in_internet = dados.in_internet::INTEGER,
        in_biblioteca = dados.in_biblioteca::INTEGER,
        in_laboratorio_informatica =
            dados.in_laboratorio_informatica::INTEGER,
        in_quadra_esportes = dados.in_quadra_esportes::INTEGER,
        in_acessibilidade = dados.in_acessibilidade::INTEGER,
        in_agua_potavel = dados.in_agua_potavel::INTEGER,
        in_esgoto_inexistente =
            dados.in_esgoto_inexistente::INTEGER
    FROM (
        VALUES %s
    ) AS dados (
        co_entidade,
        in_internet,
        in_biblioteca,
        in_laboratorio_informatica,
        in_quadra_esportes,
        in_acessibilidade,
        in_agua_potavel,
        in_esgoto_inexistente
    )
    WHERE instituicao.co_entidade = dados.co_entidade::BIGINT
        AND instituicao.nu_ano_censo = 2025
        AND instituicao.deleted_at IS NULL
"""


def conectar_banco():

    conexao = psycopg2.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        port=DB_PORT
    )

    return conexao


def verificar_arquivo_csv():

    if not ARQUIVO_CSV.exists():
        raise FileNotFoundError(
            f"Arquivo CSV não encontrado: {ARQUIVO_CSV}"
        )

    cabecalho = pd.read_csv(
        ARQUIVO_CSV,
        sep=";",
        encoding="latin1",
        nrows=0
    )

    colunas_existentes = list(cabecalho.columns)

    colunas_faltantes = []

    for coluna in COLUNAS_CSV:

        if coluna not in colunas_existentes:
            colunas_faltantes.append(coluna)

    if colunas_faltantes:

        raise ValueError(
            f"Colunas ausentes no arquivo CSV: "
            f"{colunas_faltantes}"
        )


def criar_colunas_infraestrutura(cursor):

    for coluna in COLUNAS_BANCO:

        comando_sql = f"""
            ALTER TABLE tb_instituicao_ensino
            ADD COLUMN IF NOT EXISTS {coluna} INTEGER
            CHECK ({coluna} IN (0, 1))
        """

        cursor.execute(comando_sql)


def filtrar_instituicoes(pagina):

    anos_censo = pd.to_numeric(
        pagina["NU_ANO_CENSO"],
        errors="raise"
    )

    siglas_estados = (
        pagina["SG_UF"]
        .str.strip()
        .str.upper()
    )

    filtro_ano = anos_censo == ANO_CENSO

    filtro_estados = siglas_estados.isin(ESTADOS)

    filtro_instituicoes = filtro_ano & filtro_estados

    pagina_filtrada = pagina.loc[
        filtro_instituicoes
    ].copy()

    return pagina_filtrada


def converter_codigo_entidade(pagina):

    codigos_entidades = pd.to_numeric(
        pagina["CO_ENTIDADE"],
        errors="raise"
    )

    codigos_entidades = codigos_entidades.astype("Int64")

    existem_codigos_ausentes = (
        codigos_entidades.isna().any()
    )

    if existem_codigos_ausentes:

        raise ValueError(
            "Existem instituições sem código de entidade."
        )

    pagina["CO_ENTIDADE"] = codigos_entidades

    return pagina


def validar_indicador(coluna, valores):

    valores_informados = valores.dropna()

    valores_validos = valores_informados.isin([0, 1])

    todos_valores_validos = valores_validos.all()

    if not todos_valores_validos:

        raise ValueError(
            f"A coluna {coluna} possui valores "
            f"diferentes de 0 ou 1."
        )


def converter_indicadores_infraestrutura(pagina):

    for coluna in MAPEAMENTO.keys():

        valores = pd.to_numeric(
            pagina[coluna],
            errors="raise"
        )

        valores = valores.astype("Int64")

        validar_indicador(coluna, valores)

        if coluna == "IN_ACESSIBILIDADE_INEXISTENTE":

            valores = 1 - valores

        pagina[coluna] = valores

    return pagina


def renomear_colunas(pagina):

    pagina_renomeada = pagina.rename(
        columns=MAPEAMENTO
    )

    return pagina_renomeada


def remover_instituicoes_duplicadas(pagina):

    pagina_sem_duplicatas = pagina.drop_duplicates(
        subset=["CO_ENTIDADE"],
        keep="last"
    )

    return pagina_sem_duplicatas


def converter_valor_para_banco(valor):

    if pd.isna(valor):
        return None

    return int(valor)


def converter_pagina_em_registros(pagina):

    colunas_selecionadas = ["CO_ENTIDADE"]

    for coluna in COLUNAS_BANCO:
        colunas_selecionadas.append(coluna)

    dados = pagina[colunas_selecionadas]

    registros = []

    for linha in dados.itertuples(index=False, name=None):

        valores_registro = []

        for valor in linha:

            valor_convertido = converter_valor_para_banco(
                valor
            )

            valores_registro.append(valor_convertido)

        registro = tuple(valores_registro)

        registros.append(registro)

    return registros


def preparar_pagina(pagina):

    pagina = filtrar_instituicoes(pagina)

    if pagina.empty:
        return []

    pagina = converter_codigo_entidade(pagina)

    pagina = converter_indicadores_infraestrutura(
        pagina
    )

    pagina = renomear_colunas(pagina)

    pagina = remover_instituicoes_duplicadas(pagina)

    registros = converter_pagina_em_registros(pagina)

    return registros


def ler_paginas_csv():

    paginas = pd.read_csv(
        ARQUIVO_CSV,
        sep=";",
        encoding="latin1",
        usecols=COLUNAS_CSV,
        dtype="string",
        chunksize=TAMANHO_PAGINA
    )

    return paginas


def atualizar_instituicoes(cursor, registros):

    if not registros:
        return 0

    execute_values(
        cursor,
        SQL_ATUALIZAR,
        registros,
        page_size=TAMANHO_PAGINA
    )

    quantidade_atualizada = cursor.rowcount

    return quantidade_atualizada


def contar_instituicoes_sem_internet_informada(cursor):

    comando_sql = """
        SELECT COUNT(*)
        FROM tb_instituicao_ensino
        WHERE nu_ano_censo = %s
            AND deleted_at IS NULL
            AND in_internet IS NULL
    """

    cursor.execute(
        comando_sql,
        (ANO_CENSO,)
    )

    resultado = cursor.fetchone()

    quantidade = resultado[0]

    return quantidade


def exibir_resultado_pagina(
    numero_pagina,
    quantidade_registros,
    quantidade_atualizada
):

    print(f"Página: {numero_pagina}")

    print(
        f"Registros elegíveis: {quantidade_registros}"
    )

    print(
        f"Instituições atualizadas: {quantidade_atualizada}"
    )

    print("-" * 50)


def exibir_resultado_importacao(
    total_registros,
    total_atualizadas,
    total_sem_internet_informada
):

    total_sem_vinculo = (
        total_registros - total_atualizadas
    )

    print("\n" + "=" * 50)

    print("IMPORTAÇÃO DE INFRAESTRUTURA CONCLUÍDA")

    print("=" * 50)

    print(
        f"Total de registros elegíveis: "
        f"{total_registros}"
    )

    print(
        f"Total de instituições atualizadas: "
        f"{total_atualizadas}"
    )

    print(
        f"Total de registros sem vínculo ativo: "
        f"{total_sem_vinculo}"
    )

    print(
        f"Instituições com internet não informada: "
        f"{total_sem_internet_informada}"
    )

    print("=" * 50)


def importar_csv():

    print("Iniciando importação de infraestrutura...")

    verificar_arquivo_csv()

    conexao = conectar_banco()

    cursor = None

    total_registros = 0

    total_atualizadas = 0

    total_sem_internet_informada = 0

    try:

        cursor = conexao.cursor()

        criar_colunas_infraestrutura(cursor)

        paginas = ler_paginas_csv()

        numero_pagina = 0

        for pagina in paginas:

            numero_pagina += 1

            registros = preparar_pagina(pagina)

            if not registros:

                print(
                    f"Página {numero_pagina}: "
                    f"nenhum registro elegível."
                )

                continue

            quantidade_registros = len(registros)

            quantidade_atualizada = atualizar_instituicoes(
                cursor,
                registros
            )

            total_registros += quantidade_registros

            total_atualizadas += quantidade_atualizada

            exibir_resultado_pagina(
                numero_pagina,
                quantidade_registros,
                quantidade_atualizada
            )

        total_sem_internet_informada = (
            contar_instituicoes_sem_internet_informada(
                cursor
            )
        )

        conexao.commit()

        exibir_resultado_importacao(
            total_registros,
            total_atualizadas,
            total_sem_internet_informada
        )

    except Exception as erro:

        conexao.rollback()

        print(f"Erro durante a importação: {erro}")

        print("As alterações foram desfeitas.")

        raise

    finally:

        if cursor is not None:
            cursor.close()

        conexao.close()

        print("Conexão com PostgreSQL encerrada.")


if __name__ == "__main__":

    importar_csv()