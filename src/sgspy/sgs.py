from datetime import datetime
from urllib.parse import quote

import pandas as pd
import requests


def _normalizar_series(
    series: int | list[int] | dict[str, int],
) -> tuple[list[int], dict[str, int] | None]:
    """Valida e normaliza os identificadores das séries solicitadas.

    Parameters
    ----------
    series : int, list of int, or dict of str to int
        Um código, uma lista de códigos ou um mapeamento de nomes para códigos.

    Returns
    -------
    codes : list of int
        Códigos na ordem solicitada.
    names : dict of str to int or None
        Mapeamento original de nomes para códigos, se fornecido.

    Raises
    ------
    TypeError
        Se `series`, os nomes ou os códigos tiverem tipos inválidos.
    ValueError
        Se a entrada estiver vazia, contiver códigos não positivos ou códigos
        repetidos.
    """
    if isinstance(series, bool):
        raise TypeError("series deve ser int, list[int] ou dict[str, int].")

    names = None
    if isinstance(series, int):
        codes = [series]
    elif isinstance(series, list):
        codes = series.copy()
    elif isinstance(series, dict):
        if any(not isinstance(name, str) or not name.strip() for name in series):
            raise TypeError("As chaves de series devem ser nomes não vazios.")
        names = series.copy()
        codes = list(names.values())
    else:
        raise TypeError("series deve ser int, list[int] ou dict[str, int].")

    if not codes:
        raise ValueError("Informe ao menos uma série.")
    if any(isinstance(code, bool) or not isinstance(code, int) for code in codes):
        raise TypeError("Os códigos das séries devem ser inteiros.")
    if any(code <= 0 for code in codes):
        raise ValueError("Os códigos das séries devem ser positivos.")
    if len(set(codes)) != len(codes):
        raise ValueError("Os códigos das séries não podem se repetir.")

    return codes, names


