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

.PHONY: help setup ports compile flash monitor log mock gui gui-mock test cap model model-mock predict samples ratings
