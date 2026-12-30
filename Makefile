# Needs Blood 0.0.26 on PATH: https://blood-lang.org
BLOOD ?= blood
BLOOD_HOME = $(dir $(realpath $(shell command -v $(BLOOD))))
APP = Artery.app/Contents
VERSION = $(shell plutil -extract CFBundleShortVersionString raw app/bundle/Info.plist)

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
	mkdir -p dist/artery/licenses
	cp skill/*.md dist/artery/
	cp LICENSE dist/artery/licenses/Artery.txt
	cp "$(BLOOD_HOME)/LICENSE" dist/artery/licenses/Blood.txt
	cp "$(BLOOD_HOME)/THIRD-PARTY-NOTICES.md" "$(BLOOD_HOME)/UNICODE-LICENSE.txt" dist/artery/licenses/
	cp -R Artery.app example dist/artery/
	rm dist/artery/example/window.png

test:
	cd app && $(BLOOD) test

zip: skill
	rm -f dist/artery.zip
	cd dist && zip -qry artery.zip artery

# Set the version in app/bundle/Info.plist, app/main.blood and app/package.blood, push, then run this.
release: test zip
	test "$$($(APP)/MacOS/artery --version)" = "artery $(VERSION)"
	test -z "$$(git status --porcelain)"
	git fetch -q origin main
	test "$$(git rev-parse HEAD)" = "$$(git rev-parse origin/main)"
	gh release create v$(VERSION) dist/artery.zip --target "$$(git rev-parse HEAD)" --title "Artery $(VERSION)" --generate-notes

.PHONY: skill test zip release
