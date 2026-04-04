# Configuration file for the Sphinx documentation builder.
#
# For full list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import sys
from pathlib import Path

# Get the project root directory
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = "Insomnia Feedback Analysis System"
copyright = "2025-2026, Insomnia Festival"
author = "Insomnia Festival"
release = "0.1.0"

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",  # Automatically extract docstrings
    "sphinx.ext.viewcode",  # Add links to source code
    "sphinx.ext.napoleon",  # Google/NumPy style docstrings
    "sphinx.ext.intersphinx",  # Link to other documentation
    "sphinx.ext.todo",  # Todo lists
    "myst_parser",  # Markdown support
    "sphinxcontrib.mermaid",  # Mermaid diagrams support
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "venv", "env"]

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "sphinx_book_theme"  # Modern theme
html_static_path = ["_static"]

html_theme_options = {
    "repository_url": "https://github.com/insomnia-festival/ifas",
    "use_issues_button": True,
    "use_repository_button": True,
    "home_page_in_toc": True,
}

# -- Autodoc configuration --------------------------------------------------

autodoc_default_options = {
    "members": True,
    "member-order": "bysource",
    "special-members": "__init__",
    "undoc-members": True,
    "exclude-members": "__weakref__",
}

# -- Napoleon configuration --------------------------------------------------

napoleon_google_docstring = True
napoleon_numpy_docstring = False
napoleon_include_init_with_doc = True
napoleon_include_private_with_doc = False
napoleon_use_param = True
napoleon_use_rtype = True
napoleon_type_aliases = {}

# -- Internationalization ---------------------------------------------------

locale_dirs = ["locale/"]
gettext_compact = False

# -- Source file configuration ----------------------------------------------

source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

# Source directory
master_doc = "index"
