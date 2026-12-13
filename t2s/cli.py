import sys

from t2s.lexer import ErreurLexicale, tokenize
from t2s.parser import ParseError, parse
from t2s.checker import Checker

from t2s.db import schema, send_request

def main():
    requete_str = sys.argv[1]
    path=sys.argv[2] if len(sys.argv)>2 else "data/Chinook_Sqlite.sqlite"

    print("Requête :", requete_str)

    print("-------------------Tokenisation-------------------")
    try:
        jetons = tokenize(requete_str)      # lexer
        for jeton in jetons:
            print(jeton) 
    except (ErreurLexicale) as erreur:
        print("Refusé :", erreur)

    print("------------------Parser-------------------")
    try:
        requete_arbre=parse(jetons)
        print("Requête acceptée par le parser")
    except (ParseError) as erreur:
        print("Refusé :", erreur)
        return



    #--------checker-----------
    print("------------------Récupération du schema+Checker-------------------")

    db = schema(path)
    checker = Checker(db)
    if not checker.check(requete_arbre, silent=False):
        print("Requête refusée par le checker")
        return
    else:
        print("Requête acceptée par le checker")
        

    print("------------------Exécution-------------------")
    try:
        resultat = send_request(path, requete_str)
        print("Résultat de l'exécution :")
        for ligne in resultat:
            print(ligne)
        
    except Exception as erreur:
        print("Erreur lors de l'exécution :", erreur)
        return


if __name__ == "__main__":
    main()

