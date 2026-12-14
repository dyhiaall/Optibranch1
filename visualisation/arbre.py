import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from i18n import tr, nombre

MAX_DESSIN = 31
BLEU, VERT, ROUGE, GRIS = "#24566A", "#2E8B57", "#C0392B", "#6B7B82"
COULEUR = {"branche": BLEU, "entiere": VERT, "irrealisable": ROUGE, "elague": ROUGE,
           "attente": GRIS, "non_borne": ROUGE, "interrompu": "#B7791F"}
LARGEUR_BOITE, HAUTEUR_BOITE, PAS_X, PAS_Y = 2.9, 1.75, 3.2, 2.7


def _solution(x, maxi=4):
    """x1 = 3, x2 = 2 (au plus `maxi` valeurs, les non nulles d'abord si c'est long)."""
    if len(x) <= maxi:
        return ", ".join(f"x{j+1} = {nombre(v)}" for j, v in enumerate(x))
    ids = [j for j, v in enumerate(x) if abs(v) > 1e-9][:maxi]
    return ", ".join(f"x{j+1} = {nombre(x[j])}" for j in ids) + ", …"


def _solution_lignes(x, langue="fr", par_ligne=2, maxi=6):
    """2 variables par ligne. Si c'est long : les non nulles d'abord, puis « autres = 0 »."""
    if len(x) <= maxi:
        textes = [f"x{j+1} = {nombre(v)}" for j, v in enumerate(x)]
    else:
        non_nulles = [j for j, v in enumerate(x) if abs(v) > 1e-9]
        textes = [f"x{j+1} = {nombre(x[j])}" for j in non_nulles[:maxi]]
        textes.append("…" if len(non_nulles) > maxi else tr("autres_zero", langue))
    return [", ".join(textes[i:i + par_ligne]) for i in range(0, len(textes), par_ligne)]


def _lignes(n, langue, maxi):
    """Lignes (texte, couleur, gras) de l'encadré d'un nœud."""
    couleur = COULEUR[n["etat"]]
    titre = tr("noeud_k", langue).format(k=n["id"]) + (f" ({tr('racine', langue)})" if n["parent"] is None else "")
    lignes = [(titre, couleur, True)]
    if n["etat"] == "irrealisable":
        return lignes + [(tr("infaisable_elimine", langue), ROUGE, True)]
    if n["x"] is None:
        return lignes + [(tr("e_" + n["etat"], langue), couleur, True)]
    if len(n["x"]) <= 2:
        lignes += [(tr("relax_lp", langue) + " " + _solution(n["x"]), "#222", False)]
    else:
        lignes += [(tr("relax_lp", langue), "#222", False)]
        lignes += [(t, "#222", False) for t in _solution_lignes(n["x"], langue)]
    lignes += [(f"Z = {nombre(n['z'])}", "#222", False)]
    if n["etat"] == "entiere":
        lignes += [(tr("e_entiere", langue), VERT, True),
                   (tr("bi_maj", langue).format(v=nombre(n["bi"])), VERT, False)]
    elif n["etat"] == "elague":
        lignes += [(tr("elimine_bi", langue).format(s=maxi, v=nombre(n["bi_ref"])), ROUGE, True)]
    elif n["etat"] == "branche":
        lignes += [(tr("fractionnaire", langue), BLEU, True)]
    else:
        lignes += [(tr("e_" + n["etat"], langue), couleur, True)]
    return lignes


