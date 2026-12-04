#pragma once
// FT6336U capacitive touch, read directly over I2C (same registers Freenove's FT6336U library uses).
// Pins (Freenove Sketch_11.1_Touch): SDA 16, SCL 15, RST 18, INT 17. Address 0x38.
// Coordinates come back in the panel's native portrait frame: x 0..239, y 0..319.
#include <Arduino.h>
#include <Wire.h>

namespace ft6336 {

static constexpr uint8_t ADDR = 0x38;
static constexpr int PIN_SDA = 16, PIN_SCL = 15, PIN_RST = 18, PIN_INT = 17;

static bool readRegs(uint8_t reg, uint8_t *buf, size_t n) {
  Wire.beginTransmission(ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)ADDR, (int)n) != (int)n) return false;
  for (size_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

static uint8_t readReg(uint8_t reg) {
  uint8_t v = 0xFF;
  readRegs(reg, &v, 1);
  return v;
}

static void begin() {
  pinMode(PIN_INT, INPUT_PULLUP);
  pinMode(PIN_RST, OUTPUT);
  digitalWrite(PIN_RST, LOW);
  delay(10);
  digitalWrite(PIN_RST, HIGH);
  delay(300);  // controller boot time
  Wire.begin(PIN_SDA, PIN_SCL, 400000);
}

// "TP chip=0x64 vendor=0x11 fw=0x.." — 0xFF everywhere means the chip isn't answering.
static void report(Print &out) {
  out.printf("TP chip=0x%02X vendor=0x%02X fw=0x%02X mode=0x%02X\n", readReg(0xA3), readReg(0xA8),
             readReg(0xA6), readReg(0x00));
}

// Returns true while a finger is down; x/y in raw portrait coordinates.
static bool read(int &x, int &y) {
  uint8_t b[5];  // 0x02 TD_STATUS, 0x03 P1_XH, 0x04 P1_XL, 0x05 P1_YH, 0x06 P1_YL
  if (!readRegs(0x02, b, sizeof b)) return false;
  const uint8_t points = b[0] & 0x0F;
  if (points == 0 || points > 2) return false;
  x = ((b[1] & 0x0F) << 8) | b[2];
  y = ((b[3] & 0x0F) << 8) | b[4];
  return true;
}

}  // namespace ft6336
