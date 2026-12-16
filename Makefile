# make setup        once: ESP8266 board support + Python packages
# make ports        list connected boards
# make flash        compile + upload firmware/parkinson_band
# make monitor      print the raw serial numbers
# make log          live plot + CSV in data/   (e.g. make log ARGS="--seconds 60 --label rest")
# make mock         same live logger with a synthetic ECG: no board needed
# make gui          monitor app in the browser: live ECG, vitals, record → rating, history
# make gui-mock     the monitor app with a synthetic ECG (no board)
# make test         hardware-free tests (synthetic data)
# make cap          stream the CAP Sleep recordings → data/cap/ (hours, resumable)
# make model        train + evaluate the ECG RBD model → docs/results.json
# make model-mock   same model on synthetic subjects (pipeline check, not results)
# make predict CSV=data/ecg_….csv AGE=60 PERSON=me   awake recording → score + rating (demo)
# make samples      synthetic people through the device chain → ratings (no board)
# make ratings      table of every rating, with a trend per person
# make site         build the guide website in site/: software package zip, report, screenshot
# make deploy       make site, then publish it with Firebase Hosting → https://ecg-rbd-guide.web.app
# Any target:       PORT=/dev/cu.usbserial-140   (Bluetooth module: PORT=/dev/cu.ECG-ESP8266)

PORT ?= /dev/cu.usbserial-110
FQBN := esp8266:esp8266:nodemcuv2
CLI  ?= $(shell command -v arduino-cli || echo "/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli")

help:       ; @sed -n 's/^# //p' Makefile
setup:      ; "$(CLI)" core install esp8266:esp8266 --additional-urls https://arduino.esp8266.com/stable/package_esp8266com_index.json && python3 -m pip install pyserial matplotlib numpy
ports:      ; "$(CLI)" board list
compile:    ; "$(CLI)" compile --fqbn $(FQBN) firmware/parkinson_band
flash:      ; "$(CLI)" compile --upload -p $(PORT) --fqbn $(FQBN) firmware/parkinson_band
monitor:    ; "$(CLI)" monitor -p $(PORT) -c baudrate=115200
log:        ; python3 host/ecg_logger.py --port $(PORT) $(ARGS)
mock:       ; python3 host/ecg_logger.py --mock $(ARGS)
gui:        ; python3 host/monitor.py --port $(PORT) $(ARGS)
gui-mock:   ; python3 host/monitor.py --mock $(ARGS)
test:       ; python3 -m unittest discover -s host -v
cap:        ; python3 host/rbd_model.py fetch
model:      ; python3 host/rbd_model.py train $(ARGS)
model-mock: ; python3 host/rbd_model.py train --mock $(ARGS)
predict:    ; python3 host/rbd_model.py predict --csv $(CSV) --age $(AGE) $(if $(PERSON),--person $(PERSON)) $(ARGS)
samples:    ; python3 host/rbd_model.py samples $(ARGS)
ratings:    ; python3 host/rbd_model.py ratings

PKG := site/pkg/ecg-rbd-monitor
site:
	rm -rf site/pkg site/ecg-rbd-monitor.zip && mkdir -p $(PKG)/docs $(PKG)/data site/img
	rsync -a --exclude __pycache__ --exclude .DS_Store firmware host Makefile README.md LICENSE $(PKG)/
	rsync -a --exclude .DS_Store docs/img docs/results.json docs/lab_report.pdf docs/affordability_report.md $(PKG)/docs/
	touch $(PKG)/data/.gitkeep
	cd site/pkg && zip -qrX ../ecg-rbd-monitor.zip ecg-rbd-monitor && cd .. && rm -rf pkg
	cp docs/lab_report.pdf site/ && cp docs/img/shot_live.jpg site/img/
	python3 -c "import hashlib,json,zipfile,datetime as d; f='site/ecg-rbd-monitor.zip'; b=open(f,'rb').read(); print(json.dumps({'bytes':len(b),'files':sum(not n.endswith('/') for n in zipfile.ZipFile(f).namelist()),'sha256':hashlib.sha256(b).hexdigest(),'built':d.date.today().isoformat()}))" > site/package-info.json
deploy: site ; firebase deploy --only hosting

.PHONY: site deploy help setup ports compile flash monitor log mock gui gui-mock test cap model model-mock predict samples ratings
