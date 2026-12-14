import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "historique.db"


@contextmanager
def connecter():
    cx = sqlite3.connect(DB_PATH)
    try:
        with cx:
            yield cx
    finally:
        cx.close()


def initialiser_base():
    with connecter() as cx:
        cx.execute("""CREATE TABLE IF NOT EXISTS problemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, date_creation TEXT, donnees TEXT)""")


def enregistrer_probleme(donnees):
    """donnees : problème et résultat (sans l'arbre)."""
    resume = dict(donnees, r={k: v for k, v in donnees["r"].items() if k not in ("arbre", "utilisation")})
    with connecter() as cx:
        cx.execute("INSERT INTO problemes (date_creation, donnees) VALUES (?, ?)",
                   (datetime.now().strftime("%d/%m/%Y %H:%M"), json.dumps(resume)))


def obtenir_historique(limite=10, debut=0):
    with connecter() as cx:
        lignes = cx.execute("SELECT * FROM problemes ORDER BY id DESC LIMIT ? OFFSET ?",
                            (limite, debut)).fetchall()
    return [dict(json.loads(d), id=i, date=date) for i, date, d in lignes]


def compter():
    with connecter() as cx:
        return cx.execute("SELECT COUNT(*) FROM problemes").fetchone()[0]


def obtenir_probleme(identifiant):
    with connecter() as cx:
        ligne = cx.execute("SELECT donnees FROM problemes WHERE id = ?", (identifiant,)).fetchone()
    return json.loads(ligne[0]) if ligne else None


def supprimer_probleme(identifiant):
    with connecter() as cx:
        cx.execute("DELETE FROM problemes WHERE id = ?", (identifiant,))
