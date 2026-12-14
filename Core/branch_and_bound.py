"""Branch and Bound pour la programmation linéaire en nombres entiers.

Chaque nœud résout une relaxation continue (simplexe dual HiGHS, via SciPy).
"""
import heapq
import time

import numpy as np
from scipy.optimize import linprog

TOL = 1e-6
MAX_NOEUDS_GARDES = 200


def branch_and_bound(c, A, b, signes, sens="Maximisation", entieres=None, binaires=(),
                     strategie="meilleur", max_noeuds=10000, temps_max=60.0, regle="cours"):
    """entieres : indices des variables entières (None = toutes). binaires : indices 0/1.

    regle="cours" : sépare sur la variable fractionnaire de plus petit indice, sans heuristique
    ni arrondi de la borne (comme dans le cours). regle="fractionnaire" : variable la plus
    fractionnaire, avec heuristique d'arrondi (plus rapide sur les grands problèmes).
    """
    debut = time.perf_counter()
    c, A, b = np.array(c, float), np.array(A, float), np.array(b, float)
    n = c.size
    if n == 0 or b.size == 0 or A.shape != (b.size, n):
        raise ValueError("Dimensions incorrectes")
    if not (np.isfinite(c).all() and np.isfinite(A).all() and np.isfinite(b).all()):
        raise ValueError("Les coefficients doivent être des nombres finis")
    maximiser = sens.lower().startswith("max")
    cout = -c if maximiser else c            # on minimise toujours en interne
    signe_z = -1.0 if maximiser else 1.0

    est_entiere = np.zeros(n, bool)
    est_entiere[list(range(n)) if entieres is None else list(entieres)] = True
    est_entiere[list(binaires)] = True
    bas, haut = np.zeros(n), np.full(n, np.inf)
    haut[list(binaires)] = 1

    signes = np.array([{"≤": "<=", "≥": ">="}.get(s, s) for s in signes])
    inf, sup, eg = signes == "<=", signes == ">=", signes == "="
    if not (inf | sup | eg).all():
        raise ValueError("Signe invalide")
    A_ub = np.vstack([A[inf], -A[sup]])
    b_ub = np.concatenate([b[inf], -b[sup]])
    A_ub, b_ub = (A_ub, b_ub) if b_ub.size else (None, None)
    A_eq, b_eq = (A[eg], b[eg]) if eg.any() else (None, None)
    # Si Z est forcément entier, les bornes peuvent être arrondies (élagage plus fort)
    z_entier = regle != "cours" and np.all((c == 0) | (est_entiere & (c == np.round(c))))

    stats = {"noeuds": 0, "pivots": 0}
    arbre, noeuds = [], {}
    meilleur_x, meilleur = None, np.inf
    incomplet = False

    def relaxer(lb, ub):
        res = linprog(cout, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                      bounds=np.column_stack([lb, ub]), method="highs-ds",
                      options={"presolve": False,
                               "time_limit": max(temps_max - (time.perf_counter() - debut), 0.1)})
        stats["pivots"] += int(res.nit)
        return res

    def noter(parent, branche):
        stats["noeuds"] += 1
        noeud = {"id": stats["noeuds"] - 1, "parent": parent, "branche": branche,
                 "z": None, "x": None, "bi": None, "bi_ref": None, "etat": "attente"}
        noeuds[noeud["id"]] = noeud
        if len(arbre) < MAX_NOEUDS_GARDES:
            arbre.append(noeud)
        return noeud

    def borne_de(valeur):
        return np.ceil(valeur - TOL) if z_entier else valeur

    def realisable(x):
        v = A @ x
        marge = 1e-7
        return bool(np.all(v[inf] <= b[inf] + marge) and np.all(v[sup] >= b[sup] - marge)
                    and np.all(np.abs(v[eg] - b[eg]) <= marge))

    file, compteur, relaxation = [], 0, None

    def evaluer(parent, branche, lb, ub, est_gauche=False):
        """Résout la relaxation d'un nouveau nœud et décide de son sort."""
        nonlocal meilleur, meilleur_x, compteur, incomplet, relaxation
        noeud = noter(parent, branche)
        res = relaxer(lb, ub)
        if res.status == 2:
            noeud["etat"] = "irrealisable"
            return "irrealisable"
        if res.status == 3:
            noeud["etat"] = "non_borne"
            return "non_borne"
        if res.status != 0:
            noeud["etat"], incomplet = "interrompu", True
            return "interrompu"
        x = res.x
        noeud["z"] = float(signe_z * res.fun) + 0.0
        noeud["x"] = [float(v) + 0.0 for v in x]
        if parent is None:
            relaxation = noeud["z"]
        if borne_de(res.fun) >= meilleur - 1e-9:
            noeud["etat"], noeud["bi_ref"] = "elague", signe_z * meilleur
            return "ok"
        ecarts = np.where(est_entiere, np.abs(x - np.round(x)), 0.0)
        if ecarts.max() <= TOL:
            sol = np.where(est_entiere, np.round(x), x)
            meilleur, meilleur_x = float(cout @ sol), sol
            noeud["x"], noeud["bi"] = sol.tolist(), signe_z * meilleur + 0.0
            noeud["etat"] = "entiere"
            return "ok"
        # Heuristique : l'arrondi inférieur donne parfois une solution entière rapidement
        arrondi = np.where(est_entiere, np.floor(x + TOL), x)
        if regle != "cours" and np.all(arrondi >= lb - TOL) and realisable(arrondi) and cout @ arrondi < meilleur - 1e-9:
            meilleur, meilleur_x = float(cout @ arrondi), arrondi
        # Variable de branchement : la plus fractionnaire
        if regle == "cours":
            j = int(np.nonzero(ecarts > TOL)[0][0])
        else:
            j = int(np.argmax(np.where(ecarts > TOL, 0.5 - np.abs(x - np.floor(x) - 0.5), -1)))
        compteur += 1
        # Profondeur : le nœud le plus récent d'abord, et la branche « <= » avant « >= »
        base = noeud["id"] - (0 if est_gauche else 1)
        priorite = (borne_de(res.fun), res.fun, compteur) if strategie == "meilleur" \
            else (-base, 0 if est_gauche else 1)
        heapq.heappush(file, (priorite, compteur, res.fun, noeud, j, x[j], lb, ub))
        noeud["etat"] = "attente"
        return "ok"

    racine = evaluer(None, "", bas, haut)
    while file:
        if stats["noeuds"] + 2 > max_noeuds or time.perf_counter() - debut >= temps_max:
            incomplet = True
            break
        if meilleur_x is None and regle != "cours" and strategie == "meilleur":
            # Tant qu'aucune solution entière n'est connue : plongée en profondeur (nœud le plus récent)
            element = max(file, key=lambda f: f[1])
            file.remove(element)
            heapq.heapify(file)
        else:
            element = heapq.heappop(file)
        _, _, valeur, noeud, j, xj, lb, ub = element
        if borne_de(valeur) >= meilleur - 1e-9:
            noeud["etat"], noeud["bi_ref"] = "elague", signe_z * meilleur
            continue
        noeud["etat"] = "branche"
        gauche_ub, droite_lb = ub.copy(), lb.copy()
        gauche_ub[j], droite_lb[j] = np.floor(xj), np.ceil(xj)
        branches = [(f"x{j+1} <= {int(np.floor(xj))}", lb, gauche_ub, True),
                    (f"x{j+1} >= {int(np.ceil(xj))}", droite_lb, ub, False)]
        for texte, l, u, gauche in branches:
            evaluer(noeud["id"], texte, l, u, gauche)

    # Meilleure borne encore possible parmi les nœuds non explorés
    ouvertes = [borne_de(f[2]) for f in file if borne_de(f[2]) < meilleur - 1e-9]
    if not ouvertes:
        for f in file:
            f[3]["etat"] = "elague"
            f[3]["bi_ref"] = None if meilleur_x is None else signe_z * meilleur
    if racine in ("non_borne", "irrealisable"):
        statut = racine
    elif ouvertes or incomplet:
        statut = "limite" if meilleur_x is not None else "limite_sans_solution"
    else:
        statut = "optimal" if meilleur_x is not None else "irrealisable"

    ecart = None
    if statut == "optimal":
        ecart = 0.0
    elif statut == "limite" and ouvertes and not incomplet_sans_borne(arbre):
        ecart = abs(meilleur - min(ouvertes)) / max(abs(meilleur), 1e-9) * 100

    solution = None if meilleur_x is None or statut == "non_borne" else (meilleur_x + 0.0).tolist()
    return {"statut": statut, "solution": solution,
            "objectif": None if solution is None else float(c @ meilleur_x) + 0.0,
            "relaxation": relaxation, "noeuds": stats["noeuds"], "iterations": stats["pivots"],
            "ecart": ecart, "arbre": arbre, "temps": time.perf_counter() - debut,
            "utilisation": None if solution is None else (A @ meilleur_x).tolist()}


def incomplet_sans_borne(arbre):
    """Un nœud interrompu n'a pas de borne : l'écart ne peut pas être garanti."""
    return any(n["etat"] == "interrompu" for n in arbre)