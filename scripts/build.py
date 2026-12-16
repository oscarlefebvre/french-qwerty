#!/usr/bin/env python3
"""Valide les listes de mots et génère les .plist (remplacements de texte macOS).

    python3 scripts/build.py           valide puis génère les .plist
    python3 scripts/build.py --check   valide seulement
"""
import plistlib
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUS = ROOT / "exclus.txt"
DICO_ANGLAIS = Path("/usr/share/dict/words")  # présent sur macOS

# (liste de mots, .plist généré, signaler les mots qui existent en anglais ?)
LISTES = [
    ("mots.txt", "french-qwerty.plist", True),
    ("mots-optionnels.txt", "french-qwerty-optionnel.plist", False),
]


def raccourci(mot):
    """« Déjà » -> « deja » : ce que l'on tape sur un clavier QWERTY."""
    mot = mot.lower().replace("œ", "oe").replace("æ", "ae")
    decompose = unicodedata.normalize("NFD", mot)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def lire(chemin):
    """Renvoie [(numéro de ligne, mot)] sans les commentaires ni les lignes vides."""
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    for numero, ligne in enumerate(lignes, 1):
        mot = ligne.split("#", 1)[0].strip()
        if mot:
            yield numero, unicodedata.normalize("NFC", mot)


def separer(ligne):
    """« maniéré <- maniére » -> (« maniéré », « maniére ») ; « déjà » -> (« déjà », None)."""
    if "<-" not in ligne:
        return ligne, None
    mot, tape = (morceau.strip() for morceau in ligne.split("<-", 1))
    return mot, tape


def valider_variante(ou, mot, tape, court, vus, mots_listes):
    """Forme rare (« maniéré ») tapée avec un accent (« maniére ») : renvoie les erreurs."""
    erreurs = []
    if not tape or raccourci(tape) != court:
        erreurs.append(f"{ou} : « {tape} » doit être « {mot} » avec des accents en moins")
    elif tape == court:
        erreurs.append(
            f"{ou} : « {tape} » n'a aucun accent, il faut en garder au moins un "
            f"(« {court} » est le raccourci de la forme courante)"
        )
    elif tape == mot:
        erreurs.append(f"{ou} : « {tape} » est déjà le mot, rien à remplacer")
    elif tape in mots_listes:
        erreurs.append(f"{ou} : « {tape} » est un mot de la liste, il serait remplacé")
    elif tape in vus:
        erreurs.append(f"{ou} : même raccourci « {tape} » que {vus[tape]}")
    if court not in vus:
        erreurs.append(
            f"{ou} : la forme courante (raccourci « {court} ») doit être listée juste avant"
        )
    return erreurs


def valider(nom, vus, exclus, anglais, mots_listes):
    """`vus` (raccourci -> « mot » (fichier)) est partagé entre les listes."""
    erreurs, avertissements, entrees = [], [], []
    precedent = ""
    for numero, ligne in lire(ROOT / nom):
        mot, tape = separer(ligne)
        court = raccourci(mot)
        ou = f"{nom}:{numero} « {ligne} »"
        if not re.fullmatch(r"[a-z]+", court):
            erreurs.append(f"{ou} : un seul mot, lettres uniquement")
            continue
        if tape is not None:
            erreurs += valider_variante(ou, mot, tape, court, vus, mots_listes)
            if court < precedent:
                erreurs.append(f"{ou} : à placer avant « {precedent} » (ordre alphabétique)")
            vus.setdefault(tape, f"« {ligne} » ({nom})")
            entrees.append({"phrase": mot, "shortcut": tape})
            continue
        if court == mot:
            erreurs.append(f"{ou} : le mot n'a pas d'accent, rien à remplacer")
        if court in exclus:
            erreurs.append(f"{ou} : « {court} » est dans exclus.txt (la raison y figure)")
        if court in vus:
            erreurs.append(
                f"{ou} : même raccourci « {court} » que {vus[court]} "
                "(doublon, ou mot à plusieurs formes accentuées)"
            )
        if court < precedent:
            erreurs.append(f"{ou} : à placer avant « {precedent} » (ordre alphabétique)")
        if court in anglais:
            avertissements.append(
                f"{ou} : « {court} » semble exister en anglais, "
                "à vérifier (sa place est peut-être dans mots-optionnels.txt)"
            )
        vus.setdefault(court, f"« {mot} » ({nom})")
        precedent = max(precedent, court)
        entrees.append({"phrase": mot, "shortcut": court})
    return entrees, erreurs, avertissements


def main():
    exclus = {raccourci(mot) for _, mot in lire(EXCLUS)}
    anglais = set()
    if DICO_ANGLAIS.exists():
        anglais = {m.lower() for m in DICO_ANGLAIS.read_text().split()}

    mots_listes = {
        separer(ligne)[0] for nom, _, _ in LISTES for _, ligne in lire(ROOT / nom)
    }
    vus, resultats, erreurs = {}, [], []
    for nom, plist, verifier_anglais in LISTES:
        entrees, err, avertissements = valider(
            nom, vus, exclus, anglais if verifier_anglais else set(), mots_listes
        )
        for message in avertissements:
            print(f"attention : {message}")
        erreurs += err
        resultats.append((nom, plist, entrees))

    for message in erreurs:
        print(f"erreur : {message}")
    if erreurs:
        return 1
    for nom, plist, entrees in resultats:
        if "--check" not in sys.argv:
            with (ROOT / plist).open("wb") as fichier:
                plistlib.dump(entrees, fichier)
        print(f"{nom} : {len(entrees)} mots valides")
    return 0


if __name__ == "__main__":
    sys.exit(main())
