"""Lexer du sous-ensemble SQL de la première marche (TDLOG, 23 novembre).

Il découpe le texte d'une requête en jetons. Il ne vérifie pas que la requête
a la bonne forme : c'est le travail du parser.

Grammaire que le parser appliquera ensuite :

    select    = "SELECT" columns "FROM" name [ where ] [ limit ] ;
    columns   = name { "," name } ;
    where     = "WHERE" name operator value ;
    operator  = "=" | "<" | ">" | "<=" | ">=" | "<>" ;
    value     = number | string ;
    limit     = "LIMIT" number ;

Types de jetons produits :
    SELECT FROM WHERE LIMIT   mots-clés (casse libre)
    IDENT                     nom de table ou de colonne
    NOMBRE                    entier ou décimal : 12, 3.14
    CHAINE                    'France' (value = contenu, '' déjà remplacé par ')
    OP                        = < > <= >= <>
    VIRGULE                   ,
    EOF                       fin du texte (le parser s'appuie dessus)
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Token:
    type: str   # un des types ci-dessus
    value: str  # texte lu (pour CHAINE : le contenu sans apostrophes)
    pos: int    # position du premier caractère dans le texte


class ErreurLexicale(Exception):
    def __init__(self, message, pos):
        super().__init__(f"position {pos} : {message}")
        self.message = message
        self.pos = pos


MOTS_CLES = {"SELECT", "FROM", "WHERE", "LIMIT"}
PONCTUATION = {",": "VIRGULE"}
OPERATEURS_DOUBLES = ("<=", ">=", "<>")
OPERATEURS_SIMPLES = "<>="
ESPACES = (" ", "\t", "\n", "\r")


def est_lettre(c):
    return ("a" <= c <= "z") or ("A" <= c <= "Z") or c == "_"


def est_chiffre(c):
    return "0" <= c <= "9"


class Lexer:
    def __init__(self, texte):
        self.texte = texte
        self.i = 0  # position du prochain caractère à lire

    def get(self, j=0):
        """Caractère à la position i + j, sans le consommer.
        Au-delà de la fin du texte, renvoie "" (signal de fin)."""
        k = self.i + j
        return self.texte[k] if 0 <= k < len(self.texte) else ""

    def lire_mot(self, debut):
        # lettre ou _ au début, puis lettres, chiffres, _
        while est_lettre(self.get()) or est_chiffre(self.get()):
            self.i += 1
        mot = self.texte[debut:self.i]
        if mot.upper() in MOTS_CLES:
            return Token(mot.upper(), mot, debut)
        return Token("IDENT", mot, debut)

    def lire_nombre(self, debut):
        # chiffres, puis éventuellement "." suivi d'au moins un chiffre
        while est_chiffre(self.get()):
            self.i += 1
        if self.get() == "." and est_chiffre(self.get(1)):
            self.i += 1
            while est_chiffre(self.get()):
                self.i += 1
        if est_lettre(self.get()):  # 12abc
            raise ErreurLexicale("nombre suivi de lettres", debut)
        return Token("NOMBRE", self.texte[debut:self.i], debut)

    def lire_chaine(self, debut):
        self.i += 1  # saute l'apostrophe ouvrante
        morceaux = []
        while True:
            c = self.get()
            if c == "":
                raise ErreurLexicale("chaîne non terminée", debut)
            if c == "'":
                if self.get(1) == "'":  # '' = une apostrophe dans la chaîne
                    morceaux.append("'")
                    self.i += 2
                    continue
                self.i += 1  # apostrophe fermante
                return Token("CHAINE", "".join(morceaux), debut)
            morceaux.append(c)
            self.i += 1

    def lire_operateur(self, debut):
        c = self.get()
        deux = c + self.get(1)
        if deux in OPERATEURS_DOUBLES:  # testé avant les opérateurs simples
            self.i += 2
            return Token("OP", deux, debut)
        if c in OPERATEURS_SIMPLES:
            self.i += 1
            return Token("OP", c, debut)
        if deux == "!=":
            raise ErreurLexicale("'!=' n'est pas accepté, utiliser '<>'", debut)
        raise ErreurLexicale(f"caractère non supporté : {c!r}", debut)

    def suivant(self):
        while self.get() in ESPACES:
            self.i += 1
        c = self.get()
        debut = self.i

        if c == "":
            return Token("EOF", "", debut)
        if est_lettre(c):
            return self.lire_mot(debut)
        if est_chiffre(c):
            return self.lire_nombre(debut)
        if c == "'":
            return self.lire_chaine(debut)
        if c in "<>=!":
            return self.lire_operateur(debut)
        if c in PONCTUATION:
            self.i += 1
            return Token(PONCTUATION[c], c, debut)
        raise ErreurLexicale(f"caractère non supporté : {c!r}", debut)

    def tokens(self):
        """Liste de tous les jetons, le dernier étant toujours EOF."""
        resultat = []
        while True:
            t = self.suivant()
            resultat.append(t)
            if t.type == "EOF":
                return resultat


def tokenize(texte):
    return Lexer(texte).tokens()