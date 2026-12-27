#include <Arduino.h>

HardwareSerial debugSerial(0);

void setup() {
    debugSerial.begin(115200);
    delay(500);
    debugSerial.println();
    debugSerial.println("=== SURIOS DIAG OK ===");
    debugSerial.printf("free_heap=%u\n", ESP.getFreeHeap());
    pinMode(21, OUTPUT);
    digitalWrite(21, HIGH);
}

void loop() {
    debugSerial.println("DIAG_ALIVE");
    delay(1000);
}
