#include <Arduino.h>
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#include <BLE2902.h>
#include <BLECharacteristic.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEService.h>

namespace {

// ESP32-S3-LCD-0.96 onboard panel wiring.
constexpr int LCD_SCLK = 12;
constexpr int LCD_MOSI = 11;
constexpr int LCD_MISO = 13;
constexpr int LCD_CS = 39;
constexpr int LCD_DC = 40;
constexpr int LCD_RST = 38;
constexpr int LCD_BL = 41;

constexpr uint16_t COLOR_BG = 0x0841;
constexpr uint16_t COLOR_PANEL = 0x18E3;
constexpr uint16_t COLOR_CYAN = 0x07FF;
constexpr uint16_t COLOR_LILAC = 0xD3BF;
constexpr uint16_t COLOR_TEXT = 0xFFFF;
constexpr uint16_t COLOR_MUTED = 0xBDF7;
constexpr uint16_t COLOR_PET = 0xC5A5;
constexpr uint16_t COLOR_PET_DARK = 0x62A8;
constexpr uint16_t COLOR_BLACK = 0x0000;

const char* const SERVICE_UUID = "d5f0b100-7f7c-4a76-8f0d-5a6f2a3d1000";
const char* const COMMAND_UUID = "d5f0b101-7f7c-4a76-8f0d-5a6f2a3d1000";
const char* const STATUS_UUID = "d5f0b102-7f7c-4a76-8f0d-5a6f2a3d1000";

Adafruit_ST7735 lcd(&SPI, LCD_CS, LCD_DC, LCD_RST);
HardwareSerial debugSerial(0);
BLECharacteristic* commandCharacteristic = nullptr;
BLECharacteristic* statusCharacteristic = nullptr;
bool clientConnected = false;
String lastCommand = "BOOT";
uint32_t lastFrameMs = 0;

void publishStatus(const String& status) {
    if (statusCharacteristic == nullptr) {
        return;
    }
    statusCharacteristic->setValue(std::string(status.c_str()));
    if (clientConnected) {
        statusCharacteristic->notify();
    }
}

void drawPet() {
    const int cx = 80;
    const int cy = 43;
    lcd.fillRoundRect(cx - 22, cy - 16, 44, 30, 6, COLOR_PET);
    lcd.fillTriangle(cx - 20, cy - 14, cx - 15, cy - 29, cx - 5, cy - 16, COLOR_PET);
    lcd.fillTriangle(cx + 20, cy - 14, cx + 15, cy - 29, cx + 5, cy - 16, COLOR_PET);
    lcd.fillRoundRect(cx - 16, cy - 3, 11, 9, 3, COLOR_PET_DARK);
    lcd.fillRoundRect(cx + 5, cy - 3, 11, 9, 3, COLOR_PET_DARK);
    lcd.fillCircle(cx - 11, cy + 1, 2, COLOR_BLACK);
    lcd.fillCircle(cx + 11, cy + 1, 2, COLOR_BLACK);
    lcd.fillRect(cx - 3, cy + 8, 6, 3, COLOR_LILAC);
    lcd.fillRoundRect(cx - 25, cy + 12, 50, 5, 2, COLOR_PET_DARK);
}

void drawScreen(const String& status) {
    lcd.fillScreen(COLOR_BG);
    lcd.drawFastHLine(0, 2, 160, COLOR_CYAN);
    lcd.setTextWrap(false);
    lcd.setTextSize(1);
    lcd.setTextColor(COLOR_TEXT, COLOR_BG);
    lcd.setCursor(5, 8);
    lcd.print("SURIOS // PET");
    lcd.setTextColor(COLOR_LILAC, COLOR_BG);
    lcd.setCursor(96, 8);
    lcd.print("ESP32-S3");
    drawPet();

    lcd.fillRoundRect(3, 66, 154, 11, 3, COLOR_PANEL);
    lcd.setTextColor(COLOR_MUTED, COLOR_PANEL);
    lcd.setCursor(7, 69);
    lcd.print(status.substring(0, 25));
}

void showCommand(const String& command) {
    lastCommand = command;
    drawScreen(command);
    publishStatus(String("OK:") + command);
    debugSerial.print("[PET] command: ");
    debugSerial.println(command);
}

void handleCommand(String command) {
    command.trim();
    if (command.isEmpty()) {
        return;
    }
    command.toUpperCase();
    showCommand(command);
}

class PetServerCallbacks final : public BLEServerCallbacks {
public:
    void onConnect(BLEServer*) override {
        clientConnected = true;
        publishStatus("CONECTADO");
        debugSerial.println("[BLE] client connected");
    }

    void onDisconnect(BLEServer* server) override {
        clientConnected = false;
        debugSerial.println("[BLE] client disconnected");
        delay(20);
        server->startAdvertising();
    }
};

class PetCommandCallbacks final : public BLECharacteristicCallbacks {
public:
    void onWrite(BLECharacteristic* characteristic) override {
        std::string value = characteristic->getValue();
        if (!value.empty()) {
            handleCommand(String(value.c_str()));
        }
    }
};

void startBle() {
    BLEDevice::init("SuriOS PET");
    BLEServer* server = BLEDevice::createServer();
    server->setCallbacks(new PetServerCallbacks());

    BLEService* service = server->createService(SERVICE_UUID);
    commandCharacteristic = service->createCharacteristic(
        COMMAND_UUID,
        BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
    commandCharacteristic->setCallbacks(new PetCommandCallbacks());

    statusCharacteristic = service->createCharacteristic(
        STATUS_UUID,
        BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
    statusCharacteristic->addDescriptor(new BLE2902());
    statusCharacteristic->setValue("LISTO");
    service->start();

    BLEAdvertising* advertising = BLEDevice::getAdvertising();
    advertising->addServiceUUID(SERVICE_UUID);
    advertising->setScanResponse(true);
    advertising->setMinPreferred(0x06);
    advertising->setMinPreferred(0x12);
    BLEDevice::startAdvertising();
    debugSerial.println("[BLE] advertising as SuriOS PET");
}

void setupDisplay() {
    pinMode(LCD_BL, OUTPUT);
    digitalWrite(LCD_BL, LOW);
    SPI.begin(LCD_SCLK, LCD_MISO, LCD_MOSI, LCD_CS);
    lcd.initR(INITR_MINI160x80);
    lcd.setRotation(3);
    lcd.setTextWrap(false);
    digitalWrite(LCD_BL, HIGH);
    drawScreen("LISTO / BLE");
}

}  // namespace

void setup() {
    debugSerial.begin(115200);
    delay(250);
    debugSerial.println();
    debugSerial.println("=== PET SuriOS ESP32-S3 ===");
    debugSerial.printf("Display: %dx%d / ST7735\n", SURIOS_LCD_WIDTH, SURIOS_LCD_HEIGHT);
    setupDisplay();
    startBle();
}

void loop() {
    const uint32_t now = millis();
    if (now - lastFrameMs >= 1000) {
        lastFrameMs = now;
        // Keep the status visible while the first hardware integration is exercised.
        drawScreen(lastCommand);
    }
    delay(5);
}
