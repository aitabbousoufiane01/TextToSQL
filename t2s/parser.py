"""Parser à descente récursive du sous-ensemble SQL de la première marche.

Il prend la liste de jetons du lexer et renvoie un arbre `Select`, ou lève
une ParseError si la requête ne respecte pas la grammaire :

    select    = "SELECT" columns "FROM" name [ where ] [ limit ] ;
    columns   = name { "," name } ;
    where     = "WHERE" name operator value ;
    operator  = "=" | "<" | ">" | "<=" | ">=" | "<>" ;
    value     = number | string ;
    limit     = "LIMIT" number ;

Principe : une méthode par règle de grammaire.
    terminal      -> expect() / match()    (consommer un jeton)
    non-terminal  -> appel de la méthode de cette règle
    [ ... ]       -> un `if`
    { ... }       -> une boucle `while`
"""

from t2s.nodes import Comparison, Select


class ParseError(Exception):
    def __init__(self, message, index, pos):
        super().__init__(f"token {index}: {message}")
        self.message = message
        self.index = index  # numéro du jeton dans la liste (0 = premier)
        self.pos = pos      # position du caractère dans le texte


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens  # liste de jetons, le dernier est EOF
        self.i = 0            # indice du prochain jeton à lire

    # ------------------------------------------------------------------
    # Outillage : lire les jetons un par un
    # ------------------------------------------------------------------

    def peek(self):
        """Jeton courant, sans le consommer."""
        return self.tokens[self.i]

    def advance(self):
        """Consomme le jeton courant et le renvoie.
        On ne dépasse jamais EOF : peek reste donc toujours valide."""
        jeton = self.tokens[self.i]
        if jeton.type != "EOF":
            self.i += 1
        return jeton

    def check(self, *types):
        """Le jeton courant est-il de l'un de ces types ? (sans consommer)"""
        return self.peek().type in types

    def match(self, *types):
        """Si le jeton courant est de l'un de ces types, le consomme et le
        renvoie. Sinon renvoie None et ne bouge pas."""
        if self.check(*types):
            return self.advance()
        return None
    
    def erreur(self, message):
            """Fabrique une ParseError qui désigne le jeton courant."""
            jeton = self.peek()
            trouve = "end of query" if jeton.type == "EOF" else repr(jeton.value)
            return ParseError(f"{message}, got {trouve}", self.i, jeton.pos)

    def expect(self, type, ce_quon_attend):
        """Consomme un jeton de ce type, ou lève une ParseError."""
        if self.check(type):
            return self.advance()
        raise self.erreur(f"expected {ce_quon_attend}")


    # ------------------------------------------------------------------
    # Une méthode par règle de la grammaire
    # ------------------------------------------------------------------

    def select(self):
        # select = "SELECT" columns "FROM" name [ where ] [ limit ] ;
        self.expect("SELECT", "SELECT")
        colonnes = self.columns()
        self.expect("FROM", "FROM")
        table = self.expect("IDENT", "a table name").value
        where = self.where() if self.check("WHERE") else None
        limit = self.limit() if self.check("LIMIT") else None
        return Select(colonnes, table, where, limit)

    def columns(self):
        # columns = name { "," name } ;
        colonnes = [self.expect("IDENT", "a column or table name").value]
        while self.match("VIRGULE"):
            colonnes.append(self.expect("IDENT", "a column name").value)
        return colonnes

    def where(self):
        # where = "WHERE" name operator value ;
        self.expect("WHERE", "WHERE")
        colonne = self.expect("IDENT", "a column name after WHERE").value
        operateur = self.operator()
        valeur = self.value()
        return Comparison(colonne, operateur, valeur)

    def operator(self):
        # operator = "=" | "<" | ">" | "<=" | ">=" | "<>" ;
        # Le lexer ne produit des jetons OP que pour ces six opérateurs.
        return self.expect("OP", "a comparison operator (=, <, >, <=, >=, <>)").value

    def value(self):
        # value = number | string ;
        nombre = self.match("NOMBRE")
        if nombre:
            # on convertit : 3 (entier) et 3.14 (décimal) sont de vrais nombres
            texte = nombre.value
            return float(texte) if "." in texte else int(texte)
        chaine = self.match("CHAINE")
        if chaine:
            return chaine.value
        raise self.erreur("expected a number or a string")

    def limit(self):
        # limit = "LIMIT" number ;   (ici : un entier, pour un Select.limit int)
        self.expect("LIMIT", "LIMIT")
        if not self.check("NOMBRE") or "." in self.peek().value:
            raise self.erreur("expected an integer after LIMIT")
        return int(self.advance().value)

    # ------------------------------------------------------------------
    # Point d'entrée
    # ------------------------------------------------------------------

    def parse(self):
        arbre = self.select()
        # Tout doit avoir été consommé : sinon "SELECT a FROM t blabla" passerait.
        if not self.check("EOF"):
            raise self.erreur("expected end of query")
        return arbre


def parse(tokens):
    """parse(tokenize(texte)) -> Select, ou ParseError."""
    return Parser(tokens).parse()
