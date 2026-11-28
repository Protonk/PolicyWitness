# Operator entry points for PolicyWitness. This file is a thin layer over
# build.sh, tests/run.sh, the generators under docs/ and the Python helpers
# under tests/lib/. No build or release logic lives here: read those for
# mechanism and this file for sequence.
# The procedure and its evidence format are described in docs/SIGNING.md; test
# output ownership and retention in tests/README.md.
#
# Targets
#   help      Print this card (also the default for bare make).
#   refresh   Project policy source capacity, client reply retention, CLI timeout defaults and the
#             worker's exec allowances, refresh the limits, interface, contract, architecture and
#             identity copies, then check them.
#   build     Compile, sign and embed evidence into $(DIST_DIR)/PolicyWitness.app.
#   test      Run the default battery against $(DIST_DIR)/PolicyWitness.app into
#             tests/out/runs/default. Does not build.
#   prune     Preview expired archives and disposable test output; APPLY=1 removes them.
#   notarize  The rehearsable lower-level chain: preflight report, fresh build,
#             submit, staple, validate, Gatekeeper, re-zip, accept the final ZIP
#             (the default battery runs inside acceptance, against its contents).
#   release   Strict preflight, notarize, archive, then ordinary pruning.
#             Spends one notarization submission. Releases use this checkout's dist/.
#   publish   Push the tag and create the GitHub release from an archive.
#
# Variables (set on the command line, e.g. make release NOTARY_KEYCHAIN_PROFILE=...)
#   APPLY                    For prune: omit to preview, set exactly 1 to remove;
#                            every other supplied value, including empty, refuses.
#   IDENTITY                 Developer ID Application identity in your keychain;
#                            build.sh selects nothing and verifies the signatures it
#                            makes against the Developer ID chain after sealing.
#   PW_FRESH_BUILD           Build knob, 0 when unset: 1 replaces builddir/ and
#                            both Cargo release areas before compiling. notarize
#                            and release enforce 1 and refuse any other value.
#   NOTARY_KEYCHAIN_PROFILE  notarytool keychain profile; notarize and release need it.
#   DIST_DIR                 Build/rehearsal output and where test looks for the app.
#                            release and publish require the checkout's dist/.
#   PW_APP_DIR               Environment, not a make variable: an app for test other
#                            than DIST_DIR's. PW_TEST_OUT_DIR likewise names the run
#                            directory; both are described in tests/README.md.
#   RELEASE_NOTES            Notes file. release archives it as evidence/release-notes.md;
#                            publish uses it in place of the archived copy.
#   VERSION                  Which archived release publish acts on. Only publish reads
#                            it; release derives the version from the annotated tag.
#   SDKROOT                  SDK name or path, checked before any recipe. Use
#                            make build SDKROOT=... or ./build.sh: /usr/bin/make
#                            with a bad inherited SDKROOT requests installation
#                            before this file is read. Any other make reaches
#                            this check, including for inherited values.
#
# Conventions
#   Bare make prints this card; make build builds.
#   For a stale generated copy, see docs/BUILD.md#repair-a-stale-generated-copy.
#   Review the refresh diff before building.
#   Every target is phony; make tracks no outputs here.
#   Python helpers run through tests/lib/python.sh, never the /usr/bin/python3 shim.
#   Multi-line recipes run under one `set -eu` shell so $$release_evidence and
#   $$version survive across lines and the first failure stops the chain.
#   release calls notarize, and notarize calls build, through $(MAKE) rather than
#   prerequisites so each target's guards and preflight run before anything builds.
#   $(if $(RELEASE_NOTES),...) passes --notes only when notes were given.
#   make exits 2 for any failed target; the recipe's own status is in make's
#   last line ("Error N").
#
# Boundaries
#   build.sh, acceptance (with its battery), archiving, publishing and pruning each hold
#   tests/.checkout.lock for their own duration; a build and a battery in one
#   checkout are mutually exclusive, and release holds no outer lock of its own.
#   Only notarize and publish send anything: notarize uploads the ZIP to Apple
#   once; publish pushes the tag and creates the GitHub release. Signing requests
#   Apple timestamps and release's preflight reads the remote tag.
#   Inside a sandboxed automation harness the keychain, Swift discovery, signature
#   checks and live XPC can refuse; see AGENTS.md.
.DEFAULT_GOAL := help
.PHONY: help refresh build prune test notarize release publish

