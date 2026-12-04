import os
from pathlib import Path

import tomli


def generate_configs() -> None:
    """Generate Sphinx configuration files from pyproject.toml."""
    print("Current working directory:", os.getcwd())

    root_dir = Path(os.getcwd())
    package_dir = root_dir / "src" / "settipy"
    docs_dir = root_dir / "docs"

    print(f"Package directory: {package_dir}")
    print(f"Docs directory: {docs_dir}")

    with open("pyproject.toml", "rb") as f:
        config = tomli.load(f)

    project_info = config["project"]

    docs_path = Path("docs")
    docs_path.mkdir(exist_ok=True)

    source_path = docs_path / "source"
    source_path.mkdir(exist_ok=True)

    module_docs_path = source_path / "settipy"
    module_docs_path.mkdir(exist_ok=True)

    conf_content = f"""
import os
import sys

# Add the package directory to Python path
package_path = os.path.abspath('{package_dir}')
src_path = os.path.dirname(package_path)
print(f"Adding to path: {{src_path}}")
print(f"Package path: {{package_path}}")
sys.path.insert(0, src_path)

project = "{project_info['name']}"
copyright = "2024, {project_info['authors'][0]['name']}"
author = "{project_info['authors'][0]['name']}"
version = "{project_info['version']}"

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
    'sphinx_autodoc_typehints',
    'myst_parser',
]

# Configure autodoc to show the module source
autodoc_default_options = {{
    'members': True,
    'undoc-members': True,
    'show-inheritance': True,
    'special-members': '__init__',
    'ignore-module-all': True,
}}

myst_update_mathjax = False
myst_enable_extensions = [
    "colon_fence",
    "deflist",
]
myst_heading_anchors = 3
suppress_warnings = ["myst.header"]

def setup(app):
    print(f"Python path: {{sys.path}}")

html_sidebars = {{
    '**': [
        'globaltoc.html',
        'relations.html',
        'sourcelink.html',
        'searchbox.html'
    ]
}}

toc_object_entries = True
toc_object_entries_show_parents = 'domain'

html_theme = 'sphinx_rtd_theme'
"""

    index_content = """Settipy Documentation
=====================

.. toctree::
   :maxdepth: 4
   :caption: CONTENTS

   modules
   readme

.. include:: ../../README.md
   :parser: myst_parser.sphinx_

.. toctree::
   :maxdepth: 2

   settipy/core
"""

    readme_content = """Overview
========

.. include:: ../../README.md
   :parser: myst_parser.sphinx_
"""

    core_content = """settipy.core module
===================

.. automodule:: settipy.core
   :members:
   :undoc-members:
   :show-inheritance:
   :special-members: __init__
   :noindex:
"""

    makefile_content = """
# Minimal makefile for Sphinx documentation
SPHINXOPTS    ?=
SPHINXBUILD   ?= sphinx-build
SOURCEDIR     = source
BUILDDIR      = build

help:
	@$(SPHINXBUILD) -M help "$(SOURCEDIR)" "$(BUILDDIR)" $(SPHINXOPTS) $(O)

.PHONY: help Makefile

%: Makefile
	@$(SPHINXBUILD) -M $@ "$(SOURCEDIR)" "$(BUILDDIR)" $(SPHINXOPTS) $(O)
"""

    with open(source_path / "conf.py", "w", encoding="utf-8") as f:
        f.write(conf_content)

    with open(docs_path / "Makefile", "w", encoding="utf-8") as f:
        f.write(makefile_content)

    with open(source_path / "index.rst", "w", encoding="utf-8") as f:
        f.write(index_content)

    with open(source_path / "readme.rst", "w", encoding="utf-8") as f:
        f.write(readme_content)

    with open(module_docs_path / "core.rst", "w", encoding="utf-8") as f:
        f.write(core_content)


if __name__ == "__main__":
    generate_configs()
