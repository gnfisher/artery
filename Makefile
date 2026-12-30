# Needs Blood 0.0.26 on PATH: https://blood-lang.org
BLOOD ?= blood

app/artery-window: $(filter-out app/artery_tests.blood,$(wildcard app/*.blood)) app/package.lock
	cd app && $(BLOOD) build . -o artery-window

skill: app/artery-window
	rm -rf dist/artery
	mkdir -p dist/artery
	cp skill/*.md artery.py changes.py window.py page.html app/artery-window dist/artery/
	cp -R example dist/artery/example
	rm dist/artery/example/window.png

test:
	python3 -W ignore::ResourceWarning -m unittest
	cd app && $(BLOOD) test

.PHONY: skill test
