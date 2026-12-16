// AD8232 ECG -> LoLin NodeMCU V3 (ESP8266) -> USB serial, one ADC value per line,
// and the same lines over Bluetooth through a serial module on D4 (the ESP8266 has no Bluetooth). Two kinds work:
//   classic HC-05 / HC-06: pair it in the computer's settings, it becomes a serial port (/dev/cu.ECG-ESP8266);
//   BLE HM-10 / AT-09 / BT05 (CC41-A, MLT-BT05): the monitor page connects to it directly with browser Bluetooth.
//
// Wiring:
//   AD8232 3.3V   -> 3V   (not 5V / VIN)
//   AD8232 GND    -> G
//   AD8232 OUTPUT -> A0   (10-bit ADC, 0..1023)
//   AD8232 LO+    -> D1   (optional, set USE_LEADS_OFF true once wired)
//   AD8232 LO-    -> D2   (optional)
//   module VCC    -> VIN  (5 V when USB or a power bank feeds the board; HC-05/06 and HM-10 boards have a regulator)
//   module GND    -> G
//   module RXD    -> D4   (GPIO2 = Serial1 TX, 3.3 V logic. The module's TXD stays unconnected.)
//
// Output: "<adc>\n" at SAMPLE_RATE_HZ, 115200 baud, on USB and on Bluetooth. Leads off -> "0".
// Read it with:  make gui / make log, PORT=/dev/cu.usbserial-…  (USB) or PORT=/dev/cu.ECG-ESP8266 (classic),
// or the monitor page's Bluetooth button (BLE). Both links carry the same stream at the same time.
//
// Bluetooth module setup, once: a new module runs at 9600 baud, too slow for 250 lines/s.
// At every start the board sends the setup commands (name ECG-ESP8266, 115200 baud) blind, for all four kinds,
// in an order where each kind ends at 115200 (see setupBluetooth). No setting to change:
//   HC-06, HM-10: work by themselves (they take commands whenever nothing is connected).
//   HC-05: hold its button while powering the board on (its LED then blinks slowly), wait 3 s, power-cycle.
//   AT-09 / BT05 clones: power-cycle the board once after the first start.
// After the first time these commands are harmless: the app ignores lines that are not numbers.

#include <ESP8266WiFi.h>

// ---- settings --------------------------------------------------------------
const unsigned long BAUD           = 115200;
const unsigned long SAMPLE_RATE_HZ = 250;      // must match --fs in ecg_logger.py
const bool          USE_LEADS_OFF  = false;
const bool          USE_BLUETOOTH  = true;      // HC-05/06 or HM-10-type module on D4; harmless if none is wired

const int ECG_PIN      = A0;
const int LO_PLUS_PIN  = D1;   // GPIO5
const int LO_MINUS_PIN = D2;   // GPIO4
// ----------------------------------------------------------------------------

const unsigned long SAMPLE_INTERVAL_US = 1000000UL / SAMPLE_RATE_HZ;
unsigned long nextSampleUs;

// Serial1 is transmit-only on GPIO2 (D4), so the commands are sent without reading the replies.
void sendAt(unsigned long baud, const char *const cmds[], int n, const char *end) {
  Serial1.begin(baud);
  for (int i = 0; i < n; i++) { Serial1.print(cmds[i]); Serial1.print(end); Serial1.flush(); delay(700); }
}

// The baud codes clash: "AT+BAUD8" is 115200 on HC-06 and the AT-09/BT05 clones but 230400 on a genuine HM-10,
// and "AT+BAUD4" is 115200 on HM-10 but 9600 on the others. So the order matters:
//   1. HC-05 at 38400 (only an HC-05 in command mode listens at 38400).
//   2. HC-06 at 9600, no line ending: an HC-06 switches to 115200 at once and ignores the rest.
//   3. clones at 9600, each line ended by \r\n: BAUD8 = 115200 from the next power-up (a bare \r\n first clears
//      what step 2 left).
//   4. genuine HM-10 at 9600, no line ending: BAUD4 = 115200 replaces the BAUD8 it got before; it applies on RESET.
void setupBluetooth() {
  const char *const hc05[]  = {"AT", "AT+NAME=ECG-ESP8266", "AT+UART=115200,0,0"};
  const char *const hc06[]  = {"AT", "AT+NAMEECG-ESP8266", "AT+BAUD8"};
  const char *const clone[] = {"", "AT+NAMEECG-ESP8266", "AT+BAUD8"};    // no RESET here: it would reset an HM-10 at 230400
  const char *const hm10[]  = {"AT+NAMEECG-ESP8266", "AT+BAUD4", "AT+RESET"};
  sendAt(38400, hc05, 3, "\r\n");
  sendAt(9600, hc06, 3, "");
  sendAt(9600, clone, 3, "\r\n");
  sendAt(9600, hm10, 3, "");
  Serial1.begin(BAUD);
}

void setup() {
  // Radio off: the ESP8266 ADC is noticeably noisier while Wi-Fi is active.
  WiFi.mode(WIFI_OFF);
  WiFi.forceSleepBegin();

  Serial.begin(BAUD);
  if (USE_BLUETOOTH) setupBluetooth();
  if (USE_LEADS_OFF) {
    pinMode(LO_PLUS_PIN, INPUT);
    pinMode(LO_MINUS_PIN, INPUT);
  }
  delay(500);                       // let the AD8232 settle
  nextSampleUs = micros();
}

void loop() {
  if ((long)(micros() - nextSampleUs) >= 0) {
    nextSampleUs += SAMPLE_INTERVAL_US;

    bool leadsOff = USE_LEADS_OFF &&
                    (digitalRead(LO_PLUS_PIN) == HIGH || digitalRead(LO_MINUS_PIN) == HIGH);

    int value = leadsOff ? 0 : analogRead(ECG_PIN);
    Serial.println(value);
    if (USE_BLUETOOTH) Serial1.println(value);
  }
  yield();                          // keep the ESP8266 background tasks happy
}
