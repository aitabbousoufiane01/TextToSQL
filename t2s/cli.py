import sys

from t2s.lexer import ErreurLexicale, tokenize
from t2s.parser import ParseError, parse
from t2s.checker import Chinook_checker

def main():
    requete = sys.argv[1]     # le texte tapé après la commande
    print("Requête :", requete)


    print("-------------------Tokenisation-------------------")
    try:
        jetons = tokenize(requete)      # lexer
        for jeton in jetons:
            print(jeton) 
    except (ErreurLexicale) as erreur:
        print("Refusé :", erreur)

    print("------------------Parser-------------------")
    try:
        requete=parse(jetons)
        print("Requête acceptée par le parser")
    except (ParseError) as erreur:
        print("Refusé :", erreur)



    #--------checker-----------
    print("------------------Checker-------------------")
    checker = Chinook_checker()
    if not checker.check(requete, silent=False):
        print("Requête refusée par le checker")
    else:
        print("Requête acceptée par le checker")
    


if __name__ == "__main__":
    main()