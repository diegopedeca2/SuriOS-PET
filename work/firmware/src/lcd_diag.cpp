#include <Arduino.h>
#include <SPI.h>
#include <BLEDevice.h>
#include <BLEServer.h>

namespace {

constexpr int LCD_SCLK = 12;
constexpr int LCD_MOSI = 11;
constexpr int LCD_MISO = 13;
constexpr int LCD_CS = 39;
constexpr int LCD_DC = 40;
constexpr int LCD_RST = 38;
constexpr int LCD_BL = 41;

SPISettings lcdSettings(20000000, MSBFIRST, SPI_MODE0);

void writeBytes(const uint8_t* bytes, size_t length, bool dataMode) {
    SPI.beginTransaction(lcdSettings);
    digitalWrite(LCD_CS, LOW);
    digitalWrite(LCD_DC, dataMode ? HIGH : LOW);
    SPI.writeBytes(bytes, length);
    digitalWrite(LCD_CS, HIGH);
    SPI.endTransaction();
}

void writeCommand(uint8_t command) {
    writeBytes(&command, 1, false);
}

void writeCommandData(uint8_t command, const uint8_t* data, size_t length) {
    writeCommand(command);
    writeBytes(data, length, true);
}

void hardReset() {
    digitalWrite(LCD_RST, LOW);
    delay(200);
    digitalWrite(LCD_RST, HIGH);
    delay(200);
}

void setWindow(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1) {
    uint8_t xData[4] = {
        static_cast<uint8_t>((x0 + 1) >> 8), static_cast<uint8_t>(x0 + 1),
        static_cast<uint8_t>((x1 + 1) >> 8), static_cast<uint8_t>(x1 + 1)};
    uint8_t yData[4] = {
        static_cast<uint8_t>((y0 + 26) >> 8), static_cast<uint8_t>(y0 + 26),
        static_cast<uint8_t>((y1 + 26) >> 8), static_cast<uint8_t>(y1 + 26)};
    writeCommandData(0x2A, xData, sizeof(xData));
    writeCommandData(0x2B, yData, sizeof(yData));
    writeCommand(0x2C);
}

void fillScreen(uint16_t color) {
    setWindow(0, 0, 159, 79);
    uint8_t row[160 * 2];
    for (int i = 0; i < 160; ++i) {
        row[i * 2] = static_cast<uint8_t>(color >> 8);
        row[i * 2 + 1] = static_cast<uint8_t>(color);
    }

    SPI.beginTransaction(lcdSettings);
    digitalWrite(LCD_CS, LOW);
    digitalWrite(LCD_DC, HIGH);
    for (int y = 0; y < 80; ++y) {
        SPI.writeBytes(row, sizeof(row));
    }
    digitalWrite(LCD_CS, HIGH);
    SPI.endTransaction();
}

void readRegister(uint8_t command, uint8_t* result, size_t length) {
    SPI.beginTransaction(lcdSettings);
    digitalWrite(LCD_CS, LOW);
    digitalWrite(LCD_DC, LOW);
    SPI.transfer(command);
    digitalWrite(LCD_DC, HIGH);
    SPI.transfer(0x00);
    for (size_t i = 0; i < length; ++i) {
        result[i] = SPI.transfer(0x00);
    }
    digitalWrite(LCD_CS, HIGH);
    SPI.endTransaction();
}

void printRegister(const char* label, uint8_t command, size_t length) {
    uint8_t values[4] = {0};
    readRegister(command, values, length);
    Serial.print(label);
    for (size_t i = 0; i < length; ++i) {
        Serial.printf(" %02X", values[i]);
    }
    Serial.println();
}

void initPanel() {
    pinMode(LCD_BL, OUTPUT);
    pinMode(LCD_CS, OUTPUT);
    pinMode(LCD_DC, OUTPUT);
    pinMode(LCD_RST, OUTPUT);
    digitalWrite(LCD_BL, LOW);
    digitalWrite(LCD_CS, HIGH);
    digitalWrite(LCD_DC, HIGH);

    SPI.begin(LCD_SCLK, LCD_MISO, LCD_MOSI, LCD_CS);
    hardReset();

    writeCommand(0x11);
    delay(120);
    writeCommand(0x21);
    const uint8_t b1[] = {0x05, 0x3A, 0x3A};
    const uint8_t b2[] = {0x05, 0x3A, 0x3A};
    const uint8_t b3[] = {0x05, 0x3A, 0x3A, 0x05, 0x3A, 0x3A};
    const uint8_t b4[] = {0x03};
    const uint8_t c0[] = {0x62, 0x02, 0x04};
    const uint8_t c1[] = {0xC0};
    const uint8_t c2[] = {0x0D, 0x00};
    const uint8_t c3[] = {0x8D, 0x6A};
    const uint8_t c4[] = {0x8D, 0xEE};
    const uint8_t c5[] = {0x0E};
    const uint8_t e0[] = {0x10, 0x0E, 0x02, 0x03, 0x0E, 0x07, 0x02, 0x07,
                          0x0A, 0x12, 0x27, 0x37, 0x00, 0x0D, 0x0E, 0x10};
    const uint8_t e1[] = {0x10, 0x0E, 0x03, 0x03, 0x0F, 0x06, 0x02, 0x08,
                          0x0A, 0x13, 0x26, 0x36, 0x00, 0x0D, 0x0E, 0x10};
    writeCommandData(0xB1, b1, sizeof(b1));
    writeCommandData(0xB2, b2, sizeof(b2));
    writeCommandData(0xB3, b3, sizeof(b3));
    writeCommandData(0xB4, b4, sizeof(b4));
    writeCommandData(0xC0, c0, sizeof(c0));
    writeCommandData(0xC1, c1, sizeof(c1));
    writeCommandData(0xC2, c2, sizeof(c2));
    writeCommandData(0xC3, c3, sizeof(c3));
    writeCommandData(0xC4, c4, sizeof(c4));
    writeCommandData(0xC5, c5, sizeof(c5));
    writeCommandData(0xE0, e0, sizeof(e0));
    writeCommandData(0xE1, e1, sizeof(e1));
    const uint8_t colorMode[] = {0x05};
    const uint8_t orientation[] = {0xA8};
    writeCommandData(0x3A, colorMode, sizeof(colorMode));
    writeCommandData(0x36, orientation, sizeof(orientation));
    writeCommand(0x29);
    delay(100);
    digitalWrite(LCD_BL, HIGH);
}

void advertiseProbeResult() {
    uint8_t id[3] = {0};
    uint8_t status[4] = {0};
    readRegister(0x04, id, sizeof(id));
    readRegister(0x09, status, sizeof(status));

    char name[32];
    snprintf(name, sizeof(name), "LCD-%02X%02X%02X-S%02X%02X%02X%02X",
             id[0], id[1], id[2], status[0], status[1], status[2], status[3]);
    BLEDevice::init(name);
    BLEServer* server = BLEDevice::createServer();
    BLEService* service = server->createService(
        "d5f0b100-7f7c-4a76-8f0d-5a6f2a3d1000");
    service->createCharacteristic(
        "d5f0b102-7f7c-4a76-8f0d-5a6f2a3d1000",
        BLECharacteristic::PROPERTY_READ);
    service->start();
    BLEDevice::getAdvertising()->addServiceUUID(
        "d5f0b100-7f7c-4a76-8f0d-5a6f2a3d1000");
    BLEDevice::getAdvertising()->setScanResponse(true);
    BLEDevice::startAdvertising();
    Serial.printf("%s\n", name);
}

}  // namespace

void setup() {
    Serial.begin(115200);
    delay(250);
    initPanel();
    advertiseProbeResult();
    Serial.println("LCD_DIAG_READY");
}

void loop() {
    printRegister("LCD_ID", 0x04, 3);
    printRegister("LCD_STATUS", 0x09, 4);
    fillScreen(0xF800);
    delay(1000);
    fillScreen(0x07E0);
    delay(1000);
    fillScreen(0x001F);
    delay(1000);
    fillScreen(0xFFFF);
    delay(1000);
}
