# Regenerate schematics, BOMs and PDFs, and check them against KiCad's own netlist.
# 'make sensor-pcb' rebuilds the sensor head layout (about two minutes) and runs the design rule check.
# 'make carrier-pcb' does the same for the carrier (about five minutes).
TMP ?= /tmp
all: sensor carrier
sensor carrier:
	python3 gen/$@_board.py $@
	cd $@ && kicad-cli sch export netlist -o $(TMP)/$@.net $@.kicad_sch
	cd $@ && kicad-cli sch export pdf -o $@.pdf $@.kicad_sch
	python3 gen/verify.py $@_board $(TMP)/$@.net
sensor-pcb: sensor
	python3 gen/sensor_pcb.py sensor
	python3 gen/drc.py sensor/sensor.kicad_pcb $(TMP)/sensor_drc.txt
	for l in F.Cu In1.Cu In2.Cu B.Cu; do kicad-cli pcb export pdf -o sensor/plots/sensor-$$l.pdf \
		-l $$l,Edge.Cuts --exclude-value --exclude-refdes sensor/sensor.kicad_pcb; done
	kicad-cli pcb export pdf -o sensor/plots/sensor-back-assembly.pdf -l B.Fab,B.Cu,Edge.Cuts --mirror sensor/sensor.kicad_pcb
carrier-pcb: carrier
	python3 gen/carrier_pcb.py carrier
	python3 gen/drc.py carrier/carrier.kicad_pcb $(TMP)/carrier_drc.txt
	mkdir -p carrier/plots
	for l in F.Cu In1.Cu In2.Cu B.Cu; do kicad-cli pcb export pdf -o carrier/plots/carrier-$$l.pdf \
		-l $$l,Edge.Cuts --exclude-value --exclude-refdes carrier/carrier.kicad_pcb; done
	kicad-cli pcb export pdf -o carrier/plots/carrier-front-assembly.pdf -l F.Fab,F.Cu,Edge.Cuts carrier/carrier.kicad_pcb
	kicad-cli pcb export pdf -o carrier/plots/carrier-back-assembly.pdf -l B.Fab,B.Cu,Edge.Cuts --mirror carrier/carrier.kicad_pcb
.PHONY: all sensor carrier sensor-pcb carrier-pcb
