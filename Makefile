# The template-agentic version this repository applies to itself and a release bundles: the one its
# answers record, or AGENTIC_SRC at AGENTIC_REF on make's command line, to test an unreleased change
# from a local clone. Not ?=: export puts both in the environment of every session make claude
# starts, which would then render the version current at its start.
answer = $(shell sed -n "s/^$(1): '\{0,1\}\([^']*\)'\{0,1\}$$/\1/p" .copier-answers.agentic.yaml)
export AGENTIC_SRC := $(call answer,_src_path)
export AGENTIC_REF := $(call answer,_commit)

include .claude/agentic.mk

.PHONY: gate release-tag
# pytest 9 is the first with built-in subtests, and uvx otherwise reuses any pytest it has cached.
# -B and no:cacheprovider keep bytecode and pytest's cache out of this tree, which the test copies
# as the release. Not PYTHONDONTWRITEBYTECODE: a project's gate would inherit it, and a check reads
# the app/__pycache__/ that gate writes. --tb=short shows a failed check's line, not its section.
gate: ## Test this template.
	@uvx --quiet --from 'pytest>=9' python -B -m pytest -p no:cacheprovider -v --tb=short tests/test_render.py

release-tag: ## Push TAG, a release of this tree with template-agentic bundled in.
	@clone="$$(mktemp -d)" && trap 'rm -rf "$$clone"' EXIT && \
	  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$$AGENTIC_REF" "$$AGENTIC_SRC" "$$clone" && \
	  bash "$$clone/release.sh" "$(TAG)"
