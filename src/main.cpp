// CYD Media Remote — touch media keys + bass/treble for the Freenove FNK0104B.
//
// Media keys go out as standard USB HID Consumer Control usages, so the OS handles them
// with no extra software. Bass/treble go out over the USB serial port as text lines:
//   device -> host:  "EQ bass=<dB> treble=<dB>"   (on every change, and in reply to "?")
//   host -> device:  "?"                           (ask for the current values)
//   host -> device:  "TIME <local seconds>"        (wall clock for the screensaver)
// host/cyd-eq.py turns those lines into gains on a PipeWire EQ.

#include <Arduino.h>
#include <Preferences.h>
#include "USB.h"
#include "USBHIDConsumerControl.h"
#include "display.h"
#include "touch.h"
#include "saver.h"
#include "esp32-hal-tinyusb.h"

// HID Consumer Page usages (HID Usage Tables, page 0x0C)
static constexpr uint16_t K_NEXT = 0x00B5;
static constexpr uint16_t K_PREV = 0x00B6;
static constexpr uint16_t K_PLAY_PAUSE = 0x00CD;
static constexpr uint16_t K_MUTE = 0x00E2;
static constexpr uint16_t K_VOL_UP = 0x00E9;
static constexpr uint16_t K_VOL_DOWN = 0x00EA;

static constexpr int EQ_MIN = -12;  // dB
static constexpr int EQ_MAX = 12;

static LGFX lcd;
static USBHIDConsumerControl consumer;
static Preferences prefs;

// ---- colours ---------------------------------------------------------------
static const uint16_t C_BG = lcd.color565(14, 16, 22);
static const uint16_t C_BTN = lcd.color565(38, 44, 58);
static const uint16_t C_BTN_DOWN = lcd.color565(80, 160, 255);
static const uint16_t C_FG = lcd.color565(230, 234, 242);
static const uint16_t C_DIM = lcd.color565(130, 138, 156);
static const uint16_t C_TRACK = lcd.color565(50, 56, 72);
static const uint16_t C_BASS = lcd.color565(255, 140, 60);
static const uint16_t C_TREBLE = lcd.color565(90, 200, 255);

// ---- layout (landscape 320x240) ---------------------------------------------
enum Icon { I_PREV, I_PLAY, I_NEXT, I_VOL_DOWN, I_MUTE, I_VOL_UP };

struct Button {
  int16_t x, y, w, h;
  Icon icon;
  uint16_t key;
  bool repeats;  // auto-repeat while held (volume)
};

static Button buttons[] = {
    {4, 4, 100, 82, I_PREV, K_PREV, false},
    {110, 4, 100, 82, I_PLAY, K_PLAY_PAUSE, false},
    {216, 4, 100, 82, I_NEXT, K_NEXT, false},
    {4, 92, 100, 56, I_VOL_DOWN, K_VOL_DOWN, true},
    {110, 92, 100, 56, I_MUTE, K_MUTE, false},
    {216, 92, 100, 56, I_VOL_UP, K_VOL_UP, true},
};
static constexpr int N_BUTTONS = sizeof(buttons) / sizeof(buttons[0]);

struct Slider {
  int16_t y;  // row top; row is 44 px tall
  const char *name;
  uint16_t colour;
  int value;
};

static Slider sliders[] = {
    {150, "BASS", C_BASS, 0},
    {196, "TREBLE", C_TREBLE, 0},
};
static constexpr int N_SLIDERS = 2;
static constexpr int16_t TRACK_X0 = 78;   // left of the label column is the name
static constexpr int16_t TRACK_X1 = 270;  // right of the track is the value text
static constexpr int16_t ROW_H = 44;

