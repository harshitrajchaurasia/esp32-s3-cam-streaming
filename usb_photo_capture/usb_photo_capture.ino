// USB photo capture: send 'p' over USB serial, board replies with sensor info and one JPEG.
// Pin map for the Edgehax S3 CAM, decoded from its factory demo (same as Espressif "ESP32S3_CAM_LCD").
#include "esp_camera.h"

static esp_err_t camErr = ESP_FAIL;
static bool sensorJpeg = true;

static esp_err_t startCamera(pixformat_t format) {
  camera_config_t c = {};
  c.pin_pwdn = -1;
  c.pin_reset = -1;
  c.pin_xclk = 40;      // clock we give the camera
  c.pin_sccb_sda = 17;  // control bus: ask "who are you?", change settings
  c.pin_sccb_scl = 18;
  c.pin_d7 = 39;        // d0..d7: the 8 wires pixels arrive on
  c.pin_d6 = 41;
  c.pin_d5 = 42;
  c.pin_d4 = 12;
  c.pin_d3 = 3;
  c.pin_d2 = 14;
  c.pin_d1 = 47;
  c.pin_d0 = 13;
  c.pin_vsync = 21;     // "new picture starts"
  c.pin_href = 38;      // "this line is valid"
  c.pin_pclk = 11;      // "read one pixel now"
  c.xclk_freq_hz = 20000000;
  c.ledc_timer = LEDC_TIMER_0;
  c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = format;
  c.frame_size = FRAMESIZE_VGA;
  c.jpeg_quality = 10;
  c.fb_count = 2;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;
  return esp_camera_init(&c);
}

static void sendAll(const uint8_t *data, size_t len) {
  uint32_t lastProgress = millis();
  while (len && millis() - lastProgress < 3000) {
    size_t n = Serial.write(data, len < 1024 ? len : 1024);
    if (n) lastProgress = millis();
    data += n;
    len -= n;
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(true);  // driver error messages go to USB too
}

static void initCamera() {  // on first request, so the host sees the driver log
  camErr = startCamera(PIXFORMAT_JPEG);
  if (camErr == ESP_ERR_NOT_SUPPORTED) {  // sensors without a JPEG encoder (GC0308, GC2145...)
    sensorJpeg = false;
    camErr = startCamera(PIXFORMAT_RGB565);
  }
}

void loop() {
  if (Serial.read() != 'p') return;
  if (camErr != ESP_OK) initCamera();
  if (camErr != ESP_OK) {
    Serial.printf("ERR init 0x%x, psram %u\n", camErr, ESP.getPsramSize());
    return;
  }
  sensor_t *s = esp_camera_sensor_get();
  camera_sensor_info_t *info = esp_camera_sensor_get_info(&s->id);
  Serial.printf("SENSOR %s PID=0x%x jpeg=%d\n", info ? info->name : "unknown", s->id.PID, sensorJpeg);

  for (int i = 0; i < 10; i++) {  // let auto exposure settle
    camera_fb_t *old = esp_camera_fb_get();
    if (old) esp_camera_fb_return(old);
    delay(100);
  }
  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("ERR no frame");
    return;
  }
  uint8_t *jpg = fb->buf;
  size_t len = fb->len;
  if (!sensorJpeg && !frame2jpg(fb, 85, &jpg, &len)) {
    Serial.println("ERR jpeg convert");
    esp_camera_fb_return(fb);
    return;
  }
  Serial.printf("JPEG %u\n", len);
  sendAll(jpg, len);
  if (!sensorJpeg) free(jpg);
  esp_camera_fb_return(fb);
}
