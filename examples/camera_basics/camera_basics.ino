// The smallest useful camera sketch for this board: a starting point for your own project.
// It takes a picture every two seconds and prints its size. Open the Serial Monitor at 115200.
// Board settings are in docs/build.md. PSRAM must be set to "OPI PSRAM".
#include "esp_camera.h"

static bool startCamera() {
  camera_config_t c = {};
  c.pin_pwdn = -1;  // not connected on this board
  c.pin_reset = -1;
  c.pin_xclk = 40;
  c.pin_sccb_sda = 17;
  c.pin_sccb_scl = 18;
  c.pin_d0 = 13;
  c.pin_d1 = 47;
  c.pin_d2 = 14;
  c.pin_d3 = 3;
  c.pin_d4 = 12;
  c.pin_d5 = 42;
  c.pin_d6 = 41;
  c.pin_d7 = 39;
  c.pin_vsync = 21;
  c.pin_href = 38;
  c.pin_pclk = 11;
  c.xclk_freq_hz = 12000000;  // keep this at 12 MHz or lower if you also use Wi-Fi
  c.ledc_timer = LEDC_TIMER_0;
  c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size = FRAMESIZE_SVGA;  // 800x600. The biggest is FRAMESIZE_UXGA, 1600x1200
  c.jpeg_quality = 12;            // lower number = better picture, bigger file
  c.fb_count = 2;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;
  return esp_camera_init(&c) == ESP_OK;
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println(startCamera() ? "Camera ready" : "Camera failed. Check the ribbon cable and the PSRAM setting");
}

void loop() {
  camera_fb_t *picture = esp_camera_fb_get();
  if (picture) {
    // picture->buf holds the JPEG, picture->len is its size in bytes. Save it, send it, look at it here.
    Serial.printf("Got a %ux%u picture, %u bytes\n", picture->width, picture->height, picture->len);
    esp_camera_fb_return(picture);  // always give it back, or the camera stops after two pictures
  }
  delay(2000);
}
