// Compile with the Wi-Fi details of the stream project, so the password is stored only once:
//   --build-property "compiler.cpp.extra_flags=-I<full path>/s3_cam/wifi_live_stream"
// Network-only speed test, camera switchable. Commands arrive as one text line on TCP 5001:
//   C <mhz>        camera on with this clock, 0 = off
//   T <ms> <win>   send filler bytes for <ms>; win = extra send window in bytes, 0 = stock
// UDP 5000: packet "<ms>" makes the board blast UDP back to the sender.
#include <WiFi.h>
#include <secrets.h>
#include "esp_camera.h"
#include "lwip/priv/tcp_priv.h"
#include "lwip/sockets.h"
#include "lwip/tcpip.h"

WiFiServer srv(5001);
static uint8_t filler[8192];
static bool camOn = false;

static int setCam(int mhz) {
  if (camOn) { esp_camera_deinit(); camOn = false; }
  if (!mhz) return 0;
  camera_config_t c = {};
  c.pin_pwdn = c.pin_reset = -1;
  c.pin_xclk = 40; c.pin_sccb_sda = 17; c.pin_sccb_scl = 18;
  c.pin_d7 = 39; c.pin_d6 = 41; c.pin_d5 = 42; c.pin_d4 = 12;
  c.pin_d3 = 3; c.pin_d2 = 14; c.pin_d1 = 47; c.pin_d0 = 13;
  c.pin_vsync = 21; c.pin_href = 38; c.pin_pclk = 11;
  c.xclk_freq_hz = mhz * 1000000;
  c.ledc_timer = LEDC_TIMER_0; c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_JPEG; c.frame_size = FRAMESIZE_SVGA; c.jpeg_quality = 10;
  c.fb_count = 2; c.fb_location = CAMERA_FB_IN_PSRAM; c.grab_mode = CAMERA_GRAB_LATEST;
  int e = esp_camera_init(&c);
  camOn = e == ESP_OK;
  return e;
}

// The stock library allows 5744 unconfirmed bytes per connection. Give this one more.
static bool growWindow(uint16_t remotePort, int extra) {
  bool ok = false;
  LOCK_TCPIP_CORE();
  for (tcp_pcb *p = tcp_active_pcbs; p; p = p->next)
    if (p->local_port == 5001 && p->remote_port == remotePort) { p->snd_buf += extra; ok = true; }
  UNLOCK_TCPIP_CORE();
  return ok;
}

static void serve(void *arg) {
  WiFiClient *c = (WiFiClient *)arg;
  c->setNoDelay(true);
  c->setTimeout(3000);
  String l = c->readStringUntil('\n');
  int a = 0, b = 0;
  sscanf(l.c_str() + 1, "%d %d", &a, &b);
  if (l[0] == 'C') c->printf("cam %d\n", setCam(a));
  if (l[0] == 'T') {
    if (b) growWindow(c->remotePort(), b);
    uint32_t t = millis();
    while (millis() - t < (uint32_t)a && c->write(filler, sizeof filler) == sizeof filler) {}
  }
  c->stop();
  delete c;
  vTaskDelete(NULL);
}

static void udpTask(void *) {
  int s = socket(AF_INET, SOCK_DGRAM, 0);
  sockaddr_in me = {}, from;
  me.sin_family = AF_INET; me.sin_port = htons(5000);
  bind(s, (sockaddr *)&me, sizeof me);
  char b[16];
  for (;;) {
    socklen_t n = sizeof from;
    int r = recvfrom(s, b, 15, 0, (sockaddr *)&from, &n);
    if (r <= 0) continue;
    b[r] = 0;
    uint32_t ms = atoi(b), t = millis();
    while (millis() - t < ms)
      if (sendto(s, filler, 1400, 0, (sockaddr *)&from, n) < 0) vTaskDelay(1);
  }
}

void setup() {
  Serial.begin(115200);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  WiFi.setSleep(false);
  while (WiFi.status() != WL_CONNECTED) delay(100);
  srv.begin();
  xTaskCreatePinnedToCore(udpTask, "udp", 4096, NULL, 2, NULL, 1);
}

void loop() {
  WiFiClient c = srv.accept();
  if (c) xTaskCreatePinnedToCore(serve, "tcp", 8192, new WiFiClient(c), 2, NULL, 1);
  static uint32_t last;
  if (millis() - last > 2000) {
    last = millis();
    Serial.printf("IP %s signal %d channel %d\n", WiFi.localIP().toString().c_str(), WiFi.RSSI(), WiFi.channel());
  }
  delay(2);
}
