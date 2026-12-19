# SPDX-License-Identifier: MIT OR Apache-2.0

THREADS ?= 3
export THREADS
RUN = rattle-run --threads $(THREADS) --proved --name rattle_roaringbitmap

.PHONY: check library native release differential rejection
check: library native differential rejection

library:
	python3 scripts/check-library.py

native:
	$(RUN) .
	@echo 'Native checks passed'

release:
	$(RUN) --release .
	@echo 'Optimized native checks passed'

differential:
	./scripts/differential.sh

rejection:
	./scripts/check-rejection.sh
