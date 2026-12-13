import sqlite3

def schema(path):
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()

        resultat = {}
        for (table,) in tables:
            lignes = connection.execute(f'PRAGMA table_info("{table}")')
            resultat[table] = [ligne[1] for ligne in lignes]
        return resultat
    finally:
        connection.close()


def send_request(path, requete):
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        cursor = connection.cursor()
        cursor.execute(requete)
        return cursor.fetchall()
    finally:
        connection.close()


