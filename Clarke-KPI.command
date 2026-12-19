#!/bin/bash

# Clarke KPI - Script de lancement pour macOS
# Double-cliquez sur ce fichier depuis le Finder pour lancer l'application.
# uv (https://docs.astral.sh/uv/) est requis : il est installé
# automatiquement s'il est absent de la machine.
# L'environnement virtuel (.venv) est créé, mis à jour ou réparé par
# « uv sync », y compris après un déplacement ou un renommage du dossier.
# Le code (git pull) est mis à jour automatiquement si nécessaire —
# désactivable avec CLARKE_KPI_SANS_MISE_A_JOUR=1

# Obtenir le dossier où se trouve ce script
cd "$(dirname "$0")" || exit 1

# --- Localiser uv : PATH, ~/.local/bin, ~/.cargo/bin ---
uv_chemin() {
    if command -v uv >/dev/null 2>&1; then
        command -v uv
    elif [ -x "$HOME/.local/bin/uv" ]; then
        echo "$HOME/.local/bin/uv"
    elif [ -x "$HOME/.cargo/bin/uv" ]; then
        echo "$HOME/.cargo/bin/uv"
    fi
}

UV="$(uv_chemin)"

# --- Installation automatique d'uv s'il est absent ---
if [ -z "$UV" ]; then
    echo "uv est requis : installation automatique..."
    if curl -LsSf https://astral.sh/uv/install.sh | sh; then
        # L'installateur place uv dans ~/.local/bin (ou ~/.cargo/bin),
        # absent du PATH de ce script : on l'augmente puis on re-cherche.
        export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
        UV="$(uv_chemin)"
    fi
fi

if [ -z "$UV" ]; then
    echo "Installation de uv impossible (connexion ?). Installez-le manuellement :"
    echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo "Une fois la connexion rétablie, un simple relancement de Clarke-KPI.command"
    echo "réussira l'installation sans manipulation supplémentaire."
    echo ""
    echo "Appuyez sur Entrée pour fermer cette fenêtre..."
    read
    exit 1
fi

# --- Mise à jour automatique du code (désactivable avec CLARKE_KPI_SANS_MISE_A_JOUR=1) ---
if [ -z "$CLARKE_KPI_SANS_MISE_A_JOUR" ]; then

    # Mettre à jour le code si le dépôt distant a bougé
    if [ -d .git ]; then
        # lowSpeed* borne un éventuel transfert bloqué (~30 s, car macOS
        # n'a pas la commande timeout)
        if git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 fetch --quiet origin 2>/dev/null; then
            BRANCHE=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
            AMONT=$(git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' 2>/dev/null)
            if [ -z "$AMONT" ]; then
                AMONT="origin/$BRANCHE"
            fi
            RETARD=$(git rev-list --count "HEAD..$AMONT" 2>/dev/null)
            if [ -n "$RETARD" ] && [ "$RETARD" -gt 0 ] 2>/dev/null; then
                echo "Mise à jour du code depuis origin..."
                if git pull --ff-only --quiet origin "$BRANCHE"; then
                    # Le pull a pu modifier ce script en cours de lecture :
                    # on le ré-exécute une fois pour poursuivre avec le
                    # nouveau code (garde-fou _CLARKE_KPI_MAJ_REEXEC anti-boucle)
                    if [ -z "$_CLARKE_KPI_MAJ_REEXEC" ]; then
                        _CLARKE_KPI_MAJ_REEXEC=1 exec bash "$0"
                    fi
                else
                    echo "Attention : git pull impossible (modifications locales ?), lancement avec le code actuel"
                fi
            fi
        else
            echo "Attention : remote origin injoignable, lancement avec le code actuel"
        fi
    fi
fi

# --- Environnement virtuel : création, mise à jour ou réparation ---
# uv sync est inopérant quand tout est à jour ; il reconstruit .venv en
# quelques secondes si le dossier du projet a été déplacé. Il s'exécute
# toujours, même avec CLARKE_KPI_SANS_MISE_A_JOUR=1 : c'est le seul moyen
# d'obtenir un environnement utilisable au premier lancement.
if ! "$UV" sync; then
    echo "Attention : synchronisation de l'environnement impossible (connexion ?)"
fi

# Lancer l'application Clarke KPI
if [ -x .venv/bin/clarke-kpi ]; then
    .venv/bin/clarke-kpi
else
    echo "Erreur : l'environnement n'a pas pu être préparé (.venv/bin/clarke-kpi absent)."
    echo ""
    echo "Appuyez sur Entrée pour fermer cette fenêtre..."
    read
    exit 1
fi

# Garder le terminal ouvert après la fermeture de l'application
echo ""
echo "Appuyez sur Entrée pour fermer cette fenêtre..."
read