// ---- drawing ----------------------------------------------------------------
static void drawIcon(const Button &b, uint16_t fg) {
  const int cx = b.x + b.w / 2, cy = b.y + b.h / 2;
  switch (b.icon) {
    case I_PLAY:  // play triangle + pause bars
      lcd.fillTriangle(cx - 26, cy - 16, cx - 26, cy + 16, cx - 2, cy, fg);
      lcd.fillRect(cx + 6, cy - 16, 7, 32, fg);
      lcd.fillRect(cx + 19, cy - 16, 7, 32, fg);
      break;
    case I_NEXT:
      lcd.fillTriangle(cx - 22, cy - 16, cx - 22, cy + 16, cx, cy, fg);
      lcd.fillTriangle(cx, cy - 16, cx, cy + 16, cx + 22, cy, fg);
      lcd.fillRect(cx + 22, cy - 16, 5, 32, fg);
      break;
    case I_PREV:
      lcd.fillTriangle(cx + 22, cy - 16, cx + 22, cy + 16, cx, cy, fg);
      lcd.fillTriangle(cx, cy - 16, cx, cy + 16, cx - 22, cy, fg);
      lcd.fillRect(cx - 27, cy - 16, 5, 32, fg);
      break;
    case I_VOL_DOWN:
    case I_VOL_UP:
    case I_MUTE: {
      // speaker body
      lcd.fillRect(cx - 24, cy - 6, 8, 12, fg);
      lcd.fillTriangle(cx - 16, cy - 6, cx - 4, cy - 14, cx - 4, cy + 6, fg);
      lcd.fillTriangle(cx - 16, cy + 6, cx - 4, cy - 6, cx - 4, cy + 14, fg);
      if (b.icon == I_MUTE) {
        for (int t = -1; t <= 1; t++) {
          lcd.drawLine(cx + 4 + t, cy - 8, cx + 18 + t, cy + 8, fg);
          lcd.drawLine(cx + 4 + t, cy + 8, cx + 18 + t, cy - 8, fg);
        }
      } else {
        lcd.fillRect(cx + 4, cy - 2, 16, 4, fg);  // minus
        if (b.icon == I_VOL_UP) lcd.fillRect(cx + 10, cy - 8, 4, 16, fg);  // plus
      }
      break;
    }
  }
}

static void drawButton(const Button &b, bool down) {
  lcd.fillRoundRect(b.x, b.y, b.w, b.h, 10, down ? C_BTN_DOWN : C_BTN);
  drawIcon(b, down ? C_BG : C_FG);
}

static int16_t valueToX(int v) {
  return TRACK_X0 + (int32_t)(v - EQ_MIN) * (TRACK_X1 - TRACK_X0) / (EQ_MAX - EQ_MIN);
}

static int xToValue(int16_t x) {
  x = constrain(x, TRACK_X0, TRACK_X1);
  const int32_t span = TRACK_X1 - TRACK_X0;
  const int32_t steps = EQ_MAX - EQ_MIN;
  return EQ_MIN + ((int32_t)(x - TRACK_X0) * steps + span / 2) / span;
}

static void drawSlider(const Slider &s) {
  const int cy = s.y + ROW_H / 2;
  lcd.fillRect(0, s.y, 320, ROW_H, C_BG);

  lcd.setTextDatum(textdatum_t::middle_left);
  lcd.setTextColor(s.colour, C_BG);
  lcd.setFont(&fonts::Font2);
  lcd.drawString(s.name, 6, cy);

  // track, centre tick, filled part from 0 to the value
  const int zx = valueToX(0), vx = valueToX(s.value);
  lcd.fillRoundRect(TRACK_X0, cy - 3, TRACK_X1 - TRACK_X0, 6, 3, C_TRACK);
  lcd.fillRect(zx - 1, cy - 9, 2, 18, C_DIM);
  if (vx != zx) lcd.fillRect(min(zx, vx), cy - 3, abs(vx - zx), 6, s.colour);
  lcd.fillCircle(vx, cy, 10, s.colour);

  char buf[8];
  snprintf(buf, sizeof buf, "%+d", s.value);
  lcd.setTextDatum(textdatum_t::middle_right);
  lcd.setTextColor(C_FG, C_BG);
  lcd.setFont(&fonts::Font4);
  lcd.drawString(buf, 316, cy);
}

static void drawAll() {
  lcd.fillScreen(C_BG);
  for (auto &b : buttons) drawButton(b, false);
  for (auto &s : sliders) drawSlider(s);
}

// ---- EQ state: report + persist ------------------------------------------------
static uint32_t eqDirtyAt = 0;  // millis() of last unsaved change, 0 = saved

