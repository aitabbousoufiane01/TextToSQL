import pytest

from t2s.lexer import ErreurLexicale, tokenize
from t2s.nodes import Comparison, Select
from t2s.parser import ParseError, parse


def arbre(texte):
    return parse(tokenize(texte))


def to_sql(a):
    """Réécrit un arbre en SQL (sert au test aller-retour)."""

    def valeur(v):
        if isinstance(v, str):
            return "'" + v.replace("'", "''") + "'"
        return str(v)

    sql = f"SELECT {', '.join(a.columns)} FROM {a.table}"
    if a.where is not None:
        w = a.where
        sql += f" WHERE {w.column} {w.operator} {valeur(w.value)}"
    if a.limit is not None:
        sql += f" LIMIT {a.limit}"
    return sql


# ----------------------------------------------------------------------
# Requêtes valides : (texte, arbre attendu)
# ----------------------------------------------------------------------

CAS_VALIDES = [
    ("SELECT a FROM t", Select(["a"], "t")),
    ("select a from t", Select(["a"], "t")),
    ("SELECT a,b,c FROM t", Select(["a", "b", "c"], "t")),
    (
        "SELECT FirstName, LastName FROM Customer LIMIT 5",
        Select(["FirstName", "LastName"], "Customer", None, 5),
    ),
    ("SELECT a FROM t WHERE x = 1", Select(["a"], "t", Comparison("x", "=", 1))),
    ("SELECT a FROM t WHERE x < 1", Select(["a"], "t", Comparison("x", "<", 1))),
    ("SELECT a FROM t WHERE x > 1", Select(["a"], "t", Comparison("x", ">", 1))),
    ("SELECT a FROM t WHERE x <= 1", Select(["a"], "t", Comparison("x", "<=", 1))),
    ("SELECT a FROM t WHERE x >= 1", Select(["a"], "t", Comparison("x", ">=", 1))),
    ("SELECT a FROM t WHERE x <> 1", Select(["a"], "t", Comparison("x", "<>", 1))),
    # nombres : entier, décimal, zéros devant
    ("SELECT a FROM t WHERE x = 3.14", Select(["a"], "t", Comparison("x", "=", 3.14))),
    ("SELECT a FROM t WHERE x = 007", Select(["a"], "t", Comparison("x", "=", 7))),
    # chaînes : le nombre 3 et la chaîne '3' ne sont pas la même chose
    ("SELECT a FROM t WHERE x = '3'", Select(["a"], "t", Comparison("x", "=", "3"))),
    ("SELECT a FROM t WHERE x = ''", Select(["a"], "t", Comparison("x", "=", ""))),
    (
        "SELECT a FROM t WHERE x = 'l''été'",
        Select(["a"], "t", Comparison("x", "=", "l'été")),
    ),
    (
        "SELECT FirstName FROM Customer WHERE Country = 'France' LIMIT 3",
        Select(["FirstName"], "Customer", Comparison("Country", "=", "France"), 3),
    ),
    ("SELECT a FROM t LIMIT 0", Select(["a"], "t", None, 0)),
    (
        "SELECT\n  a ,\n b\nFROM t\nWHERE x>=10\nLIMIT 7",
        Select(["a", "b"], "t", Comparison("x", ">=", 10), 7),
    ),
]


@pytest.mark.parametrize("texte, attendu", CAS_VALIDES)
def test_parse_valide(texte, attendu):
    assert arbre(texte) == attendu


@pytest.mark.parametrize("texte, attendu", CAS_VALIDES)
def test_aller_retour(texte, attendu):
    """Réécrire l'arbre en SQL puis le reparser redonne le même arbre."""
    assert arbre(to_sql(attendu)) == attendu


def test_nombre_et_chaine_ont_des_types_differents():
    entier = arbre("SELECT a FROM t WHERE x = 3").where.value
    decimal = arbre("SELECT a FROM t WHERE x = 3.0").where.value
    chaine = arbre("SELECT a FROM t WHERE x = '3'").where.value
    assert (type(entier), type(decimal), type(chaine)) == (int, float, str)


