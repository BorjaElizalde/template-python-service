# The template-agentic version this repository applies to itself and a release bundles: the one its
# answers record, or AGENTIC_SRC at AGENTIC_REF on make's command line, to test an unreleased change
# from a local clone. Not ?=: export puts both in the environment of every session make claude
# starts, which would then render the version current at its start.
answer = $(shell sed -n "s/^$(1): '\{0,1\}\([^']*\)'\{0,1\}$$/\1/p" .copier-answers.agentic.yaml)
export AGENTIC_SRC := $(call answer,_src_path)
export AGENTIC_REF := $(call answer,_commit)

include .claude/agentic.mk

.PHONY: gate release-tag
# Subtests need pytest 9. -B, since PYTHONDONTWRITEBYTECODE would reach each project's gate too.
gate: ## Test this template.
	@uvx --quiet --from 'pytest>=9' python -B -m pytest -p no:cacheprovider -v --tb=short tests/test_render.py

release-tag: ## Push TAG, a release of this tree with template-agentic bundled in.
	@clone="$$(mktemp -d)" && trap 'rm -rf "$$clone"' EXIT && \
	  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$$AGENTIC_REF" "$$AGENTIC_SRC" "$$clone" && \
	  bash "$$clone/release.sh" "$(TAG)"
