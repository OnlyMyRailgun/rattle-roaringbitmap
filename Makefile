# SPDX-License-Identifier: MIT OR Apache-2.0

THREADS ?= 3
export THREADS
RUN = rattle-run --threads $(THREADS) --proved --name rattle_roaringbitmap

.PHONY: check library native release differential rejection interop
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

interop:
	./scripts/build-driver.sh tests/interop/portable.rt build/interop/rattle
	./tests/interop/run.sh "$(CURDIR)/build/interop/rattle"

rejection:
	./scripts/check-rejection.sh

BENCH_DIR := $(CURDIR)/build/bench

.PHONY: bench-rattle bench-smoke benchmark
bench-rattle:
	./bench/build-rattle.sh "$(BENCH_DIR)"

bench-smoke: bench-rattle
	python3 bench/run.py "$(BENCH_DIR)" --smoke

benchmark: bench-rattle
	./bench/baselines/build.sh "$(BENCH_DIR)"
	python3 bench/run.py "$(BENCH_DIR)"
