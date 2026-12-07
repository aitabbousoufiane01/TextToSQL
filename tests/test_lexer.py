import pytest

from t2s.lexer import ErreurLexicale, Token, tokenize


def T(type, value, pos):
    return Token(type, value, pos)


# (texte, jetons attendus), EOF compris
CAS_VALIDES = [
    ("", [T("EOF", "", 0)]),
    ("   \n\t ", [T("EOF", "", 6)]),
    (
        "SELECT a FROM t",
        [T("SELECT", "SELECT", 0), T("IDENT", "a", 7), T("FROM", "FROM", 9),
         T("IDENT", "t", 14), T("EOF", "", 15)],
    ),
    (
        "select a from t",  # mots-clés en minuscules
        [T("SELECT", "select", 0), T("IDENT", "a", 7), T("FROM", "from", 9),
         T("IDENT", "t", 14), T("EOF", "", 15)],
    ),
    (
        "SELECT FirstName, LastName FROM Customer LIMIT 5",
        [T("SELECT", "SELECT", 0), T("IDENT", "FirstName", 7), T("VIRGULE", ",", 16),
         T("IDENT", "LastName", 18), T("FROM", "FROM", 27), T("IDENT", "Customer", 32),
         T("LIMIT", "LIMIT", 41), T("NOMBRE", "5", 47), T("EOF", "", 48)],
    ),
    (
        "WHERE Country = 'France'",
        [T("WHERE", "WHERE", 0), T("IDENT", "Country", 6), T("OP", "=", 14),
         T("CHAINE", "France", 16), T("EOF", "", 24)],
    ),
    ("a,b", [T("IDENT", "a", 0), T("VIRGULE", ",", 1), T("IDENT", "b", 2), T("EOF", "", 3)]),
    ("_x1 y_2", [T("IDENT", "_x1", 0), T("IDENT", "y_2", 4), T("EOF", "", 7)]),
    # opérateurs : les doubles ne sont pas coupés en deux
    ("<=", [T("OP", "<=", 0), T("EOF", "", 2)]),
    (">=", [T("OP", ">=", 0), T("EOF", "", 2)]),
    ("<>", [T("OP", "<>", 0), T("EOF", "", 2)]),
    ("<", [T("OP", "<", 0), T("EOF", "", 1)]),
    (">", [T("OP", ">", 0), T("EOF", "", 1)]),
    ("x<=3", [T("IDENT", "x", 0), T("OP", "<=", 1), T("NOMBRE", "3", 3), T("EOF", "", 4)]),
    # nombres
    ("12", [T("NOMBRE", "12", 0), T("EOF", "", 2)]),
    ("3.14", [T("NOMBRE", "3.14", 0), T("EOF", "", 4)]),
    ("007", [T("NOMBRE", "007", 0), T("EOF", "", 3)]),
    # chaînes
    ("'l''été'", [T("CHAINE", "l'été", 0), T("EOF", "", 8)]),
    ("''", [T("CHAINE", "", 0), T("EOF", "", 2)]),
    ("''''", [T("CHAINE", "'", 0), T("EOF", "", 4)]),
    ("'a b, SELECT'", [T("CHAINE", "a b, SELECT", 0), T("EOF", "", 13)]),
    ("'a\nb'", [T("CHAINE", "a\nb", 0), T("EOF", "", 5)]),
    # un mot-clé collé à un nom n'est pas un mot-clé
    ("selection", [T("IDENT", "selection", 0), T("EOF", "", 9)]),
    # un mot qui n'est pas dans la grammaire reste un nom : le parser le refusera
    ("DELETE", [T("IDENT", "DELETE", 0), T("EOF", "", 6)]),
]


@pytest.mark.parametrize("texte, attendu", CAS_VALIDES)
def test_tokenize_valide(texte, attendu):
    assert tokenize(texte) == attendu


# (texte, position de l'erreur)
CAS_INVALIDES = [
    ("SELECT * FROM t", 7),          # * hors grammaire
    ("SELECT a FROM t;", 15),        # ; hors grammaire
    ("SELECT a -- c", 9),            # - hors grammaire (pas de commentaires)
    ("WHERE x = -5", 10),            # pas de nombres négatifs
    ("SELECT t.a FROM t", 8),        # . hors grammaire
    ("WHERE x != 3", 8),             # != refusé, utiliser <>
    ("WHERE x ! 3", 8),              # ! seul
    ("12abc", 0),                    # nombre suivi de lettres
    ("LIMIT 5x", 6),
    ("'abc", 0),                     # chaîne non terminée
    ("WHERE a = 'abc", 10),
    ("'l''été", 0),                  # apostrophe doublée puis fin sans fermeture
    ("a @ b", 2),
    ('a "b" c', 2),                  # guillemets doubles non supportés
    ("(a)", 0),                      # parenthèses hors grammaire
]


@pytest.mark.parametrize("texte, pos", CAS_INVALIDES)
def test_tokenize_invalide(texte, pos):
    with pytest.raises(ErreurLexicale) as e:
        tokenize(texte)
    assert e.value.pos == pos


def test_message_avec_position():
    with pytest.raises(ErreurLexicale, match=r"position 2 : caractère non supporté"):
        tokenize("a @ b")


def test_message_not_equal():
    with pytest.raises(ErreurLexicale, match="<>"):
        tokenize("x != 3")


def test_le_dernier_jeton_est_toujours_eof():
    for texte, _ in CAS_VALIDES:
        jetons = tokenize(texte)
        assert jetons[-1].type == "EOF"
        assert [t.type for t in jetons].count("EOF") == 1


def test_positions_croissantes():
    jetons = tokenize("SELECT a, b FROM t WHERE x <= 'y' LIMIT 10")
    positions = [t.pos for t in jetons]
    assert positions == sorted(positions)


def test_token_est_immuable():
    jeton = tokenize("a")[0]
    with pytest.raises(Exception):
        jeton.value = "b"

