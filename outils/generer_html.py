"""Génération des versions HTML de la documentation et du CHANGELOG.

Convertit toutes les sources markdown couvertes — le dossier
``documentation/`` (index général, volets ``technique/`` et
``utilisateur/``), ``CHANGELOG.md`` et le ``README.md`` racine — en
pages HTML autonomes, écrites en miroir dans ``documentation/html/``.

Lancement usuel, depuis la racine du projet :

    .venv/bin/python -m outils.generer_html

Le script est rejouable : la sortie est déterministe (aucun
horodatage) et les pages orphelines — dont la source markdown a
disparu — sont supprimées. Les schémas ``mermaid`` sont rendus en
diagrammes par la bibliothèque embarquée ``mermaid.min.js``,
présente dans le dossier de sortie.
"""

from __future__ import annotations

import html as _html
import os
import re
import sys
from pathlib import Path

import markdown

#: Extensions de conversion : tableaux et blocs de code clôturés.
EXTENSIONS_MARKDOWN = ("tables", "fenced_code")

#: Polices de la charte embarquées (sous-ensemble latin, dossier
#: ``documentation/html/polices/``) : le préfixe ``__PREFIXE__`` est
#: remplacé par le chemin relatif propre à chaque page. Fraunces 600
#: sert les titres, Red Hat Display 400 le corps et 700 le gras.
FONTES_CSS = """
@font-face {
    font-family: "Fraunces";
    font-style: normal;
    font-weight: 600;
    src: url("__PREFIXE__polices/fraunces-600.woff2") format("woff2");
}
@font-face {
    font-family: "Red Hat Display";
    font-style: normal;
    font-weight: 400;
    src: url("__PREFIXE__polices/red-hat-display-400.woff2")
        format("woff2");
}
@font-face {
    font-family: "Red Hat Display";
    font-style: normal;
    font-weight: 700;
    src: url("__PREFIXE__polices/red-hat-display-700.woff2")
        format("woff2");
}
"""

#: Feuille de style embarquée dans chaque page : charte graphique
#: Cécile Plessis Photographe (palette, motif millimétré, Fraunces et
#: Red Hat Display), lisible hors ligne.
STYLE_CSS = """
:root {
    --jaune: #ECD981;
    --bleu: #C1D3CE;
    --vert-clair: #D1CF95;
    --vert: #879675;
    --beige: #F4F2ED;
    --sapin: #353F38;
    --sapin-doux: #757B74;
    --vert-fonce: #475836;
    --bord-clair: #D0D3C5;
    --encre: var(--sapin);
    --encre-doux: var(--sapin-doux);
    --fond: var(--beige);
    --carte: #FBFBF9;
    --bord: var(--bord-clair);
    --accent: var(--vert-fonce);
}
* { box-sizing: border-box; }
body {
    margin: 0;
    font-family: "Red Hat Display", "Segoe UI", system-ui,
        -apple-system, sans-serif;
    color: var(--encre);
    background-color: var(--fond);
    background-image:
        linear-gradient(rgba(135, 150, 117, .07) 1px, transparent 1px),
        linear-gradient(90deg, rgba(135, 150, 117, .07) 1px, transparent 1px);
    background-size: 24px 24px;
    line-height: 1.5;
}
main.contenu {
    width: 85%;
    margin: 1.5rem auto 3rem;
    padding: 1.5rem 2rem;
    background: var(--carte);
    border: 1px solid var(--bord);
    border-radius: 12px;
    box-shadow: 0 1px 3px rgba(53, 63, 56, .08);
}
h1, h2 {
    font-family: "Fraunces", Georgia, "Times New Roman", serif;
    font-weight: 600;
}
h1 {
    border-bottom: 2px solid var(--bord);
    padding-bottom: 0.3em;
    letter-spacing: .01em;
}
h2 {
    border-bottom: 1px solid var(--bord);
    padding-bottom: 0.2em;
    margin-top: 1.8em;
}
a {
    color: var(--accent);
}
table {
    border-collapse: collapse;
    margin: 1em 0;
}
th, td {
    border: 1px solid var(--bord);
    padding: 0.4em 0.7em;
}
th {
    background: #E3E8E3;
}
code {
    background: #EAE6DC;
    border-radius: 4px;
    padding: 0.1em 0.3em;
    font-size: 0.9em;
}
pre {
    background: #EAE6DC;
    border: 1px solid var(--bord);
    border-radius: 8px;
    padding: 0.8em 1em;
    overflow-x: auto;
}
pre code {
    background: none;
    padding: 0;
}
pre.mermaid {
    background: none;
    border: none;
    padding: 0;
    overflow: visible;
    text-align: center;
}
blockquote {
    border-left: 4px solid var(--vert);
    margin: 1em 0;
    padding: 0.2em 1em;
    color: var(--encre-doux);
}
img {
    max-width: 100%;
}
"""

