# Regenerate schematics, BOMs and PDFs, and check them against KiCad's own netlist.
TMP ?= /tmp
all: sensor carrier
sensor carrier:
	python3 gen/$@_board.py $@
	cd $@ && kicad-cli sch export netlist -o $(TMP)/$@.net $@.kicad_sch
	cd $@ && kicad-cli sch export pdf -o $@.pdf $@.kicad_sch
	python3 gen/verify.py $@_board $(TMP)/$@.net
.PHONY: all sensor carrier