static void reportEq() {
  Serial.printf("EQ bass=%d treble=%d\n", sliders[0].value, sliders[1].value);
}

static void eqChanged() {
  reportEq();
  eqDirtyAt = millis();
}

static void saveEqIfIdle() {
  // Save 2 s after the last change, so dragging a slider doesn't wear the flash.
  if (eqDirtyAt && millis() - eqDirtyAt > 2000) {
    prefs.putInt("bass", sliders[0].value);
    prefs.putInt("treble", sliders[1].value);
    eqDirtyAt = 0;
  }
}

// ---- screensaver: the time bouncing around the screen ---------------------------------
// Starts after SAVER_AFTER_MS with no touch. The touch that wakes it sends no key.
static constexpr uint32_t SAVER_AFTER_MS = 2 * 60 * 1000;
static constexpr uint32_t SAVER_FRAME_MS = 40;  // 1 px per frame = 25 px/s
static constexpr uint8_t BRIGHT_ON = 200, BRIGHT_SAVER = 50;
static constexpr int SPR_MARGIN = 2;  // black border > step size, so each push erases the trail

static LGFX_Sprite clockSpr(&lcd);
static bool saverOn = false;
static uint32_t lastActivity = 0, lastFrame = 0;
static saver::Bouncer bouncer{0, 0, 1, 1};
static char shownText[12] = "";
static int colourIdx = 0;

// Wall clock from the host ("TIME" command). -1 = not set yet, shows "--:--".
static int64_t clockBase = -1;
static uint32_t clockSyncMs = 0;

static int64_t localSeconds() {
  if (clockBase < 0) return -1;
  return clockBase + (int64_t)((millis() - clockSyncMs) / 1000);
}

static uint16_t saverColour(int i) {
  static const uint16_t cs[] = {C_FG, C_BASS, C_TREBLE, lcd.color565(120, 230, 140),
                                lcd.color565(240, 120, 200), lcd.color565(250, 220, 90)};
  return cs[i % (sizeof cs / sizeof cs[0])];
}

static void renderClockSprite(const char *text) {
  lcd.setFont(&fonts::FreeSansBold24pt7b);
  const int w = lcd.textWidth(text) + 2 * SPR_MARGIN;
  const int h = lcd.fontHeight() + 2 * SPR_MARGIN;
  if (clockSpr.width() != w || clockSpr.height() != h) {
    // Size changed ("9:59" -> "10:00"): clear where the old one was.
    if (clockSpr.width()) lcd.fillRect(bouncer.x, bouncer.y, clockSpr.width(), clockSpr.height(), TFT_BLACK);
    clockSpr.deleteSprite();
    clockSpr.createSprite(w, h);
  }
  clockSpr.fillSprite(TFT_BLACK);
  clockSpr.setFont(&fonts::FreeSansBold24pt7b);
  clockSpr.setTextDatum(textdatum_t::middle_center);
  clockSpr.setTextColor(saverColour(colourIdx), TFT_BLACK);
  clockSpr.drawString(text, w / 2, h / 2);
}

static void enterSaver() {
  saverOn = true;
  lcd.fillScreen(TFT_BLACK);
  lcd.setBrightness(BRIGHT_SAVER);
  clockSpr.deleteSprite();
  shownText[0] = 0;
  bouncer = {(int)random(0, 160), (int)random(0, 160), random(2) ? 1 : -1, random(2) ? 1 : -1};
  Serial.println("SAVER on");
}

static void exitSaver() {
  saverOn = false;
  clockSpr.deleteSprite();
  lcd.setBrightness(BRIGHT_ON);
  drawAll();
  lastActivity = millis();
  Serial.println("SAVER off");
}

static void saverFrame() {
  const uint32_t now = millis();
  if (now - lastFrame < SAVER_FRAME_MS) return;
  lastFrame = now;
  char text[12];
  saver::formatClock(localSeconds(), text, sizeof text);
  if (strcmp(text, shownText) != 0) {
    strcpy(shownText, text);
    renderClockSprite(text);
  }
  if (bouncer.step(clockSpr.width(), clockSpr.height(), lcd.width(), lcd.height())) {
    colourIdx++;  // new colour on every bounce
    renderClockSprite(shownText);
  }
  clockSpr.pushSprite(bouncer.x, bouncer.y);
}

