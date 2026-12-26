// Live video in a browser.
// How it works ("MJPEG"): the board keeps one web connection open and pushes
// JPEG pictures down it one after another. The browser shows the newest one.
#include <WebServer.h>
#include <WiFi.h>
#include "esp_camera.h"
#include "lwip/priv/tcp_priv.h"
#include "lwip/tcpip.h"
#include "secrets.h"  // your Wi-Fi name and password, see secrets.example.h

WebServer server(80);  // 80 = the normal web port
static bool cameraOk = false;
static int lastReason = 0;  // why the router last dropped or refused us

// When Wi-Fi fails: say why, and list the networks this board can actually see.
static void explainWifiFailure() {
  Serial.printf("Router reason %d: %s\n", lastReason, WiFi.disconnectReasonName((wifi_err_reason_t)lastReason));
  Serial.println("(NO_AP_FOUND = wrong name or 5 GHz only. HANDSHAKE_TIMEOUT or AUTH_FAIL = usually wrong password.)");
  WiFi.disconnect();
  int n = WiFi.scanNetworks();
  Serial.printf("Board sees %d networks:\n", n);
  for (int i = 0; i < n; i++)
    Serial.printf("  \"%s\" %d dBm%s\n", WiFi.SSID(i).c_str(), WiFi.RSSI(i),
                  WiFi.SSID(i) == WIFI_SSID ? "  <- yours" : "");
  WiFi.scanDelete();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);  // keep trying
}

static esp_err_t startCamera() {
  camera_config_t c = {};
  c.pin_pwdn = -1;
  c.pin_reset = -1;
  c.pin_xclk = 40;  // Edgehax S3 CAM pin map, same as in usb_photo_capture
  c.pin_sccb_sda = 17;
  c.pin_sccb_scl = 18;
  c.pin_d7 = 39;
  c.pin_d6 = 41;
  c.pin_d5 = 42;
  c.pin_d4 = 12;
  c.pin_d3 = 3;
  c.pin_d2 = 14;
  c.pin_d1 = 47;
  c.pin_d0 = 13;
  c.pin_vsync = 21;
  c.pin_href = 38;
  c.pin_pclk = 11;
  c.xclk_freq_hz = 12000000;         // 12 MHz: steady. 16 and up made video stutter on this board (measured)
  c.ledc_timer = LEDC_TIMER_0;
  c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_JPEG;  // OV2640 compresses inside the sensor
  c.frame_size = FRAMESIZE_UXGA;    // reserve memory for the biggest size; real size is chosen later
  c.jpeg_quality = 10;              // 0-63, LOWER number = better picture, bigger file
  c.fb_count = 2;                   // two picture buffers: one filling, one sending
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;  // skip old pictures, keeps delay low
  return esp_camera_init(&c);
}

struct Size {
  const char *name;
  framesize_t id;
};
static const Size SIZES[] = {{"qvga", FRAMESIZE_QVGA}, {"vga", FRAMESIZE_VGA}, {"svga", FRAMESIZE_SVGA},
                             {"xga", FRAMESIZE_XGA},   {"hd", FRAMESIZE_HD},   {"uxga", FRAMESIZE_UXGA}};
static String size = "svga";  // current settings, changed by the links on the page
static int quality = 12;  // pictures under about 20 KB go out in one push; busy views are bigger and slower
static int xclk = 12;  // camera clock in MHz, adjustable with ?xclk= to experiment

// Read ?size=...&q=... from the web address and tell the sensor.
static void applySettings() {
  if (server.hasArg("size")) size = server.arg("size");
  if (server.hasArg("q")) quality = constrain(server.arg("q").toInt(), 5, 63);
  sensor_t *s = esp_camera_sensor_get();
  if (!s) return;
  for (const Size &z : SIZES)
    if (size == z.name) s->set_framesize(s, z.id);
  s->set_quality(s, quality);
  if (server.hasArg("xclk")) {
    xclk = constrain(server.arg("xclk").toInt(), 4, 20);
    s->set_xclk(s, LEDC_TIMER_0, xclk);
  }
}

static void handlePage() {
  applySettings();
  String html = "<title>ESP32 camera</title><body style='margin:0;background:#000;color:#fff;font:16px sans-serif;"
                "text-align:center'><p>Size:";
  for (const Size &z : SIZES) html += String(" <a style='color:#6cf' href='/?size=") + z.name + "'>" + z.name + "</a>";
  html += "</p><img src='/stream' style='max-width:100%;max-height:90vh'>";
  server.send(200, "text/html", html);
}

