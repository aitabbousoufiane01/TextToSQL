
from ast import Dict
from t2s.nodes import Select


class Checker:
    def __init__(self, bd: dict[str, list[str]]):
        self.requete: Select = None
        self.erreurs: list[Exception] = []
        self.bd: dict[str, list[str]] = bd  # nom de table -> liste de colonnes

    def check_table(self):
        if not self.requete.table in self.bd:
            self.erreurs.append(Exception(f"Table {self.requete.table} non trouvée"))   
            return False
        return True
        

    def check_columns_select(self):
        "vérifie que les colonnes après from sont dans la table après select"
        for column in self.requete.columns:
            if column not in self.bd[self.requete.table]:
                self.erreurs.append(Exception(f"Colonne {column} non trouvée dans la table {self.requete.table}"))
                return False
        return True
            
    def check_columns_where(self):
        "vérifie que la colonne après where est dans la table après select"
        if self.requete.where:
            if self.requete.where.column not in self.bd[self.requete.table]:
                self.erreurs.append(Exception(f"Colonne {self.requete.where.column} non trouvée dans la table {self.requete.table}"))
                return False
        return True

    def check(self, requete: Select, silent=False):
        self.requete = requete
        self.erreurs = []
        alright = True
        alright =self.check_table()
        alright =alright and self.check_columns_select()
        alright =alright and self.check_columns_where()

        if not silent and len(self.erreurs)>0:
            for erreur in self.erreurs:
                print(erreur)
        
        return alright



class Chinook_checker(Checker):
    def __init__(self):
        super().__init__({
            "Customer": ["CustomerId", "FirstName", "LastName", "Country"],
            "Track": ["TrackId", "Name", "Composer", "UnitPrice"],
        })


