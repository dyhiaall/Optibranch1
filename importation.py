"""Lecture d'un fichier d'exercice (Excel, CSV ou texte) avec contrôle des erreurs."""
import re
from io import BytesIO, StringIO

import numpy as np
import pandas as pd

MAX_TAILLE = 1000
SIGNES = {"<=": "≤", "=<": "≤", "≤": "≤", ">=": "≥", "=>": "≥", "≥": "≥", "=": "="}
NOMBRE = r"(?:\d+(?:[.,]\d+)?(?:/\d+)?)"
TERME = re.compile(rf"([+-]?)({NOMBRE})?\*?x_?(\d+)")

MODELE_TEXTE = """max 3x1 + 2x2
x1 + x2 <= 4
x1 <= 2
x2 <= 3
"""

MESSAGES = {
    "ligne": ("Ligne {0} illisible : {1}", "Line {0} cannot be read: {1}"),
    "objectif": ("La première ligne doit commencer par max ou min.", "The first line must start with max or min."),
    "vide": ("Il faut un objectif et au moins une contrainte.", "An objective and at least one constraint are required."),
    "taille": ("Maximum {0} variables et {0} contraintes.", "Maximum {0} variables and {0} constraints."),
    "colonnes": ("Colonnes attendues : x1, x2, ..., signe, rhs.", "Expected columns: x1, x2, ..., signe, rhs."),
    "cellule": ("Valeur invalide à la ligne {0}, colonne {1}.", "Invalid value at row {0}, column {1}."),
    "signe": ("Signe invalide à la ligne {0}.", "Invalid sign at row {0}."),
    "fichier": ("Fichier impossible à ouvrir.", "The file cannot be opened."),
}


def _erreur(langue, cle, *args):
    return ValueError(MESSAGES[cle][langue == "en"].format(*args))


def _valeur(texte):
    texte = str(texte).strip().replace(",", ".")
    if "/" in texte:
        haut, bas = texte.split("/")
        if float(bas) == 0:
            raise ValueError
        return float(haut) / float(bas)
    v = float(texte)
    if not np.isfinite(v):
        raise ValueError
    return v


def _expression(texte, numero, langue):
    """Transforme '3x1 - x4' en {0: 3.0, 3: -1.0}."""
    termes, position = {}, 0
    for t in TERME.finditer(texte):
        signe, coefficient, indice = t.groups()
        j = int(indice) - 1
        # Aucun caractère ignoré et un signe obligatoire entre deux termes
        if t.start() != position or (position and not signe) or j < 0:
            raise _erreur(langue, "ligne", numero, texte)
        if j >= MAX_TAILLE:
            raise _erreur(langue, "taille", MAX_TAILLE)
        try:
            v = _valeur(coefficient) if coefficient else 1.0
        except ValueError:
            raise _erreur(langue, "ligne", numero, texte)
        termes[j] = termes.get(j, 0.0) + (-v if signe == "-" else v)
        position = t.end()
    if not termes or position != len(texte):
        raise _erreur(langue, "ligne", numero, texte)
    return termes


def _lire_texte(contenu, langue):
    lignes = []
    for numero, brute in enumerate(contenu.splitlines(), 1):
        ligne = brute.split("#")[0].lower().replace("−", "-")
        ligne = re.sub(r"\s+", "", ligne)
        # Les conditions de non-négativité (x1, x2 >= 0) sont implicites
        if not ligne or re.fullmatch(r"x_?\d+(,(\.\.\.,)?x_?\d+)*(>=|≥)0", ligne):
            continue
        if ligne.rstrip(":") in ("st", "s.t.", "sc", "s.c.", "subjectto", "souscontraintes"):
            continue
        lignes.append((numero, ligne))
    if len(lignes) < 2:
        raise _erreur(langue, "vide")
    numero, premiere = lignes[0]
    debut = re.match(r"(maximiser|maximize|maximise|max|minimiser|minimize|minimise|min)(z=)?", premiere)
    if not debut:
        raise _erreur(langue, "objectif")
    sens = "Maximisation" if debut.group(1).startswith("max") else "Minimisation"
    objectif = _expression(premiere[debut.end():], numero, langue)
    contraintes, signes, b = [], [], []
    for numero, ligne in lignes[1:]:
        parties = re.split(r"(<=|>=|=<|=>|≤|≥|=)", ligne)
        if len(parties) != 3:
            raise _erreur(langue, "ligne", numero, ligne)
        contraintes.append(_expression(parties[0], numero, langue))
        signes.append(SIGNES[parties[1]])
        try:
            b.append(_valeur(parties[2]))
        except ValueError:
            raise _erreur(langue, "ligne", numero, ligne)
    if len(b) > MAX_TAILLE:
        raise _erreur(langue, "taille", MAX_TAILLE)
    n = 1 + max(max(e) for e in contraintes + [objectif])
    dense = lambda e: [e.get(j, 0.0) for j in range(n)]
    return dense(objectif), [dense(e) for e in contraintes], b, signes, sens


def _lire_tableau(df, langue):
    df = df.dropna(how="all")
    noms = [str(c).strip().lower() for c in df.columns]
    n = len(noms) - 2
    if n < 1 or noms[-2] not in ("signe", "sign") or noms[-1] != "rhs":
        raise _erreur(langue, "colonnes")
    m = len(df) - 1
    if m < 1:
        raise _erreur(langue, "vide")
    if n > MAX_TAILLE or m > MAX_TAILLE:
        raise _erreur(langue, "taille", MAX_TAILLE)

    def lire(i, j):
        try:
            return _valeur(df.iat[i, j])
        except (ValueError, TypeError):
            # +2 : ligne d'en-tête et numérotation à partir de 1
            raise _erreur(langue, "cellule", df.index[i] + 2, df.columns[j])

    A, b, signes = [], [], []
    for i in range(m):
        A.append([lire(i, j) for j in range(n)])
        signe = str(df.iat[i, n]).strip()
        if signe not in SIGNES:
            raise _erreur(langue, "signe", df.index[i] + 2)
        signes.append(SIGNES[signe])
        b.append(lire(i, n + 1))
    return [lire(m, j) for j in range(n)], A, b, signes, None


def lire_fichier(nom, donnees, langue="fr"):
    """Retourne (c, A, b, signes, sens). sens vaut None pour Excel et CSV."""
    nom = nom.lower()
    try:
        if nom.endswith(".xlsx"):
            df = pd.read_excel(BytesIO(donnees), dtype=object)
        else:
            try:
                texte = donnees.decode("utf-8-sig")
            except UnicodeDecodeError:
                texte = donnees.decode("cp1252")
            if nom.endswith(".txt"):
                return _lire_texte(texte, langue)
            # Excel en français sépare les colonnes par des points-virgules
            separateur = ";" if ";" in texte.split("\n")[0] else ","
            df = pd.read_csv(StringIO(texte), sep=separateur, dtype=str, skip_blank_lines=False)
    except ValueError as erreur:
        if nom.endswith(".txt"):
            raise
        raise _erreur(langue, "fichier") from erreur
    except Exception as erreur:
        raise _erreur(langue, "fichier") from erreur
    return _lire_tableau(df, langue)


def modele_excel():
    df = pd.DataFrame([[1, 1, "<=", 4], [1, 0, "<=", 2], [0, 1, "<=", 3], [3, 2, "=", 0]],
                      columns=["x1", "x2", "signe", "rhs"])
    tampon = BytesIO()
    df.to_excel(tampon, index=False)
    return tampon.getvalue()
