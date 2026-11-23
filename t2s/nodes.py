"""Arbre syntaxique (AST) produit par le parser.

Chaque règle de la grammaire donne un morceau de l'arbre :

    select    -> Select
    columns   -> list[str]
    where     -> Comparison (ou None si absent)
    operator  -> str
    value     -> int | float | str
    limit     -> int (ou None si absent)

Exemple :
    SELECT a, b FROM t WHERE x <= 3 LIMIT 5
donne
    Select(columns=["a", "b"], table="t",
           where=Comparison(column="x", operator="<=", value=3),
           limit=5)
"""

from dataclasses import dataclass


@dataclass
class Comparison:
    column: str
    operator: str             # "=", "<", ">", "<=", ">=" ou "<>"
    value: int | float | str  # nombre (déjà converti) ou chaîne


@dataclass
class Select:
    columns: list[str]
    table: str
    where: Comparison | None = None
    limit: int | None = None