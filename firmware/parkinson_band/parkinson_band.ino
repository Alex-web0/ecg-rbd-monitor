// AD8232 ECG -> LoLin NodeMCU V3 (ESP8266) -> USB serial, one ADC value per line.
//
// Wiring:
//   AD8232 3.3V   -> 3V   (not 5V / VIN)
//   AD8232 GND    -> G
//   AD8232 OUTPUT -> A0   (10-bit ADC, 0..1023)
//   AD8232 LO+    -> D1   (optional, set USE_LEADS_OFF true once wired)
//   AD8232 LO-    -> D2   (optional)
//
// Output: "<adc>\n" at SAMPLE_RATE_HZ, 115200 baud, over USB. Leads off -> "0".
// Read it with:  make gui / make log, PORT=/dev/cu.usbserial-…

#include <ESP8266WiFi.h>

// ---- settings --------------------------------------------------------------
const unsigned long BAUD           = 115200;
const unsigned long SAMPLE_RATE_HZ = 250;      // must match --fs in ecg_logger.py
const bool          USE_LEADS_OFF  = false;

const int ECG_PIN      = A0;
const int LO_PLUS_PIN  = D1;   // GPIO5
const int LO_MINUS_PIN = D2;   // GPIO4
// ----------------------------------------------------------------------------

const unsigned long SAMPLE_INTERVAL_US = 1000000UL / SAMPLE_RATE_HZ;
unsigned long nextSampleUs;

void setup() {
  // Radio off: the ESP8266 ADC is noticeably noisier while Wi-Fi is active.
  WiFi.mode(WIFI_OFF);
  WiFi.forceSleepBegin();

  Serial.begin(BAUD);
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
  }
  yield();                          // keep the ESP8266 background tasks happy
}
