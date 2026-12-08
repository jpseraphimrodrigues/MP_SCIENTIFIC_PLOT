"""Names and plain-Portuguese sentences of the calculations."""

from collections.abc import Mapping

from ..models import ROW_OPS, TransformSpec

# card: title, what it is for, operations
GOALS = {
    "resume": (
        "Resumir linhas",
        "menor e maior por hora, média, soma, filtro",
        ("range", "group", "resample", "filter"),
    ),
    "combine": ("Combinar colunas", "somar, subtrair, dividir", ROW_OPS),
    "column": (
        "Transformar uma coluna",
        "mudar a escala, acumular, integrar",
        ("scale", "normalize", "cumsum", "derivative", "integral"),
    ),
    "tables": (
        "Juntar ou reorganizar",
        "unir dois arquivos, virar a tabela",
        ("join", "pivot", "unpivot"),
    ),
}

# operation: title, explanation, suggested name of the result
OPERATIONS = {
    "range": ("Faixa menor–maior", "o envelope: menor e maior valor de cada hora", "Envelope"),
    "group": ("Média, soma… por grupo", "um valor para cada grupo de linhas", "Resumo"),
    "resample": (
        "Resumir por intervalo de tempo",
        "por exemplo, a média a cada hora",
        "Intervalos",
    ),
    "filter": ("Filtrar linhas", "só as linhas que atendem uma condição", "Filtrado"),
    "sum": ("Somar", "a + b + …", "Soma"),
    "difference": ("Subtrair", "a − b", "Diferença"),
    "product": ("Multiplicar", "a × b × …", "Produto"),
    "ratio": ("Dividir", "a ÷ b", "Razão"),
    "row_min": ("Menor de cada linha", "o menor valor entre as colunas", "Mínimo"),
    "row_max": ("Maior de cada linha", "o maior valor entre as colunas", "Máximo"),
    "row_mean": ("Média de cada linha", "a média das colunas", "Média"),
    "scale": ("Mudar a escala", "multiplicar e somar um valor", "Escalado"),
    "normalize": ("Normalizar", "dividir pelo máximo ou por um valor nominal", "Normalizado"),
    "cumsum": ("Acumular", "soma acumulada, linha a linha", "Acumulado"),
    "derivative": ("Derivar no tempo", "quanto muda por unidade de tempo", "Derivada"),
    "integral": ("Integrar no tempo", "por exemplo, potência vira energia", "Integral"),
    "join": ("Alinhar duas fontes", "lado a lado, casando uma coluna", "Alinhado"),
    "pivot": ("Longo → largo", "uma coluna para cada nome", "Largo"),
    "unpivot": ("Largo → longo", "várias colunas viram linhas", "Longo"),
}

AGGREGATION_NAMES = {
    "mean": "média",
    "sum": "soma",
    "min": "mínimo",
    "max": "máximo",
    "first": "primeiro",
    "last": "último",
    "count": "contagem",
}
TIME_NAMES = {"h": "horas", "min": "minutos", "s": "segundos"}


def describe(spec: TransformSpec, names: Mapping[str, str]) -> str:
    """One line saying what a stored calculation does."""
    columns = list(spec.columns)
    first = columns[0] if columns else ""
    listed = ", ".join(columns)
    signs = {"difference": " − ", "ratio": " ÷ ", "sum": " + ", "product": " × "}
    if spec.op in signs:
        text = signs[spec.op].join(columns)
    elif spec.op == "range":
        key = spec.by or spec.keys.get(spec.source, "")
        text = f"menor e maior de {listed} para cada {key}"
    elif spec.op in ("row_min", "row_max", "row_mean"):
        text = f"{OPERATIONS[spec.op][0].lower()} entre {listed}"
    elif spec.op == "scale":
        text = f"{first} × {spec.factor:g} + {spec.offset:g}"
    elif spec.op == "normalize":
        base = "o máximo" if spec.nominal is None else f"{spec.nominal:g}"
        text = f"{first} dividido por {base}"
    elif spec.op == "cumsum":
        text = f"acumulado de {first}"
    elif spec.op in ("derivative", "integral"):
        word = "derivada" if spec.op == "derivative" else "integral"
        text = f"{word} de {first} em {spec.x}"
    elif spec.op == "filter":
        rules = " e ".join(f"{r.column} {r.op} {r.value}" for r in spec.filters)
        text = f"linhas com {rules}"
    elif spec.op == "group":
        text = f"{AGGREGATION_NAMES[spec.agg]} de {listed} para cada {spec.by}"
    elif spec.op == "resample":
        step = f"{spec.width:g} {TIME_NAMES[spec.time_unit]}" if spec.width else "?"
        text = f"{AGGREGATION_NAMES[spec.agg]} de {listed} a cada {step}"
    elif spec.op == "join":
        pair = f"{names.get(spec.source, '?')} e {names.get(spec.other, '?')}"
        text = f"{pair} alinhadas por {spec.key}"
    elif spec.op == "pivot":
        text = f"{first} em uma coluna para cada {spec.by}"
    else:
        text = f"{listed} em linhas, mantendo {spec.key}"
    tables = list(dict.fromkeys(spec.column_tables())) if columns else []
    if len(tables) > 1:
        text += f" ({', '.join(names.get(t, '?') for t in tables)})"
    return text