def _validar_data(value: str | None, nome: str) -> str | None:
    """Valida uma data no formato ISO `YYYY-MM-DD`.

    Parameters
    ----------
    value : str or None
        Data a validar. `None` representa um limite não informado.
    nome : str
        Nome do argumento, usado nas mensagens de erro.

    Returns
    -------
    str or None
        A data original, se válida, ou `None`.

    Raises
    ------
    TypeError
        Se `value` não for uma string nem `None`.
    ValueError
        Se a data não existir ou não estiver no formato `YYYY-MM-DD`.
    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{nome} deve ser YYYY-MM-DD ou None.")

    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{nome} deve usar o formato YYYY-MM-DD.") from exc

    if parsed.strftime("%Y-%m-%d") != value:
        raise ValueError(f"{nome} deve usar o formato YYYY-MM-DD.")

    return value


def _validar_tidy(value: object) -> None:
    """Valida se a opção de formato longo é booleana.

    Parameters
    ----------
    value : object
        Valor recebido para o argumento `tidy`.

    Raises
    ------
    TypeError
        Se `value` não for `bool`.
    """
    if not isinstance(value, bool):
        raise TypeError("tidy deve ser bool.")


def _montar_url_odata(
    base_url: str,
    params: dict[str, str | int],
) -> str:
    """Prepara uma URL OData com espaços codificados como `%20`.

    O endpoint do SGS interpreta incorretamente espaços codificados como `+`
    em parâmetros OData; por isso, a URL preparada pelo Requests é ajustada
    antes do envio.

    Parameters
    ----------
    base_url : str
        URL base do endpoint.
    params : dict of str to str or int
        Parâmetros de consulta OData.

    Returns
    -------
    str
        URL com os parâmetros codificados para o endpoint do SGS.

    Raises
    ------
    RuntimeError
        Se o Requests não produzir uma URL preparada.
    """
    prepared = requests.Request("GET", base_url, params=params).prepare()
    if prepared.url is None:
        raise RuntimeError("Não foi possível montar a URL do SGS.")
    return prepared.url.replace("+", "%20")


def get(
    series: int | list[int] | dict[str, int],
    start: str | None = None,
    end: str | None = None,
    tidy: bool = False,
) -> pd.DataFrame:
    """Consulta uma ou mais séries temporais do SGS.

    Recupera os valores da API OData do Sistema Gerenciador de Séries
    Temporais (SGS), do Banco Central do Brasil. Resultados com mais de
    500 registros são recuperados em páginas dentro da mesma sessão HTTP.

    Parameters
    ----------
    series : int, list of int, or dict of str to int
        Código de uma série, lista de códigos ou mapeamento de nomes para
        códigos. Os códigos devem ser inteiros positivos e não repetidos.
        Quando um dicionário é usado, os nomes são aplicados às colunas do
        resultado largo e incluídos na coluna `name` do resultado longo.
    start : str or None, default None
        Limite inferior inclusivo no formato `YYYY-MM-DD`. Se omitido, não
        aplica limite inferior.
    end : str or None, default None
        Limite superior inclusivo no formato `YYYY-MM-DD`. Se omitido, não
        aplica limite superior.
    tidy : bool, default False
        Se `False`, retorna uma tabela larga com uma coluna por série e as
        datas no índice. Se `True`, retorna uma tabela longa com as colunas
        `Data`, `CodigoSerie`, `Valor` e `DataFim`; quando `series` é um
        dicionário, também inclui `name`.

    Returns
    -------
    pandas.DataFrame
        Valores retornados pelo SGS. No formato largo, o índice se chama
        `Data` e as colunas seguem a ordem dos códigos solicitados (ou os
        nomes fornecidos). No formato longo, cada linha representa um valor
        de uma série em uma data. Os valores e datas mantêm a representação
        fornecida pela API.

    Raises
    ------
    TypeError
        Se os argumentos tiverem tipos inválidos.
    ValueError
        Se os códigos ou datas forem inválidos, ou se `start` for posterior
        a `end`.
    requests.exceptions.RequestException
        Se ocorrer uma falha de transporte HTTP ou uma resposta HTTP de erro.
    KeyError
        Se a resposta JSON não contiver a chave `value`.

    Examples
    --------
    Consultar uma série e obter uma tabela larga:

    >>> import sgspy as sgs
    >>> ipca = sgs.get({"ipca": 433})
    >>> ipca.columns
    Index(['ipca'], dtype='object')

    Limitar o período e obter o resultado em formato longo:

    >>> dados = sgs.get([433, 1], start="2024-01-01", end="2024-12-31", tidy=True)
    >>> dados.columns.tolist()
    ['Data', 'CodigoSerie', 'Valor', 'DataFim']
    """
    codes, names = _normalizar_series(series)
    start = _validar_data(start, "start")
    end = _validar_data(end, "end")

    if not isinstance(tidy, bool):
        raise TypeError("tidy deve ser bool.")
    if start is not None and end is not None and start > end:
        raise ValueError("start não pode ser posterior a end.")

    conditions = [f"CodigoSerie in ({','.join(map(str, codes))})"]
    if start is not None:
        conditions.append(f"Data ge {start}")
    if end is not None:
        conditions.append(f"Data le {end}")
    filtro = " and ".join(conditions)

    base_url = "https://www3.bcb.gov.br/sgspub/rest/odata/Valores"
    page_size = 500
    skip = 0
    registros = []

    with requests.Session() as session:
        while True:
            url = (
                f"{base_url}?$filter={quote(filtro, safe='(),')}"
                f"&$format=json"
                f"&$orderby={quote('CodigoSerie,Data', safe=',')}"
                f"&$top={page_size}&$skip={skip}"
            )
            response = session.get(
                url,
                timeout=30,
            )
            response.raise_for_status()

            pagina = response.json()["value"]
            registros.extend(pagina)

            if len(pagina) < page_size:
                break
            skip += len(pagina)

    df = pd.DataFrame(
        registros,
        columns=["CodigoSerie", "Data", "DataFim", "Valor"],
    ).sort_values(["CodigoSerie", "Data"]).reset_index(drop=True)

    if tidy:
        long = df[["Data", "CodigoSerie", "Valor", "DataFim"]].copy()
        if names is not None:
            codigo_para_nome = {
                codigo: nome for nome, codigo in names.items()
            }
            long["name"] = long["CodigoSerie"].map(codigo_para_nome)
            long = long[["Data", "CodigoSerie", "name", "Valor", "DataFim"]]
        return long

    if df.empty:
        wide = pd.DataFrame(index=pd.Index([], name="Data"), columns=codes)
    else:
        wide = (
            df.pivot(index="Data", columns="CodigoSerie", values="Valor")
            .reindex(columns=codes)
            .sort_index()
        )
    wide.columns.name = None

    if names is not None:
        wide = wide.rename(columns={codigo: nome for nome, codigo in names.items()})

    return wide


def get_v2(
    series: int | list[int] | dict[str, int],
    start: str | None = None,
    end: str | None = None,
    tidy: bool = False,
) -> pd.DataFrame:
    """Consulta séries do SGS usando uma URL OData preparada pelo Requests.

    Esta implementação alternativa mantém os parâmetros OData codificados
    pelo Requests e normaliza espaços como `%20`, conforme exigido pelo
    endpoint. Diferentemente de :func:`get`, converte as datas para
    `datetime64[ns]`.

    Parameters
    ----------
    series : int, list of int, or dict of str to int
        Código de uma série, lista de códigos ou mapeamento de nomes para
        códigos. Os códigos devem ser inteiros positivos e não repetidos.
        Nomes fornecidos no dicionário são usados em `series_name` no formato
        longo e como rótulos das colunas no formato largo.
    start : str or None, default None
        Limite inferior inclusivo no formato `YYYY-MM-DD`.
    end : str or None, default None
        Limite superior inclusivo no formato `YYYY-MM-DD`.
    tidy : bool, default False
        Se `False`, retorna uma tabela larga com as datas no índice. Se
        `True`, retorna uma tabela longa. A coluna `series_name` só é incluída
        quando `series` é um dicionário.

    Returns
    -------
    pandas.DataFrame
        No formato largo, o índice se chama `Date` e tem dtype
        `datetime64[ns]`; as colunas correspondem às séries solicitadas.
        No formato longo, a coluna `Date` tem dtype `datetime64[ns]`, seguida
        por `series_name` (se os nomes foram informados), `series_code` e
        `value`.

    Raises
    ------
    TypeError
        Se os argumentos tiverem tipos inválidos.
    ValueError
        Se os códigos ou datas forem inválidos, ou se `start` for posterior
        a `end`.
    requests.exceptions.RequestException
        Se ocorrer uma falha de transporte HTTP ou uma resposta HTTP de erro.
    KeyError
        Se a resposta JSON não contiver a chave `value`.

    Examples
    --------
    Consultar uma série usando seu nome:

    >>> import sgspy as sgs
    >>> ipca = sgs.get_v2({"ipca": 433})
    >>> ipca.index.name
    'Date'

    Obter dados longos para uma lista de códigos:

    >>> dados = sgs.get_v2([433, 1], tidy=True)
    >>> dados.columns.tolist()
    ['Date', 'series_code', 'value']
    """
    codes, names = _normalizar_series(series)
    start = _validar_data(start, "start")
    end = _validar_data(end, "end")
    _validar_tidy(tidy)

    if start is not None and end is not None and start > end:
        raise ValueError("start não pode ser posterior a end.")

    conditions = [f"CodigoSerie in ({','.join(map(str, codes))})"]
    if start is not None:
        conditions.append(f"Data ge {start}")
    if end is not None:
        conditions.append(f"Data le {end}")
    filtro = " and ".join(conditions)

    base_url = "https://www3.bcb.gov.br/sgspub/rest/odata/Valores"
    page_size = 500
    skip = 0
    registros = []

    with requests.Session() as session:
        while True:
            params = {
                "$filter": filtro,
                "$format": "json",
                "$orderby": "CodigoSerie,Data",
                "$top": page_size,
                "$skip": skip,
            }
            url = _montar_url_odata(base_url, params)
            response = session.get(url, timeout=30)
            response.raise_for_status()

            pagina = response.json()["value"]
            registros.extend(pagina)

            if len(pagina) < page_size:
                break
            skip += len(pagina)

    df = pd.DataFrame(
        registros,
        columns=["CodigoSerie", "Data", "DataFim", "Valor"],
    )
    df["Data"] = pd.to_datetime(
        df["Data"],
        format="%Y-%m-%d",
    ).astype("datetime64[ns]")
    df = df.sort_values(["CodigoSerie", "Data"]).reset_index(drop=True)

    if tidy:
        long = df[["Data", "CodigoSerie", "Valor"]].rename(
            columns={
                "Data": "Date",
                "CodigoSerie": "series_code",
                "Valor": "value",
            }
        )
        columns = ["Date"]
        if names is not None:
            codigo_para_nome = {
                codigo: nome for nome, codigo in names.items()
            }
            long["series_name"] = long["series_code"].map(codigo_para_nome)
            columns.append("series_name")
        columns.extend(["series_code", "value"])
        return long[columns]

    if df.empty:
        wide = pd.DataFrame(
            index=pd.DatetimeIndex([], dtype="datetime64[ns]", name="Date"),
            columns=codes,
        )
    else:
        wide = (
            df.pivot(index="Data", columns="CodigoSerie", values="Valor")
            .reindex(columns=codes)
            .sort_index()
        )
        wide.index.name = "Date"
    wide.columns.name = None

    if names is not None:
        wide = wide.rename(columns={codigo: nome for nome, codigo in names.items()})

    return wide