"""Outil de saisie d'activité et de restitution des KPI.

Application autonome destinée aux entrepreneurs individuels : suivi des
contacts et prospects, calcul des indicateurs clés de l'activité et
restitution sous forme d'écrans exportables en PDF.
"""

try:
    # 1. Développement : version calculée depuis les tags git du clone.
    from setuptools_scm import get_version

    __version__ = get_version(
        root="../..",
        relative_to=__file__,
        version_scheme="post-release",
        local_scheme="dirty-tag",
    )
except Exception:
    try:
        # 2. Package installé : version lue dans les métadonnées
        #    (dist-info générée par pip/uv, désormais correcte grâce
        #    à la section [tool.setuptools_scm] du pyproject.toml).
        from importlib.metadata import version

        __version__ = version("kpi")
    except Exception:
        # 3. Repli : sources brutes sans dépôt git ni installation.
        __version__ = "0.0.0+dev"
