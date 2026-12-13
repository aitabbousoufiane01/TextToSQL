import pytest

from t2s.checker import Checker
from t2s.nodes import Comparison, Select

# Faux schéma, inspiré de Chinook : nom de table -> liste de colonnes
BASE = {
    "Customer": ["CustomerId", "FirstName", "LastName", "Country"],
    "Track": ["TrackId", "Name", "Composer", "UnitPrice"],
}

BASE_VIDE = {}

# (base, requête, résultat attendu)
CAS = [
    # requêtes acceptées
    (BASE, Select(["Name"], "Track"), True),
    (BASE, Select(["FirstName", "LastName"], "Customer"), True),
    (BASE,
     Select(
         ["Name"],
         "Track",
         where=Comparison("UnitPrice", ">", 0.99),
     ),
     True),
    (BASE,
     Select(
         ["FirstName"],
         "Customer",
         where=Comparison("Country", "=", "France"),
     ),
     True),
    # la colonne du WHERE n'a pas besoin d'être dans le SELECT
    (BASE,
     Select(
         ["Name"],
         "Track",
         where=Comparison("TrackId", "<=", 10),
         limit=5,
     ),
     True),
    (BASE, Select(["Name"], "Track", limit=3), True),

    # table inconnue
    (BASE, Select(["Name"], "Tracks"), False),
    (BASE,
     Select(
         ["Name"],
         "Album",
         where=Comparison("Name", "=", "x"),
     ),
     False),
    (BASE_VIDE, Select(["Name"], "Track"), False),

    # colonne inconnue dans le SELECT
    (BASE, Select(["Title"], "Track"), False),
    (BASE, Select(["Name", "Title"], "Track"), False),
    (BASE, Select(["Title", "Name"], "Track"), False),
    (BASE, Select(["Title", "Price"], "Track"), False),
    # la colonne existe, mais dans une autre table
    (BASE, Select(["Country"], "Track"), False),

    # colonne inconnue dans le WHERE
    (BASE,
     Select(
         ["Name"],
         "Track",
         where=Comparison("Price", ">", 1),
     ),
     False),
    (BASE,
     Select(
         ["Name"],
         "Track",
         where=Comparison("Country", "=", "France"),
     ),
     False),

    # erreurs à la fois dans le SELECT et dans le WHERE
    (BASE,
     Select(
         ["Title"],
         "Track",
         where=Comparison("Price", ">", 1),
     ),
     False),

    # autres cas invalides
    # la mauvaise colonne est la dernière
    (BASE, Select(["TrackId", "Name", "Title"], "Track"), False),
    # un nom de table utilisé comme colonne
    (BASE, Select(["Track"], "Track"), False),
    # un nom de colonne utilisé comme table
    (BASE, Select(["Name"], "Name"), False),
    # début d'un nom de colonne : "First" n'est pas "FirstName"
    (BASE, Select(["First"], "Customer"), False),
    # table sans aucune colonne
    ({"Track": []}, Select(["Name"], "Track"), False),
    # LIMIT ne rend pas une requête fausse acceptable
    (BASE, Select(["Title"], "Track", limit=1), False),
    (BASE,
     Select(
         ["FirstName"],
         "Customer",
         where=Comparison("UnitPrice", "<", 2),
     ),
     False),
]


@pytest.mark.parametrize("base, requete, attendu", CAS)
def test_checker(base, requete, attendu):
    c = Checker(bd=base)
    assert c.check(requete, silent=True) == attendu

