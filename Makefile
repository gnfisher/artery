# Needs Blood 0.0.26 on PATH: https://blood-lang.org
BLOOD ?= blood

app/artery-window: $(filter-out app/artery_tests.blood,$(wildcard app/*.blood)) app/package.lock
	cd app && $(BLOOD) build . -o artery-window

test:
	python3 -W ignore::ResourceWarning -m unittest
	cd app && $(BLOOD) test

.PHONY: test
