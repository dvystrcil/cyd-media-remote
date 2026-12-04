#pragma once
// LovyanGFX setup for the Freenove FNK0104B.
// Display: ILI9341 on SPI — MOSI 11, SCLK 12, MISO 13, CS 10, DC 46, BL 45, no RST pin.
// Touch:   FT6336U on I2C — SDA 16, SCL 15, INT 17, RST 18, address 0x38.
#include <LovyanGFX.hpp>

class LGFX : public lgfx::LGFX_Device {
  lgfx::Panel_ILI9341 _panel;
  lgfx::Bus_SPI _bus;
  lgfx::Light_PWM _light;

 public:
  LGFX() {
    {
      auto cfg = _bus.config();
      cfg.spi_host = SPI2_HOST;
      cfg.spi_mode = 0;
      cfg.freq_write = 40000000;
      cfg.freq_read = 16000000;
      cfg.pin_sclk = 12;
      cfg.pin_mosi = 11;
      cfg.pin_miso = 13;
      cfg.pin_dc = 46;
      cfg.dma_channel = SPI_DMA_CH_AUTO;
      _bus.config(cfg);
      _panel.setBus(&_bus);
    }
    {
      auto cfg = _panel.config();
      cfg.pin_cs = 10;
      cfg.pin_rst = -1;
      cfg.pin_busy = -1;
      cfg.panel_width = 240;
      cfg.panel_height = 320;
      cfg.invert = true;     // Freenove setup: TFT_INVERSION_ON
      cfg.rgb_order = false; // Freenove setup: TFT_BGR (LovyanGFX's ILI9341 default)
      cfg.readable = true;
      cfg.bus_shared = false;
      _panel.config(cfg);
    }
    {
      auto cfg = _light.config();
      cfg.pin_bl = 45;
      cfg.invert = false;
      cfg.freq = 44100;
      cfg.pwm_channel = 7;
      _light.config(cfg);
      _panel.setLight(&_light);
    }
    // Touch is read directly in touch.h (FT6336U over Wire), not through LovyanGFX.
    setPanel(&_panel);
  }
};