def dessiner_arbre(noeuds, langue="fr", resultat=None, sens="Maximisation", jusqu_a=None):
    """Dessine l'arbre. jusqu_a=k : n'affiche que les nœuds 0..k (animation), nœud k en surbrillance.

    Les positions sont calculées sur l'arbre entier : rien ne bouge d'une image à l'autre."""
    comparaison = "≤" if sens == "Maximisation" else "≥"
    pas = 0.34
    # La hauteur des encadrés s'adapte au nombre de lignes (jusqu'à 6 variables affichées)
    texte_noeuds = {n["id"]: _lignes(n, langue, comparaison) for n in noeuds}
    hb = max(HAUTEUR_BOITE, (max(len(v) for v in texte_noeuds.values()) + 0.7) * pas)
    pas_y = hb + 0.95
    enfants = {}
    for n in noeuds:
        enfants.setdefault(n["parent"], []).append(n)
    position, feuilles = {}, [0]

    def placer(n, profondeur):
        fils = sorted(enfants.get(n["id"], []), key=lambda f: "<=" not in f["branche"])
        if not fils:
            x = feuilles[0]
            feuilles[0] += 1
        else:
            x = sum(placer(f, profondeur + 1) for f in fils) / len(fils)
        position[n["id"]] = (x * PAS_X, -profondeur * pas_y)
        return x

    placer(noeuds[0], 0)
    niveaux = 1 - min(y for _, y in position.values()) / pas_y
    largeur = max(feuilles[0] * PAS_X, 9.5)
    hauteur = niveaux * pas_y + 3.6
    fig, ax = plt.subplots(figsize=(largeur * 0.8, hauteur * 0.55))
    ax.set_xlim(-PAS_X / 2, largeur - PAS_X / 2)
    ax.set_ylim(-hauteur + pas_y * 0.9 + 0.3, pas_y * 0.5)
    ax.axis("off")
    ax.set_title(tr("arbre_titre", langue).format(sens=tr("max" if sens == "Maximisation" else "min", langue)),
                 fontsize=13, fontweight="bold", color=BLEU)

    visibles = [n for n in noeuds if jusqu_a is None or n["id"] <= jusqu_a]
    fin = jusqu_a is None or jusqu_a >= noeuds[-1]["id"]
    for n in visibles:                                 # arêtes
        if n["parent"] is not None:
            px, py = position[n["parent"]]
            x, y = position[n["id"]]
            ax.plot([px, x], [py - hb / 2, y + hb / 2], color="#333", lw=1.1, zorder=1)
            ax.text((px + x) / 2, (py + y) / 2, n["branche"].replace("<=", "≤").replace(">=", "≥"),
                    fontsize=9, ha="center", va="center", zorder=2,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    for n in visibles:                                 # encadrés
        x, y = position[n["id"]]
        couleur = COULEUR[n["etat"]]
        actuel = jusqu_a is not None and n["id"] == jusqu_a
        ax.add_patch(FancyBboxPatch((x - LARGEUR_BOITE / 2, y - hb / 2), LARGEUR_BOITE, hb,
                                    boxstyle="round,pad=0.02,rounding_size=0.12",
                                    facecolor="#FFF3C4" if actuel else "white",
                                    edgecolor=couleur, linewidth=3.2 if actuel else 1.6, zorder=3))
        lignes = texte_noeuds[n["id"]]
        haut = y + (len(lignes) - 1) * pas / 2
        for i, (texte, c, gras) in enumerate(lignes):
            ax.text(x, haut - i * pas, texte, fontsize=7.5, ha="center", va="center", color=c,
                    fontweight="bold" if gras else "normal", zorder=4)

    bas = min(y for _, y in position.values()) - hb / 2 - 0.8
    legende = [tr("leg_titre", langue), "▭ " + tr("leg_explore", langue),
               "▭ " + tr("leg_entier", langue), "▭ " + tr("leg_elimine", langue)]
    if fin:
        ax.text(largeur - PAS_X / 2 - 0.1, bas, "\n".join(legende), fontsize=7.5, ha="right", va="top",
                bbox=dict(boxstyle="round", facecolor="white", edgecolor=GRIS, linestyle="--"), zorder=4)
    if fin and resultat is not None and resultat.get("solution") is not None:
        bi = nombre(resultat["objectif"])
        lignes = [tr("concl_bi", langue).format(v=bi)]
        if resultat["statut"] == "optimal":
            lignes += [tr("concl_arret", langue).format(v=bi)]
            lignes += _solution_lignes(resultat["solution"], langue, par_ligne=3, maxi=9)
        ax.text(-PAS_X / 2 + 0.1, bas, "\n".join(lignes), fontsize=8, ha="left", va="top", color=VERT,
                fontweight="bold", bbox=dict(boxstyle="round", facecolor="white", edgecolor=VERT, linestyle="--"),
                zorder=4)
    fig.tight_layout()
    return fig