def test_where_et_limit_absents_donnent_none():
    a = arbre("SELECT a FROM t")
    assert a.where is None and a.limit is None


# ----------------------------------------------------------------------
# Requêtes invalides : (texte, numéro du jeton fautif, message attendu)
# ----------------------------------------------------------------------

CAS_INVALIDES = [
    # exemples de la page du projet
    ("SELECT FROM Customer", 1, "expected a column or table name, got 'FROM'"),
    ("DELETE FROM Customer", 0, "expected SELECT, got 'DELETE'"),
    # début de requête
    ("", 0, "expected SELECT, got end of query"),
    # colonnes et table
    ("SELECT a Customer", 2, "expected FROM, got 'Customer'"),
    ("SELECT a b FROM t", 2, "expected FROM, got 'b'"),
    ("SELECT a, FROM t", 3, "expected a column name, got 'FROM'"),
    ("SELECT a FROM", 3, "expected a table name, got end of query"),
    ("SELECT a FROM from", 3, "expected a table name, got 'from'"),
    # WHERE
    ("SELECT a FROM t WHERE", 5, "expected a column name after WHERE, got end of query"),
    ("SELECT a FROM t WHERE 5 = x", 5, "expected a column name after WHERE, got '5'"),
    ("SELECT a FROM t WHERE x", 6,
     "expected a comparison operator (=, <, >, <=, >=, <>), got end of query"),
    ("SELECT a FROM t WHERE x = ", 7, "expected a number or a string, got end of query"),
    ("SELECT a FROM t WHERE x == 1", 7, "expected a number or a string, got '='"),
    ("SELECT a FROM t WHERE x = y", 7, "expected a number or a string, got 'y'"),
    # LIMIT
    ("SELECT a FROM t LIMIT", 5, "expected an integer after LIMIT, got end of query"),
    ("SELECT a FROM t LIMIT 3.5", 5, "expected an integer after LIMIT, got '3.5'"),
    ("SELECT a FROM t LIMIT 'x'", 5, "expected an integer after LIMIT, got 'x'"),
    # il reste des jetons après la requête
    ("SELECT a FROM t blabla", 4, "expected end of query, got 'blabla'"),
    ("SELECT a FROM t LIMIT 5 WHERE x = 1", 6, "expected end of query, got 'WHERE'"),
    ("SELECT a FROM t WHERE x = 1 AND y = 2", 8, "expected end of query, got 'AND'"),
    ("SELECT a FROM t WHERE x = 1 LIMIT 2 LIMIT 3", 10, "expected end of query, got 'LIMIT'"),
]


@pytest.mark.parametrize("texte, index, message", CAS_INVALIDES)
def test_parse_invalide(texte, index, message):
    with pytest.raises(ParseError) as e:
        arbre(texte)
    assert e.value.index == index
    assert e.value.message == message


def test_message_complet_comme_dans_la_page():
    with pytest.raises(ParseError) as e:
        arbre("SELECT FROM Customer")
    assert str(e.value) == "token 1: expected a column or table name, got 'FROM'"

    with pytest.raises(ParseError) as e:
        arbre("DELETE FROM Customer")
    assert str(e.value) == "token 0: expected SELECT, got 'DELETE'"


def test_erreur_donne_la_position_dans_le_texte():
    with pytest.raises(ParseError) as e:
        arbre("SELECT FROM Customer")
    assert e.value.pos == 7  # position de FROM dans le texte


def test_aucune_ecriture_n_est_acceptee():
    # Refusé par le parser, ou déjà par le lexer (ex. la parenthèse de VALUES (1)).
    for texte in [
        "DELETE FROM Customer",
        "UPDATE Customer SET a = 1",
        "INSERT INTO Customer VALUES (1)",
        "DROP TABLE Customer",
    ]:
        with pytest.raises((ErreurLexicale, ParseError)):
            arbre(texte)


def test_parse_ne_depasse_pas_eof():
    # Même sur une entrée tronquée, le parser lève une ParseError et ne plante pas.
    for texte in ["SELECT", "SELECT a", "SELECT a FROM", "SELECT a FROM t WHERE x ="]:
        with pytest.raises(ParseError):
            arbre(texte)