#: Liens à réécrire : cibles locales uniquement (pas de schéma d'URL).
_MOTIF_HREF = re.compile(r'href="([^"]+)"')

#: Blocs de code mermaid, convertis en blocs de diagramme à rendre.
_MOTIF_MERMAID = re.compile(
    r'<pre><code class="language-mermaid">(.*?)</code></pre>',
    re.DOTALL,
)


def _chemin_html(_source: Path, _racine: Path) -> Path:
    """Chemin de la page HTML générée pour une source markdown.

    :param _source: fichier markdown couvert (sous ``documentation/``,
        ``CHANGELOG.md`` ou ``README.md`` à la racine).
    :param _racine: racine du dépôt.
    :returns: chemin de la page sous ``documentation/html/`` ;
        ``CHANGELOG.md`` devient ``changelog.html`` et le README
        racine devient ``accueil.html``.
    """
    if _source.name == "CHANGELOG.md":
        return _racine / "documentation" / "html" / "changelog.html"
    if _source.parent == _racine and _source.name == "README.md":
        return _racine / "documentation" / "html" / "accueil.html"
    _relatif = _source.relative_to(_racine / "documentation")
    return (
        _racine
        / "documentation"
        / "html"
        / _relatif.with_suffix(".html")
    )


def _prefixe_polices(_page: Path, _dossier_html: Path) -> str:
    """Chemin relatif d'une page vers le dossier des pages générées.

    Les polices embarquées vivent à la racine de ce dossier : une page
    à la racine les référence par ``polices/…``, une page un niveau
    plus bas par ``../polices/…``.

    :param _page: chemin de la page HTML générée.
    :param _dossier_html: chemin du dossier des pages générées.
    :returns: le préfixe relatif, suivi d'un slash (vide à la racine).
    """
    _relatif = os.path.relpath(_dossier_html, _page.parent)
    return "" if _relatif == "." else f"{_relatif}/"


def _titre_page(_texte: str, _source: Path) -> str:
    """Titre de la page : premier titre de niveau 1, sinon le nom."""
    _motif = re.search(r"^# (.+)$", _texte, re.MULTILINE)
    if _motif:
        return _motif.group(1).strip()
    return _source.stem


def _assembler_page(
    _titre: str, _corps: str, _pied: str = "", _prefixe: str = ""
) -> str:
    """Assemble une page HTML autonome (style embarqué, hors ligne).

    :param _titre: titre de la page (échappé avant insertion).
    :param _corps: corps HTML converti.
    :param _pied: balises de script à insérer en fin de page (rendu
        des schémas mermaid), vide si la page n'en contient pas.
    :param _prefixe: chemin relatif de la page vers le dossier des
        pages générées (racine des polices embarquées), vide à la
        racine (par ex. ``../`` un niveau plus bas).
    :returns: la page HTML complète.
    """
    _style = (FONTES_CSS + STYLE_CSS).replace("__PREFIXE__", _prefixe)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="fr">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,'
        ' initial-scale=1">\n'
        f"<title>{_html.escape(_titre)}</title>\n"
        f"<style>{_style}</style>\n"
        "</head>\n"
        "<body>\n"
        '<main class="contenu">\n'
        f"{_corps}\n"
        "</main>\n"
        f"{_pied}"
        "</body>\n"
        "</html>\n"
    )


def _reecrire_liens(
    _corps: str, _source: Path, _cibles: dict[Path, Path]
) -> str:
    """Réécrit les liens relatifs pointant vers des sources couvertes.

    Un lien vers un ``.md`` couvert devient un lien vers sa page HTML ;
    un lien vers un dossier couvert (``technique/``) devient un lien
    vers la page HTML de son ``README.md``. Les autres liens (URL
    externes, ancres, fichiers non couverts) restent inchangés.

    :param _corps: corps HTML converti de la page.
    :param _source: fichier markdown d'origine.
    :param _cibles: correspondances chemin source → chemin page HTML.
    :returns: le corps HTML avec les liens réécrits.
    """

    def _remplacer(_concordance: re.Match) -> str:
        _lien = _concordance.group(1)
        _chemin_txt, _sep, _ancre = _lien.partition("#")
        if not _chemin_txt or "://" in _lien or _lien.startswith("mailto:"):
            return _concordance.group(0)
        _candidat = Path(
            os.path.normpath(_source.parent / _chemin_txt)
        )
        _page = _cibles.get(_candidat)
        if _page is None:
            _page = _cibles.get(_candidat / "README.md")
        if _page is None:
            return _concordance.group(0)
        _relatif = os.path.relpath(
            _page, _cibles[_source].parent
        )
        _nouveau = f"{_relatif}#{_ancre}" if _ancre else _relatif
        return f'href="{_nouveau}"'

    return _MOTIF_HREF.sub(_remplacer, _corps)


