# sgspy

Consultas a séries do SGS do Banco Central via Python.

## Instalação

Os metadados do pacote permitem instalação em Python 3.11–3.14. O workflow do
GitHub Actions está configurado para executar a suíte de testes nessas versões;
até que a matriz passe para todas elas, somente Python 3.14 foi validado.
Compatibilidade fora dessa faixa não é garantida. A partir de uma cópia local
do repositório:

```shell
python -m pip install .
```

Após a publicação no PyPI, também será possível instalar com:

```shell
python -m pip install sgspy
```

## Uso

```python
import sgspy as sgs
```

Consulte uma série usando o código, várias séries usando uma lista, ou dê
nomes às colunas usando um dicionário:

```python
ipca = sgs.get(433)
inflacao_e_selic = sgs.get([433, 4390])

indicadores = sgs.get({"ipca": 433, "selic": 4390})
```

As datas inicial e final são opcionais, inclusivas e devem usar o formato
`YYYY-MM-DD`. Por padrão, o resultado é um DataFrame largo, com uma coluna por
série:

```python
ipca_recente = sgs.get({"ipca": 433}, start="2020-01-01", end="2024-12-31")
```

Use `tidy=True` para receber os dados em formato longo; quando a consulta usa
um dicionário, a coluna `name` contém os nomes informados:

```python
ipca_longo = sgs.get({"ipca": 433}, start="2020-01-01", tidy=True)
```

## API v2 (experimental)

`get_v2` é uma implementação alternativa; `get` permanece inalterada. A v2
monta os parâmetros OData via `requests`. No formato largo, `Date` é o índice
datetime do DataFrame. Com `tidy=True`, a coluna `Date` tem dtype
`datetime64[ns]`; `series_name` só é incluída quando os nomes são informados
por um dicionário:

```python
ipca_v2 = sgs.get_v2({"ipca": 433})
ipca_longo_v2 = sgs.get_v2({"ipca": 433}, tidy=True)
```

Para chamadas com um código ou lista de códigos, `tidy=True` retorna
`Date`, `series_code` e `value`, sem `series_name`.

## Licença e manutenção

O projeto é distribuído sob a licença 0BSD. O software é fornecido “como está”,
sem garantia, suporte ou compromisso de manutenção. Consulte [LICENSE](LICENSE)
para os termos completos.
