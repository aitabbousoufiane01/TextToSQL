import sys

from t2s.lexer import ErreurLexicale, tokenize
from t2s.parser import ParseError, parse


def main():
    requete = sys.argv[1]               # le texte tapé après la commande
    try:
        jetons = tokenize(requete)      # lexer
        for jeton in jetons:
            print(jeton)                # « afficher un jeton »
        print(parse(jetons))            # parser, puis affichage de l'arbre
    except (ErreurLexicale, ParseError) as erreur:
        print("Refusé :", erreur)


if __name__ == "__main__":
    main()