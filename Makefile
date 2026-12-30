# Needs Blood 0.0.26 on PATH: https://blood-lang.org
BLOOD ?= blood
APP = Artery.app/Contents

$(APP)/MacOS/artery: $(filter-out %_tests.blood,$(wildcard app/*.blood)) app/package.lock app/bundle/Info.plist build/Artery.icns
	cd app && $(BLOOD) build . -o ../build/artery
	rm -rf Artery.app
	mkdir -p $(APP)/MacOS $(APP)/Resources
	cp app/bundle/Info.plist $(APP)/
	cp build/Artery.icns $(APP)/Resources/
	cp build/artery $(APP)/MacOS/artery
	codesign --force --sign - Artery.app

build/Artery.icns: app/bundle/icon.svg
	rm -rf build/Artery.iconset
	mkdir -p build/Artery.iconset
	sips -s format png $< --out build/icon.png >/dev/null
	for n in 128 256 512; do \
		sips -z $$n $$n build/icon.png --out build/Artery.iconset/icon_$${n}x$$n.png >/dev/null && \
		sips -z $$((n * 2)) $$((n * 2)) build/icon.png --out build/Artery.iconset/icon_$${n}x$$n@2x.png >/dev/null || exit 1; \
	done
	iconutil -c icns build/Artery.iconset -o $@

skill: $(APP)/MacOS/artery
	rm -rf dist/artery
	mkdir -p dist/artery
	cp skill/*.md dist/artery/
	cp -R Artery.app example dist/artery/
	rm dist/artery/example/window.png

test:
	cd app && $(BLOOD) test

.PHONY: skill test