def _decouvrir_sources(_racine: Path) -> list[Path]:
    """Liste les sources markdown couvertes, triées par chemin.

    :param _racine: racine du dépôt.
    :returns: le ``README.md`` racine, les fichiers
        ``documentation/**/*.md`` puis ``CHANGELOG.md``.
    :raises FileNotFoundError: si une source attendue est absente
        (README racine, dossier ``documentation/``, ``CHANGELOG.md``).
    """
    _attends = [_racine / "README.md", _racine / "CHANGELOG.md"]
    _dossier = _racine / "documentation"
    if not _dossier.is_dir():
        raise FileNotFoundError(
            f"dossier documentation absent : {_dossier}"
        )
    for _fichier in _attends:
        if not _fichier.is_file():
            raise FileNotFoundError(f"source absente : {_fichier}")
    _sources = sorted(_dossier.rglob("*.md"))
    _sources = [
        _s for _s in _sources if _dossier.joinpath("html") not in _s.parents
    ]
    _sources.append(_racine / "README.md")
    _sources.append(_racine / "CHANGELOG.md")
    return _sources


def generer(_racine: Path) -> list[Path]:
    """Génère les pages HTML de toutes les sources couvertes.

    La conversion se fait intégralement en mémoire : rien n'est
    écrit tant que chaque page n'a pas été produite sans erreur. Les
    pages orphelines sont ensuite supprimées.

    :param _racine: racine du dépôt.
    :returns: la liste triée des pages écrites.
    """
    _racine = Path(_racine).resolve()
    _sources = _decouvrir_sources(_racine)
    _cibles = {
        _source: _chemin_html(_source, _racine) for _source in _sources
    }
    _bibliotheque = _racine / "documentation" / "html" / "mermaid.min.js"
    _pages: dict[Path, str] = {}
    for _source in _sources:
        _texte = _source.read_text(encoding="utf-8")
        _corps = markdown.markdown(
            _texte, extensions=list(EXTENSIONS_MARKDOWN)
        )
        _corps = _reecrire_liens(_corps, _source, _cibles)
        _corps, _nb_mermaid = _MOTIF_MERMAID.subn(
            r'<pre class="mermaid">\1</pre>', _corps
        )
        _pied = ""
        if _nb_mermaid and _bibliotheque.is_file():
            _relatif = os.path.relpath(
                _bibliotheque, _cibles[_source].parent
            )
            _pied = (
                f'<script src="{_relatif}"></script>\n'
                "<script>mermaid.initialize({ startOnLoad: true });"
                "</script>\n"
            )
        _pages[_cibles[_source]] = _assembler_page(
            _titre_page(_texte, _source),
            _corps,
            _pied,
            _prefixe_polices(_cibles[_source], _bibliotheque.parent),
        )
    for _page, _contenu in _pages.items():
        _page.parent.mkdir(parents=True, exist_ok=True)
        _page.write_text(_contenu, encoding="utf-8", newline="\n")
    _supprimer_orphelines(_racine, set(_pages))
    return sorted(_pages)


def _supprimer_orphelines(_racine: Path, _attendues: set[Path]) -> None:
    """Supprime les pages HTML dont la source markdown a disparu.

    :param _racine: racine du dépôt.
    :param _attendues: chemins des pages attendues après génération.
    """
    _dossier = _racine / "documentation" / "html"
    if not _dossier.is_dir():
        return
    for _page in sorted(_dossier.rglob("*.html"), reverse=True):
        if _page.resolve() not in _attendues:
            _page.unlink()
    for _repertoire, _sous, _fichiers in sorted(
        os.walk(_dossier, topdown=False), key=lambda _e: _e[0], reverse=True
    ):
        if not _sous and not _fichiers and Path(_repertoire) != _dossier:
            Path(_repertoire).rmdir()


def main() -> int:
    """Point d'entrée : génère les pages puis affiche leur liste.

    :returns: code de retour (0 succès, 1 erreur de génération).
    """
    _racine = Path(__file__).resolve().parents[1]
    try:
        _pages = generer(_racine)
    except FileNotFoundError as _erreur:
        print(f"Erreur : {_erreur}", file=sys.stderr)
        return 1
    for _page in _pages:
        print(_page.relative_to(_racine))
    print(f"{len(_pages)} page(s) générée(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