static WiFiClient viewer;  // the one browser currently watching
static uint32_t frames, bytes, camMs, sendMs, since;

// TCP may only have a limited number of bytes "in the air" until the PC confirms them. The Arduino core is
// built with 5744, so the board mostly sat waiting: about 120 KB/s on a radio that can do 4000.
// This edits the network library's own counter, because the core comes precompiled. Measure again after a core
// update. The clean way is a custom build with a larger CONFIG_LWIP_TCP_SND_BUF_DEFAULT.
static int extraWindow = 17232;  // 12 more packets. ?win=0 gives stock behaviour, to compare
static void growSendWindow(WiFiClient &c) {
  uint16_t port = c.remotePort();  // ask before locking, these calls use the lock too
  uint32_t ip = c.remoteIP();
  LOCK_TCPIP_CORE();
  for (tcp_pcb *p = tcp_active_pcbs; p; p = p->next)
    if (p->local_port == 80 && p->remote_port == port && ip_2_ip4(&p->remote_ip)->addr == ip)
      p->snd_buf += extraWindow;
  UNLOCK_TCPIP_CORE();
}

// One viewer at a time, the newest one wins. Give each viewer its own task if several must watch.
static void handleStream() {
  applySettings();
  viewer.stop();
  viewer = server.client();
  viewer.setNoDelay(true);  // send at once, do not wait to bundle small writes
  if (server.hasArg("win")) extraWindow = constrain(server.arg("win").toInt(), 0, 17232);
  growSendWindow(viewer);
  viewer.print("HTTP/1.1 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=frame\r\n\r\n");
  Serial.println("Viewer connected, sending pictures");
  frames = bytes = camMs = sendMs = 0;
  since = millis();
}

// Send one picture. Called again and again from loop(), so the server can still answer others in between.
static void sendFrame() {
  uint32_t t0 = millis();
  camera_fb_t *fb = esp_camera_fb_get();  // borrow the newest picture
  if (!fb) {  // the driver gives up after about 4 s; the video is frozen for that long
    Serial.printf("Camera gave no picture, waited %u ms\n", millis() - t0);
    return;
  }
  uint32_t t1 = millis();
  viewer.printf("--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n", fb->len);
  size_t len = fb->len;
  size_t sent = viewer.write(fb->buf, len);
  esp_camera_fb_return(fb);  // give the buffer back, or the camera stops
  if (sent != len) {
    viewer.stop();
    Serial.println("Viewer left");
    return;
  }
  viewer.print("\r\n");
  if (millis() - t1 > 500) Serial.printf("Slow Wi-Fi send: %u ms for %u KB\n", millis() - t1, len / 1024);

  frames++;
  bytes += len;
  camMs += t1 - t0;
  sendMs += millis() - t1;
  if (millis() - since >= 5000) {
    Serial.printf("%s q%d xclk%d: %.1f pictures/s, %u KB each, camera wait %u ms, Wi-Fi send %u ms, signal %d dBm\n",
                  size.c_str(), quality, xclk, frames * 1000.0 / (millis() - since), bytes / frames / 1024,
                  camMs / frames, sendMs / frames, WiFi.RSSI());
    frames = bytes = camMs = sendMs = 0;
    since = millis();
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(true);  // also show the camera driver's own warnings
  delay(1500);

  esp_err_t err = startCamera();
  cameraOk = err == ESP_OK;
  Serial.printf("Camera: %s (0x%x)\n", cameraOk ? "ready" : "FAILED", err);

  Serial.printf("Joining Wi-Fi \"%s\" (2.4 GHz only)...\n", WIFI_SSID);
  WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t info) { lastReason = info.wifi_sta_disconnected.reason; },
               ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  WiFi.setSleep(false);  // no radio naps, smoother video
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(500);

  server.on("/", handlePage);
  server.on("/stream", handleStream);
  server.begin();
}

void loop() {
  server.handleClient();
  if (viewer.connected()) sendFrame();

  static uint32_t last = 0;
  if (millis() - last >= 10000) {  // repeat the address so you never miss it
    last = millis();
    if (!cameraOk) Serial.println("Camera FAILED, check pins and ribbon");
    if (WiFi.status() == WL_CONNECTED)
      Serial.printf("Open http://%s/ in a browser\n", WiFi.localIP().toString().c_str());
    else
      explainWifiFailure();
  }
  delay(1);
}
