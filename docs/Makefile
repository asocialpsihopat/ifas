# Сборка документации

.PHONY: html pdf clean linkcheck

html:
	sphinx-build -b html $(SOURCE) $(BUILD)/html

pdf:
	sphinx-build -b latex $(SOURCE) $(BUILD)/pdf
	$(MAKE) -C $(BUILD)/pdf all-pdf

clean:
	rm -rf $(BUILD)
	rm -rf source/api

linkcheck:
	sphinx-build -b linkcheck $(SOURCE) $(BUILD)/linkcheck

SOURCE = source
BUILD = build