# make 3.81: quote the value as shell data, including single quotes in paths.
# The shell guard uses only xcrun and builtins and preserves the caller's value.
ifneq ($(SDKROOT),)
override PW_SDK_REFUSAL := $(shell /bin/bash tests/lib/sdk_guard.sh '$(subst ','"'"',$(SDKROOT))' 2>&1 || printf 'SDKROOT validation failed')
ifneq ($(PW_SDK_REFUSAL),)
$(error $(PW_SDK_REFUSAL))
endif
endif

# Defaults. The header says what each one means; IDENTITY has no default.
NOTARY_KEYCHAIN_PROFILE ?=
DIST_DIR ?= dist
RELEASE_NOTES ?=
VERSION ?=

# help: print the opening comment itself, stopping at the first non-comment.
help:
	@sed -n '/^\#/!q; s/^\# \{0,1\}//p' Makefile

# refresh: the projection, then each consumer in dependency order: the limits
# spans, the interface exports that record the manifest digest, the contract
# statements and stamps, the architecture figures that cite limits, and the
# worker identity after its last Swift input.
# The checks run last, so a consumer refreshed out of order still fails here.
refresh:
	@echo "==> [refresh] project capacities, CLI timeout defaults and exec allowances and refresh their consumers"
	tests/lib/python.sh docs/policy_source.py
	tests/lib/python.sh docs/reply_retention.py
	tests/lib/python.sh docs/cli_timeouts.py
	tests/lib/python.sh docs/exec_timing.py
	tests/lib/python.sh docs/generate_limits.py
	tests/lib/python.sh docs/generate_interface.py --refresh-inventory
	tests/lib/python.sh docs/generate_contract_stamps.py --refresh-run-timeout
	tests/lib/python.sh docs/generate_architecture.py
	tests/lib/python.sh docs/generate_worker_identity.py
	tests/lib/python.sh docs/generate_limits.py --check
	tests/lib/python.sh docs/generate_interface.py --check
	tests/lib/python.sh docs/generate_contract_stamps.py --check
	tests/lib/python.sh docs/generate_architecture.py --check
	tests/lib/python.sh docs/generate_worker_identity.py --check

# build: one path through build.sh, which compiles (Cargo for the Rust pieces,
# Meson for the native executables), signs every embedded tool and embeds the
# generated evidence. build.sh makes every refusal, including the missing
# identity, whose message names this make invocation; PW_FRESH_BUILD reaches
# it only when the caller set it, so an unset knob keeps the script's default.
build:
	@echo "==> [build] build, sign and embed evidence into $(DIST_DIR)/PolicyWitness.app"
	DIST_DIR="$(DIST_DIR)" IDENTITY="$(IDENTITY)" $(if $(PW_FRESH_BUILD),PW_FRESH_BUILD="$(PW_FRESH_BUILD)",) ./build.sh

# prune: preview by default. Keep four complete release archives and only the
# newest unpacked acceptance, plus a verified handoff. Remove other inactive
# owned output regardless of completion, along with expired archives and their
# linked attempts/pointers. Active work, unknown ownership and resource cleanup
# block deletion. The same operation follows archival; .tmp/ is outside it.
# The phase line goes to stderr: stdout is the pruner's JSON report, which the
# dispatcher retention control reads back.
prune:
ifeq ($(origin APPLY),undefined)
	@echo "==> [prune] preview expired archives and disposable test output" >&2
	@./tests/run.sh --prune
else ifeq ($(APPLY),1)
	@echo "==> [prune] remove expired archives and disposable test output" >&2
	@./tests/run.sh --prune --apply
else
	@echo "ERROR: APPLY must be 1 when supplied; omit APPLY to preview" >&2
	@exit 2
endif

# test: the default battery against $(DIST_DIR)/PolicyWitness.app, so that build
# and test compose under one DIST_DIR, into tests/out/runs/default. An app named
# by PW_APP_DIR, PW_BIN or PW_BIN_PATH wins, and PW_TEST_OUT_DIR chooses the run
# directory; the dispatcher owns selection, inspection and refusals. It does not
# build.
test:
	@echo "==> [test] run the default battery"
	@if [ -z "$${PW_APP_DIR+x}$${PW_BIN+x}$${PW_BIN_PATH+x}" ]; then \
		dist="$(DIST_DIR)"; PW_APP_DIR="$${dist:-dist}/PolicyWitness.app" ./tests/run.sh; \
	else \
		./tests/run.sh; \
	fi

# notarize: the lower-level chain, usable on its own as a rehearsal. The preflight
# runs in --report mode, so its findings are warnings and a rehearsal still
# records the stamp it notarized. It builds again on purpose, and fresh: what
# this chain submits, staples and accepts must come from the tree the preflight
# just inspected, compiled into replaced build caches, not from an earlier
# build or retained outputs. release_evidence.py opens the attempt
# directory; notarize.py bounds its own upload and wait, and staple, validation,
# Gatekeeper and re-zip run through release_commands.py with a 60 s bound, each
# leaving a receipt there. The pre-staple ZIP is removed before re-zip so
# acceptance can only ever see the stapled artifact, and the last step tests
# that actual ZIP.
notarize:
	@if [ -z "$(NOTARY_KEYCHAIN_PROFILE)" ]; then \
		echo "ERROR: set NOTARY_KEYCHAIN_PROFILE to your notarytool keychain profile name"; \
		echo "example: make notarize NOTARY_KEYCHAIN_PROFILE=entitlement-jail IDENTITY='Developer ID Application: ...'"; \
		exit 2; \
	fi
	@if [ -z "$(IDENTITY)" ]; then \
		echo "ERROR: set IDENTITY to your Developer ID Application identity"; \
		echo "example: make notarize NOTARY_KEYCHAIN_PROFILE=entitlement-jail IDENTITY='Developer ID Application: ...'"; \
		exit 2; \
	fi
	@echo "==> [notarize] preflight report for $(DIST_DIR)"
	@tests/lib/python.sh tests/lib/release_preflight.py --report --dist "$(DIST_DIR)"
# The release build is fresh: a caller's conflicting knob refuses here instead of being overridden silently.
	@if [ -n "$${PW_FRESH_BUILD+x}" ] && [ "$${PW_FRESH_BUILD}" != "1" ]; then \
		echo "ERROR: notarize builds with PW_FRESH_BUILD=1; the supplied PW_FRESH_BUILD='$${PW_FRESH_BUILD}' conflicts with it" >&2; \
		exit 2; \
	fi
	@$(MAKE) build PW_FRESH_BUILD=1
# One shell from here: the attempt directory path must reach every step.
	@set -eu; \
	  release_evidence="$$(tests/lib/python.sh tests/lib/release_evidence.py "$(DIST_DIR)/PolicyWitness.zip")"; \
	  echo "==> [notarize] submit $(DIST_DIR)/PolicyWitness.zip and wait once -> $$release_evidence"; \
	  tests/lib/python.sh notarize.py "$(DIST_DIR)/PolicyWitness.zip" "$(NOTARY_KEYCHAIN_PROFILE)" --evidence-dir "$$release_evidence"; \
	  echo "==> [notarize] staple, validate and assess $(DIST_DIR)/PolicyWitness.app"; \
	  tests/lib/python.sh tests/lib/release_commands.py --step staple "$$release_evidence" 60 /usr/bin/xcrun stapler staple "$(DIST_DIR)/PolicyWitness.app"; \
	  tests/lib/python.sh tests/lib/release_commands.py --step staple-validation "$$release_evidence" 60 /usr/bin/xcrun stapler validate -v "$(DIST_DIR)/PolicyWitness.app"; \
	  tests/lib/python.sh tests/lib/release_commands.py --step gatekeeper "$$release_evidence" 60 /usr/sbin/spctl -a -vv --type execute "$(DIST_DIR)/PolicyWitness.app"; \
	  echo "==> [notarize] re-zip the stapled app and accept the final ZIP"; \
	  rm -f "$(DIST_DIR)/PolicyWitness.zip"; \
	  tests/lib/python.sh tests/lib/release_commands.py --step re-zip "$$release_evidence" 60 /usr/bin/ditto -c -k --sequesterRsrc --keepParent "$(DIST_DIR)/PolicyWitness.app" "$(DIST_DIR)/PolicyWitness.zip"; \
	  bash tests/accept-release.sh "$(DIST_DIR)/PolicyWitness.zip" --evidence-dir "$$release_evidence"

# release: the whole procedure, in order. The strict preflight comes first so a
# dirty, untagged or already-archived tree stops here, before any build or
# notarization submission; its success report is discarded because notarize
# prints the same stamp moments later. The version comes from the annotated tag
# the preflight verified, never from VERSION. The default battery ran inside
# acceptance, against the final ZIP's extracted contents; release_archive.py
# stages and verifies the archive, binds that battery to the ZIP by inventory
# and protects the acceptance run through the archive. Ordinary pruning then
# applies the four-release window and removes inactive disposable test output.
# An interrupted cleanup resumes with `make prune APPLY=1`.
release:
	@if [ -z "$(NOTARY_KEYCHAIN_PROFILE)" ]; then \
		echo "ERROR: set NOTARY_KEYCHAIN_PROFILE to your notarytool keychain profile name"; \
		echo "example: make release NOTARY_KEYCHAIN_PROFILE=entitlement-jail IDENTITY='Developer ID Application: ...' RELEASE_NOTES=notes.md"; \
		exit 2; \
	fi
# Stop before anything builds or is submitted; notarize prints the report again.
	@echo "==> [release] strict preflight for $(DIST_DIR)"
	@tests/lib/python.sh tests/lib/release_preflight.py --dist "$(DIST_DIR)" >/dev/null
	@$(MAKE) notarize
# One shell from here: the version must reach every step.
	@set -eu; \
	  version="$$(tests/lib/python.sh tests/lib/release_preflight.py --dist "$(DIST_DIR)" --format version)"; \
	  echo "==> [release] archive $(DIST_DIR)/archive/v$$version"; \
	  tests/lib/python.sh tests/lib/release_archive.py --latest --dist "$(DIST_DIR)" \
	    $(if $(RELEASE_NOTES),--notes "$(RELEASE_NOTES)",); \
	  echo "==> [release] prune expired releases and disposable test output"; \
	  tests/run.sh --prune --apply

# publish: the only outward step. release_publish.py verifies the archive,
# including its portable test evidence, pushes the tag if the remote lacks it,
# creates the GitHub release once with the tag verified, downloads every asset
# back and records origin only when bytes and digests match. Running it again
# verifies the existing release and creates nothing. Needs an authenticated gh.
publish:
	@if [ -z "$(VERSION)" ]; then \
		echo "ERROR: set VERSION to the archived release version"; \
		echo "example: make publish VERSION=0.2.4"; \
		exit 2; \
	fi
	@echo "==> [publish] verify and publish $(DIST_DIR)/archive/v$(VERSION)"
	@tests/lib/python.sh tests/lib/release_publish.py "$(DIST_DIR)/archive/v$(VERSION)" \
	  $(if $(RELEASE_NOTES),--notes "$(RELEASE_NOTES)",)