// ---- touch calibration (serial command "CAL") ------------------------------------
// Shows one crosshair at a time at a known screen point, waits for a tap, and logs
//   CAL target=<sx>,<sy> raw=<rx>,<ry> samples=<n>
// using the average of every raw reading during the tap. Sends no keys and changes no EQ.
static void drawAll();
static void runCalibration() {
  static const int16_t pts[][2] = {{20, 20}, {300, 20}, {300, 220}, {20, 220}, {160, 120}};
  for (auto &p : pts) {
    lcd.fillScreen(TFT_BLACK);
    lcd.drawFastHLine(p[0] - 15, p[1], 31, TFT_WHITE);
    lcd.drawFastVLine(p[0], p[1] - 15, 31, TFT_WHITE);
    lcd.drawCircle(p[0], p[1], 6, TFT_RED);
    lcd.setTextDatum(textdatum_t::middle_center);
    lcd.setTextColor(TFT_WHITE, TFT_BLACK);
    lcd.setFont(&fonts::Font2);
    lcd.drawString("tap the crosshair", 160, (p[1] < 120) ? 150 : 90);

    int rx, ry;
    while (ft6336::read(rx, ry)) delay(10);  // wait for release of any previous touch
    delay(200);
    while (!ft6336::read(rx, ry)) delay(10);  // wait for a touch
    long sx = 0, sy = 0;
    int n = 0;
    uint32_t lastSeen = millis();
    while (millis() - lastSeen < 150) {  // until released for 150 ms
      if (ft6336::read(rx, ry)) {
        Serial.printf("CALRAW %d,%d\n", rx, ry);
        sx += rx;
        sy += ry;
        n++;
        lastSeen = millis();
      }
      delay(20);
    }
    Serial.printf("CAL target=%d,%d raw=%ld,%ld samples=%d\n", p[0], p[1], n ? sx / n : -1,
                  n ? sy / n : -1, n);
  }
  Serial.println("CAL done");
  drawAll();
  lastActivity = millis();
}

static void readSerial() {
  static char line[32];
  static uint8_t len = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      line[len] = 0;
      if (len && strcmp(line, "?") == 0) {
        reportEq();
        ft6336::report(Serial);
      }
      // "BOOTLOADER": reboot into the ROM download mode, so flashing needs no buttons.
      if (len && strcmp(line, "CAL") == 0) {
        if (saverOn) exitSaver();
        runCalibration();
      }
      if (len > 5 && strncmp(line, "TIME ", 5) == 0) {
        clockBase = strtoll(line + 5, nullptr, 10);
        clockSyncMs = millis();
      }
      if (len && strcmp(line, "SAVER") == 0 && !saverOn) enterSaver();  // start it now (testing)
      if (len && strcmp(line, "BOOTLOADER") == 0) {
        Serial.println("OK rebooting to bootloader");
        Serial.flush();
        delay(100);
        // The core's version hands USB back to the USB-Serial/JTAG controller first; a bare
        // FORCE_DOWNLOAD_BOOT + esp_restart() left the ROM loader off the bus 2 times in 3.
        usb_persist_restart(RESTART_BOOTLOADER);
      }
      len = 0;
    } else if (len < sizeof(line) - 1) {
      line[len++] = c;
    }
  }
}

// ---- touch handling ---------------------------------------------------------
enum Target { T_NONE, T_BUTTON, T_SLIDER, T_RESET };
static Target target = T_NONE;
static int targetIdx = -1;
static uint32_t pressedAt = 0, lastRepeat = 0;

static bool inside(const Button &b, int x, int y) {
  return x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h;
}

static void tap(uint16_t key) {
  consumer.press(key);
  delay(10);
  consumer.release();
  Serial.printf("KEY 0x%04X\n", key);
}

