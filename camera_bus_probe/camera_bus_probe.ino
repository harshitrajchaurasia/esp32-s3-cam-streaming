// Camera control bus probe: does anything answer, without using the camera driver?
// Upload, then send 'p' in Serial Monitor (115200). This replaces the sketch on the board.
// Pins below are for the Edgehax S3 CAM. Not yet run with these pins (the first runs used a wrong map).
#include <Wire.h>

const int PIN_XCLK = 40, PIN_SDA = 17, PIN_SCL = 18;

static int rd(uint8_t addr, uint16_t reg, bool wide) {
  Wire.beginTransmission(addr);
  if (wide) Wire.write(reg >> 8);
  Wire.write(reg & 0xFF);
  if (Wire.endTransmission() != 0) return -1;
  if (Wire.requestFrom((int)addr, 1) != 1) return -1;
  return Wire.read();
}

static void wr(uint8_t addr, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(val);
  Wire.endTransmission();
}

static bool clockOn;
static int idleSda, idleScl;

void setup() {
  Serial.begin(115200);
  // A wire with an external pull-up resistor stays HIGH even against our weak pull-down.
  pinMode(PIN_SDA, INPUT_PULLDOWN);
  pinMode(PIN_SCL, INPUT_PULLDOWN);
  delay(10);
  idleSda = digitalRead(PIN_SDA);
  idleScl = digitalRead(PIN_SCL);
  pinMode(PIN_SDA, INPUT);  // remove the pull-down again, or it can disturb the bus
  pinMode(PIN_SCL, INPUT);
  clockOn = ledcAttach(PIN_XCLK, 8000000, 1) && ledcWrite(PIN_XCLK, 1);  // camera XCLK
  delay(300);
  Wire.begin(PIN_SDA, PIN_SCL, 100000);
}

void loop() {
  if (Serial.read() != 'p') return;
  Serial.printf("clock on=%d  SDA idle=%d  SCL idle=%d\n", clockOn, idleSda, idleScl);
  for (int pass = 1; pass <= 3; pass++) {
    Serial.printf("scan %d\n", pass);
    for (uint8_t a = 8; a < 0x78; a++) {
      Wire.beginTransmission(a);
      if (Wire.endTransmission() != 0) continue;
      Serial.printf("device at 0x%02x\n", a);
      Serial.printf("  8-bit  F0=%d F1=%d 00=%d 0A=%d 0B=%d FC=%d FD=%d\n", rd(a, 0xF0, false), rd(a, 0xF1, false),
                    rd(a, 0x00, false), rd(a, 0x0A, false), rd(a, 0x0B, false), rd(a, 0xFC, false), rd(a, 0xFD, false));
      Serial.printf("  16-bit 300A=%d 300B=%d 3107=%d 3108=%d\n", rd(a, 0x300A, true), rd(a, 0x300B, true),
                    rd(a, 0x3107, true), rd(a, 0x3108, true));
      if (a == 0x30) {  // OV2640 keeps its ID in register bank 1
        wr(a, 0xFF, 0x01);
        Serial.printf("  bank1  0A=%d 0B=%d\n", rd(a, 0x0A, false), rd(a, 0x0B, false));
      }
    }
    delay(500);
  }
  Serial.println("done");
}
