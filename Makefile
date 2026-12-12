# Training–inference mismatch: notebook → website
#   make site        build the website into docs/
#   make serve       build, watch for changes and serve on http://localhost:8000
#   make figures     rebuild changed equation figures (LaTeX → SVG + PNG) and embed them in the notebook
#   make test        unit tests (plot export, chart renderer, builder)
#   make check       what CI runs: figures up to date + strict build (missing outputs/figures, math, links)
#   make run         re-execute the notebook in place (needs requirements.txt)

PY      ?= python3
NB      := training_inference_mismatch.ipynb
NAME    ?=

.PHONY: help install site serve watch figures figures-all new-figure test check run clean

help:
	@grep -E '^#   make' Makefile | sed 's/^#   //'

install:
	$(PY) -m pip install -r website/requirements.txt

site:
	$(PY) website/build.py

serve:
	$(PY) website/build.py --serve

watch:
	$(PY) website/build.py --watch

figures:
	$(PY) scripts/build_figures.py
	$(PY) scripts/embed_figures.py
	$(PY) scripts/make_blog_notebook.py

figures-all:
	$(PY) scripts/build_figures.py --all
	$(PY) scripts/embed_figures.py
	$(PY) scripts/make_blog_notebook.py

new-figure:
	@test -n "$(NAME)" || (echo "usage: make new-figure NAME=19_my_method" && exit 1)
	@test ! -e figures/src/$(NAME).tex || (echo "figures/src/$(NAME).tex already exists" && exit 1)
	cp figures/template.tex figures/src/$(NAME).tex
	@echo "created figures/src/$(NAME).tex — edit it, then put"
	@echo "  ![Short title](figures/png/$(NAME).png)   in a notebook markdown cell"
	@echo "then add a caption to figures/captions.yaml and run 'make figures'"

test:
	$(PY) -m pytest tests -q
	node tests/test_charts.cjs
	node tests/test_equations.cjs

check: test
	$(PY) scripts/build_figures.py --check
	$(PY) scripts/embed_figures.py --check
	$(PY) website/build.py --strict

run:
	jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 $(NB)
	$(PY) scripts/embed_figures.py
	$(PY) scripts/make_blog_notebook.py

clean:
	rm -rf docs docs.tmp docs.old