static void onTouchDown(int x, int y) {
  for (int i = 0; i < N_BUTTONS; i++) {
    if (inside(buttons[i], x, y)) {
      target = T_BUTTON;
      targetIdx = i;
      pressedAt = lastRepeat = millis();
      drawButton(buttons[i], true);
      tap(buttons[i].key);
      return;
    }
  }
  for (int i = 0; i < N_SLIDERS; i++) {
    if (y >= sliders[i].y && y < sliders[i].y + ROW_H) {
      targetIdx = i;
      // Tapping the name resets the slider to 0; anywhere else drags it.
      target = (x < TRACK_X0 - 12) ? T_RESET : T_SLIDER;
      return;
    }
  }
}

static void onTouchHeld(int x, int y) {
  if (target == T_BUTTON && buttons[targetIdx].repeats) {
    const uint32_t now = millis();
    if (now - pressedAt > 400 && now - lastRepeat > 90) {
      lastRepeat = now;
      tap(buttons[targetIdx].key);
    }
  } else if (target == T_SLIDER) {
    int v = xToValue(x);
    if (v != sliders[targetIdx].value) {
      sliders[targetIdx].value = v;
      drawSlider(sliders[targetIdx]);
      eqChanged();
    }
  }
}

static void onTouchUp() {
  if (target == T_BUTTON) {
    drawButton(buttons[targetIdx], false);
  } else if (target == T_RESET && sliders[targetIdx].value != 0) {
    sliders[targetIdx].value = 0;
    drawSlider(sliders[targetIdx]);
    eqChanged();
  }
  target = T_NONE;
  targetIdx = -1;
}

// ---- main ------------------------------------------------------------------------
void setup() {
  consumer.begin();
  USB.begin();
  Serial.begin(115200);

  prefs.begin("eq", false);
  sliders[0].value = constrain(prefs.getInt("bass", 0), EQ_MIN, EQ_MAX);
  sliders[1].value = constrain(prefs.getInt("treble", 0), EQ_MIN, EQ_MAX);

  lcd.init();
  ft6336::begin();
  ft6336::report(Serial);
  lcd.setRotation(1);  // landscape, USB on the right
  lcd.setBrightness(BRIGHT_ON);
  drawAll();
  randomSeed(esp_random());
  lastActivity = millis();
}

void loop() {
  // The touch controller can drop out for a frame or two mid-press. Count it as released
  // only after RELEASE_MS with no contact, so one tap never sends a key twice.
  static constexpr uint32_t RELEASE_MS = 80;
  static bool wasDown = false;
  static uint32_t lastContact = 0;
  static int32_t lastX = 0, lastY = 0;
  int32_t x, y;
  int rx = 0, ry = 0;
  bool down = ft6336::read(rx, ry);
  if (down) {
    // Raw is the panel's portrait frame. Least-squares fit from a 5-point "CAL" run on this
    // board (2026-12-03): (20,20)->raw(38,292) (300,20)->(45,11) (300,220)->(223,5)
    // (20,220)->(211,288) (160,120)->(120,153).
    x = constrain(309 - (ry * 99) / 100, 0, 319);
    y = constrain((rx * 113) / 100 - 24, 0, 239);
  }
  if (down) {
    lastContact = millis();
    lastX = x;
    lastY = y;
  } else if (wasDown && millis() - lastContact < RELEASE_MS) {
    down = true;  // brief dropout: hold the last position
    x = lastX;
    y = lastY;
  }

  // The touch that wakes the screensaver is swallowed until it lifts, so it sends no key.
  static bool swallow = false;
  if (swallow) {
    if (!down) swallow = false;
  } else if (saverOn) {
    if (down) {
      exitSaver();
      swallow = true;
    }
  } else if (down && !wasDown) {
    Serial.printf("TOUCH raw=%d,%d at=%d,%d\n", rx, ry, (int)x, (int)y);
    onTouchDown(x, y);
  }
  else if (down) onTouchHeld(x, y);
  else if (wasDown) onTouchUp();
  wasDown = down;

  if (down) lastActivity = millis();
  if (!saverOn && !down && millis() - lastActivity > SAVER_AFTER_MS) enterSaver();
  if (saverOn) saverFrame();

  readSerial();
  saveEqIfIdle();
  delay(10);
}
