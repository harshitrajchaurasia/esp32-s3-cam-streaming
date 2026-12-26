// ESP32-S3 CAM: a small network camera with live video, photos, settings and updates in the browser.
// First start: join the Wi-Fi network "ESP32-CAM-Setup" and enter your own Wi-Fi details there.
// Video is "MJPEG": the board keeps a connection open and pushes JPEG pictures down it one after another.
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <Update.h>
#include <WebServer.h>
#include <WiFi.h>
#include "esp_camera.h"
#include "lwip/priv/tcp_priv.h"
#include "lwip/sockets.h"
#include "lwip/tcpip.h"
#include "page.h"
#include "setup_page.h"
#if __has_include("secrets.h")
#include "secrets.h"  // optional, saves the setup step while developing. See secrets.example.h
#endif

#define APP_VERSION "1.0.0"
static const char SETUP_WIFI[] = "ESP32-CAM-Setup";
static const int BOOT_BUTTON = 0;
static const int MAX_VIEWERS = 3;

// Browsers open spare connections and send nothing on them. The library answers one connection at a time and waits
// 5 seconds for such a silent one, so the page hangs. This moves on after half a second if somebody else is waiting.
struct CameraServer : WebServer {
  using WebServer::WebServer;
  void handle() {
    if (_currentStatus == HC_WAIT_READ && millis() - _statusChange > 500 && !_currentClient.available() && _server.hasClient()) {
      _currentClient.stop();
      _currentStatus = HC_NONE;
    }
    handleClient();
  }
};
static CameraServer server(80);
static DNSServer dns;
static Preferences pictureStore, deviceStore;  // kept in flash, so they survive a power cut
static String deviceName, password;            // password empty = open to everyone on your Wi-Fi
static bool cameraOk, setupMode;
static uint32_t cameraRestarts;
static int lastReason;  // why the router last dropped or refused us

// ---------------------------------------------------------------- camera

static esp_err_t startCamera() {
  camera_config_t c = {};
  c.pin_pwdn = -1;
  c.pin_reset = -1;
  c.pin_xclk = 40;  // same pins as Espressif's CAMERA_MODEL_ESP32S3_CAM_LCD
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
  c.xclk_freq_hz = 12000000;  // see SAFE_CLOCK below. 16 MHz and up made video stutter on this board (measured)
  c.ledc_timer = LEDC_TIMER_0;
  c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_JPEG;  // OV2640 compresses inside the sensor
  c.frame_size = FRAMESIZE_UXGA;    // reserve memory for the biggest size; the real size is chosen later
  c.jpeg_quality = 10;
  c.fb_count = 2;  // two picture buffers: one filling, one sending
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;  // skip old pictures, keeps delay low
  return esp_camera_init(&c);
}

static const char *const SIZE_NAMES[] = {"qvga", "vga", "svga", "xga", "hd", "uxga"};
static const framesize_t SIZE_IDS[] = {FRAMESIZE_QVGA, FRAMESIZE_VGA, FRAMESIZE_SVGA,
                                       FRAMESIZE_XGA,  FRAMESIZE_HD,  FRAMESIZE_UXGA};

// Starting values. Everything here can also be changed on the camera page.
static int size = 2;      // position in SIZE_NAMES, 2 = svga
static int quality = 12;  // pictures under about 20 KB go out in one push; busy views are bigger and slower
static int xclk = 12;     // camera clock in MHz

// At times the board loses most of its Wi-Fi packets. It comes and goes, and I don't know what starts it.
// During one such spell 12 MHz lost over 40% and 8 MHz none. So when sending stalls, the app drops to 8 MHz for a while.
static const int SAFE_CLOCK = 8;
static int clockNow = 12;
static uint32_t loweredAt, raisedAt, clockDrops;
static uint32_t retryAfter = 2 * 60000;  // doubles each time the faster clock fails again soon

static int changeSize(sensor_t *s, framesize_t id) {
  int e = s->set_framesize(s, id);
  if (s->status.colorbar) s->set_colorbar(s, 1);  // the driver drops the test pattern when the size changes
  return e;
}
static int setSize(sensor_t *s, int v) { size = v; return changeSize(s, SIZE_IDS[v]); }
static int setQuality(sensor_t *s, int v) { quality = v; return s->set_quality(s, v); }
static int useClock(sensor_t *s, int mhz) { clockNow = mhz; return s->set_xclk(s, LEDC_TIMER_0, mhz); }
static int setClock(sensor_t *s, int v) { xclk = v; return useClock(s, v); }

static void lowerClock() {
  sensor_t *s = esp_camera_sensor_get();
  if (!s || clockNow <= SAFE_CLOCK) return;
  retryAfter = !raisedAt || millis() - raisedAt > 10 * 60000 ? 2 * 60000 : min(retryAfter * 2, (uint32_t)30 * 60000);
  loweredAt = millis();
  clockDrops++;
  useClock(s, SAFE_CLOCK);
  Serial.printf("Wi-Fi is struggling, camera clock down to %d MHz for %lu s\n", SAFE_CLOCK, retryAfter / 1000);
}

static void maybeRaiseClock() {
  sensor_t *s = esp_camera_sensor_get();
  if (!s || clockNow >= xclk || millis() - loweredAt < retryAfter) return;
  raisedAt = millis();
  useClock(s, xclk);
  Serial.printf("Camera clock back to %d MHz\n", xclk);
}

// Brightness, contrast, colour strength and effect share a few registers inside the OV2640. The driver's own
// functions overwrite each other there: contrast leaves the picture dark, and colour strength switches brightness
// off. So this writes all four together, from the values the driver remembers.
static int applyLook(sensor_t *s) {
  static const uint8_t EFFECT[][3] = {{0x00, 0x80, 0x80}, {0x40, 0x80, 0x80}, {0x18, 0x80, 0x80}, {0x18, 0x40, 0xC0},
                                      {0x18, 0x40, 0x40}, {0x18, 0xA0, 0x40}, {0x18, 0x40, 0xA6}};
  const camera_status_t &now = s->status;
  const uint8_t *effect = EFFECT[now.special_effect];
  uint8_t colour = 0x48 + 16 * now.saturation;
  int lift = 0x20 - 10 * now.contrast + 16 * now.brightness;  // the first part keeps mid grey in place
  const uint8_t regs[] = {(uint8_t)(0x06 | effect[0]), 0,  // switches: brightness and contrast, colour, effect
                          0, colour, colour, effect[1], effect[2],
                          0x20, (uint8_t)(0x20 + 4 * now.contrast), (uint8_t)abs(lift), (uint8_t)(lift < 0 ? 0x08 : 0x00)};
  const int ADDRESS = 0x7C, DATA = 0x7D;  // register pair that leads to the shared ones
  for (int i = 0; i < 11; i++) {
    if (i == 1 || i == 2) continue;
    if (s->set_reg(s, ADDRESS, 0xFF, i) != 0 || s->set_reg(s, DATA, 0xFF, regs[i]) != 0) return -1;
  }
  return 0;
}
#define LOOK(field) [](sensor_t *s, int v) { s->status.field = v; return applyLook(s); }

// One line per setting on the page. To add one: name (15 letters at most), text, lowest, highest,
// how to read it, how to change it, choices for a drop-down (or nullptr), and whether it goes under "Advanced".
struct Control {
  const char *name, *label;
  int min, max;
  int (*get)(sensor_t *);
  int (*set)(sensor_t *, int);
  const char *options;
  bool advanced;
};
#define READ(field) [](sensor_t *s) { return (int)s->status.field; }
#define WRITE(function) [](sensor_t *s, int v) { return s->function(s, v); }
static const Control CONTROLS[] = {
    {"size", "Size", 0, 5, [](sensor_t *) { return size; }, setSize,
     R"~(["320x240","640x480","800x600 (smooth)","1024x768","1280x720 (detail)","1600x1200 (slow)"])~", false},
    {"q", "JPEG quality: lower is better but slower", 5, 63, [](sensor_t *) { return quality; }, setQuality, nullptr, false},
    {"brightness", "Brightness", -2, 2, READ(brightness), LOOK(brightness), nullptr, false},
    {"contrast", "Contrast", -2, 2, READ(contrast), LOOK(contrast), nullptr, false},
    {"saturation", "Colour strength", -2, 2, READ(saturation), LOOK(saturation), nullptr, false},
    {"light", "Light", 0, 4, READ(wb_mode), WRITE(set_wb_mode), R"~(["Automatic","Sunny","Cloudy","Office","Home"])~", false},
    {"effect", "Effect", 0, 6, READ(special_effect), LOOK(special_effect),
     R"~(["None","Negative","Black and white","Red tint","Green tint","Blue tint","Sepia"])~", false},
    {"hmirror", "Mirror left-right", 0, 1, READ(hmirror), WRITE(set_hmirror), nullptr, false},
    {"vflip", "Flip top-bottom", 0, 1, READ(vflip), WRITE(set_vflip), nullptr, false},
    {"auto_exposure", "Automatic exposure", 0, 1, READ(aec), WRITE(set_exposure_ctrl), nullptr, true},
    {"exposure_level", "Automatic exposure: darker or lighter", -2, 2, READ(ae_level), WRITE(set_ae_level), nullptr, true},
    {"night", "Night mode: longer exposure", 0, 1, READ(aec2), WRITE(set_aec2), nullptr, true},
    {"exposure", "Manual exposure", 0, 1200, READ(aec_value), WRITE(set_aec_value), nullptr, true},
    {"auto_gain", "Automatic gain", 0, 1, READ(agc), WRITE(set_gain_ctrl), nullptr, true},
    {"gain_limit", "Automatic gain limit", 0, 6, READ(gainceiling),
     [](sensor_t *s, int v) { return s->set_gainceiling(s, (gainceiling_t)v); },
     R"~(["2x","4x","8x","16x","32x","64x","128x"])~", true},
    {"gain", "Manual gain: higher is brighter and grainier", 0, 30, READ(agc_gain), WRITE(set_agc_gain), nullptr, true},
    {"white_balance", "Automatic white balance", 0, 1, READ(awb), WRITE(set_whitebal), nullptr, true},
    {"lens_fix", "Lens shading correction", 0, 1, READ(lenc), WRITE(set_lenc), nullptr, true},
    {"black_pixels", "Repair black pixels", 0, 1, READ(bpc), WRITE(set_bpc), nullptr, true},
    {"white_pixels", "Repair white pixels", 0, 1, READ(wpc), WRITE(set_wpc), nullptr, true},
    {"test_pattern", "Test pattern (colour bars)", 0, 1, READ(colorbar), WRITE(set_colorbar), nullptr, true},
    {"xclk", "Camera clock in MHz: 8 is safest, 12 is faster", 5, 20, [](sensor_t *) { return xclk; }, setClock,
     nullptr, true},
};

static void loadPictureSettings() {
  sensor_t *s = esp_camera_sensor_get();
  if (!s) return;
  setSize(s, size);
  setQuality(s, quality);
  setClock(s, xclk);
  for (const Control &c : CONTROLS)
    if (pictureStore.isKey(c.name)) c.set(s, constrain((int)pictureStore.getInt(c.name), c.min, c.max));
}

static void restartCamera() {
  esp_camera_deinit();
  cameraOk = startCamera() == ESP_OK;
  cameraRestarts++;
  loadPictureSettings();
  Serial.printf("Camera restarted: %s\n", cameraOk ? "ready" : "FAILED");
}

// ---------------------------------------------------------------- video

static WiFiClient viewers[MAX_VIEWERS];
static int nextViewer;
static uint32_t frames, bytes, camMs, sendMs, since;
static float lastFps;  // from the latest 5 second report
static uint32_t lastKb;

static int viewerCount() {
  int n = 0;
  for (WiFiClient &v : viewers) n += v.connected();
  return n;
}

// TCP may only have a limited number of bytes "in the air" until the other side confirms them. The Arduino core
// is built with 5744, so the board mostly sat waiting: about 120 KB/s on a radio that can do 4000.
// This edits the network library's own counter, because the core comes precompiled. Measure again after a core
// update. The clean way is a custom build with a larger CONFIG_LWIP_TCP_SND_BUF_DEFAULT.
static int extraWindow = 17232;  // 12 more packets. /stream?win=0 gives stock behaviour, to compare
static void growSendWindow(WiFiClient &c) {
  uint16_t port = c.remotePort();  // ask before locking, these calls use the lock too
  uint32_t ip = c.remoteIP();
  LOCK_TCPIP_CORE();
  for (tcp_pcb *p = tcp_active_pcbs; p; p = p->next)
    if (p->local_port == 80 && p->remote_port == port && ip_2_ip4(&p->remote_ip)->addr == ip)
      p->snd_buf += extraWindow;
  UNLOCK_TCPIP_CORE();
}

// Settings in the address, such as /stream?size=hd&q=10, are for tests: they apply at once but are not saved.
static void handleStream() {
  sensor_t *s = esp_camera_sensor_get();
  if (!s) return server.send(503, "text/plain", "camera not working");
  for (int i = 0; i < 6; i++)
    if (server.arg("size") == SIZE_NAMES[i]) setSize(s, i);
  if (server.hasArg("q")) setQuality(s, constrain(server.arg("q").toInt(), 5, 63));
  if (server.hasArg("xclk")) setClock(s, constrain(server.arg("xclk").toInt(), 5, 20));
  if (server.hasArg("win")) extraWindow = constrain(server.arg("win").toInt(), 0, 17232);

  int slot = -1;
  for (int i = 0; i < MAX_VIEWERS; i++)
    if (!viewers[i].connected()) slot = i;
  if (slot < 0) {  // all places taken: the one that has watched longest makes room
    slot = nextViewer;
    nextViewer = (nextViewer + 1) % MAX_VIEWERS;
  }
  WiFiClient &v = viewers[slot];
  v.stop();
  v = server.client();
  v.setNoDelay(true);  // send at once, do not wait to bundle small writes
  growSendWindow(v);
  v.print("HTTP/1.1 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=frame\r\nCache-Control: no-store\r\n\r\n");
  Serial.printf("Viewer connected, %d watching\n", viewerCount());
  frames = bytes = camMs = sendMs = 0;
  since = millis();
}

// The library's own write() waits 10 seconds for a viewer that went to sleep, and everyone else waits with it.
static bool sendAll(WiFiClient &v, const uint8_t *data, size_t len) {
  uint32_t progress = millis();
  while (len) {
    int n = send(v.fd(), data, len, MSG_DONTWAIT);
    if (n > 0) {
      data += n;
      len -= n;
      progress = millis();
      continue;
    }
    if (n == 0 || (errno != EAGAIN && errno != EWOULDBLOCK && errno != ENOMEM)) return false;
    uint32_t waited = millis() - progress;
    if (waited > 4000) return false;
    if (waited > 1000) lowerClock();  // does nothing if it is low already
    delay(2);
  }
  return true;
}

// Send one picture to everyone watching. Called again and again from loop(), so the server can still
// answer other requests in between. A viewer with a bad connection slows down the others too, and is dropped after 4 seconds without progress.
static void sendFrame() {
  uint32_t t0 = millis();
  camera_fb_t *fb = esp_camera_fb_get();  // borrow the newest picture
  if (!fb) {  // the driver gives up after about 4 s; the video is frozen for that long
    Serial.printf("Camera gave no picture, waited %lu ms\n", millis() - t0);
    restartCamera();
    return;
  }
  uint32_t t1 = millis();
  size_t len = fb->len;
  for (WiFiClient &v : viewers) {
    if (!v.connected()) continue;
    char head[80];
    int n = snprintf(head, sizeof head, "\r\n--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n", len);
    if (!sendAll(v, (const uint8_t *)head, n) || !sendAll(v, fb->buf, len)) {
      v.stop();
      Serial.println("Viewer left");
    }
  }
  esp_camera_fb_return(fb);  // give the buffer back, or the camera stops
  uint32_t took = millis() - t1;
  // Bigger pictures and more viewers may take longer: 8 ms per KB is far slower than a healthy connection.
  if (took > 500 + 8 * (len / 1024) * max(viewerCount(), 1)) {
    Serial.printf("Slow Wi-Fi send: %lu ms for %u KB\n", took, len / 1024);
    lowerClock();
  }

  frames++;
  bytes += len;
  camMs += t1 - t0;
  sendMs += took;
  if (millis() - since >= 5000) {
    lastFps = frames * 1000.0 / (millis() - since);
    lastKb = bytes / frames / 1024;
    Serial.printf("%s q%d xclk%d: %.1f pictures/s, %lu KB each, camera wait %lu ms, Wi-Fi send %lu ms, signal %d dBm\n",
                  SIZE_NAMES[size], quality, clockNow, lastFps, lastKb, camMs / frames, sendMs / frames, WiFi.RSSI());
    frames = bytes = camMs = sendMs = 0;
    since = millis();
  }
}

// ---------------------------------------------------------------- web pages

// Other websites open in the same browser must not be able to change the camera.
static bool fromOurPage() {
  String origin = server.header("Origin");
  return origin.isEmpty() || origin == "http://" + server.hostHeader();
}

static void on(const char *path, HTTPMethod method, void (*handler)()) {
  server.on(path, method, [=] {
    if (password.length() && !server.authenticate("admin", password.c_str())) return server.requestAuthentication();
    if (method == HTTP_POST && !fromOurPage()) return server.send(403, "text/plain", "request came from another site");
    handler();
  });
}

static void answerThenRestart(const char *text) {
  server.send(200, "text/plain", text);
  delay(500);  // let the answer reach the browser
  ESP.restart();
}

static void handleStatus() {
  sensor_t *s = esp_camera_sensor_get();
  bool live = viewerCount() > 0;
  String j = String("{\"version\":\"" APP_VERSION "\",\"name\":\"") + deviceName + "\",\"ip\":\"" + WiFi.localIP().toString() +
             "\",\"camera\":" + (cameraOk ? "true" : "false") + ",\"password\":" + (password.length() ? "true" : "false") +
             ",\"fps\":" + String(live ? lastFps : 0, 1) + ",\"kb\":" + (live ? lastKb : 0) + ",\"viewers\":" + viewerCount() +
             ",\"signal\":" + WiFi.RSSI() + ",\"uptime\":" + millis() / 1000 + ",\"free_memory\":" + ESP.getFreeHeap() +
             ",\"camera_restarts\":" + cameraRestarts + ",\"clock\":" + clockNow + ",\"clock_drops\":" + clockDrops + ",\"controls\":[";
  if (s)
    for (const Control &c : CONTROLS) {
      if (&c != CONTROLS) j += ",";
      j += String("{\"name\":\"") + c.name + "\",\"label\":\"" + c.label + "\",\"min\":" + c.min + ",\"max\":" + c.max +
           ",\"value\":" + c.get(s) + ",\"advanced\":" + (c.advanced ? "true" : "false") +
           (c.options ? String(",\"options\":") + c.options : String()) + "}";
    }
  server.send(200, "application/json", j + "]}");
}

static void handleSet() {
  sensor_t *s = esp_camera_sensor_get();
  if (!s) return server.send(503, "text/plain", "camera not working");
  for (const Control &c : CONTROLS) {
    if (!server.hasArg(c.name)) continue;
    String text = server.arg(c.name);
    int v = text.toInt();
    if (String(v) != text || v < c.min || v > c.max) return server.send(400, "text/plain", "value out of range");
    if (c.set(s, v) != 0) return server.send(500, "text/plain", "camera did not accept it");
    pictureStore.putInt(c.name, v);
    return server.send(200, "text/plain", "ok");
  }
  server.send(404, "text/plain", "unknown setting");
}

// /photo gives the size the video uses, /photo?full=1 switches to 1600x1200 for one picture.
static void handlePhoto() {
  sensor_t *s = esp_camera_sensor_get();
  if (!s) return server.send(503, "text/plain", "camera not working");
  bool full = server.arg("full") == "1" && SIZE_IDS[size] != FRAMESIZE_UXGA;
  if (full) {
    changeSize(s, FRAMESIZE_UXGA);
    for (int i = 0; i < 5; i++) {  // old size still in the buffers, and exposure needs a moment
      camera_fb_t *old = esp_camera_fb_get();
      if (old) esp_camera_fb_return(old);
    }
  }
  camera_fb_t *fb = esp_camera_fb_get();
  if (fb) {
    WiFiClient c = server.client();
    growSendWindow(c);
    server.sendHeader("Cache-Control", "no-store");
    server.send_P(200, "image/jpeg", (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
  } else {
    server.send(503, "text/plain", "camera gave no picture");
  }
  if (full) changeSize(s, SIZE_IDS[size]);
}

static bool goodName(const String &n) {
  if (n.isEmpty() || n.length() > 24 || n[0] == '-' || n[n.length() - 1] == '-') return false;
  for (char c : n)
    if (!islower(c) && !isdigit(c) && c != '-') return false;
  return true;
}

static void handleDevice() {
  if (server.hasArg("name")) {
    if (!goodName(server.arg("name")))
      return server.send(400, "text/plain", "use 1 to 24 small letters, digits or dashes");
    deviceStore.putString("name", server.arg("name"));
  }
  if (server.hasArg("password")) {
    String p = server.arg("password");
    if (p.length() && (p.length() < 8 || p.length() > 63)) return server.send(400, "text/plain", "use 8 to 63 characters");
    deviceStore.putString("password", p);  // empty removes the password
  }
  answerThenRestart("saved, restarting");
}

// ---------------------------------------------------------------- update from the browser

static String updateError;
static bool updateDone;

static void handleUpdateData() {  // runs while the file comes in, so it has to check the password itself
  HTTPUpload &u = server.upload();
  if (u.status == UPLOAD_FILE_START) {
    updateDone = false;
    updateError = "";
    if (password.isEmpty()) updateError = "set a password first";
    else if (!server.authenticate("admin", password.c_str())) updateError = "wrong password";
    else if (!fromOurPage()) updateError = "request came from another site";
    else if (!Update.begin(UPDATE_SIZE_UNKNOWN)) updateError = Update.errorString();
  } else if (updateError.length()) {
    return;
  } else if (u.status == UPLOAD_FILE_WRITE) {
    if (Update.write(u.buf, u.currentSize) != u.currentSize) {
      updateError = Update.errorString();
      Update.abort();
    }
  } else if (u.status == UPLOAD_FILE_END) {
    updateDone = Update.end(true);  // also checks that the file is a complete program for this chip
    if (!updateDone) updateError = Update.errorString();
  } else {
    Update.abort();
    updateError = "upload stopped";
  }
}

static void handleUpdateResult() {
  if (updateDone) return answerThenRestart("updated, restarting");
  server.send(400, "text/plain", "not updated: " + (updateError.length() ? updateError : String("no file received")));
}

// ---------------------------------------------------------------- Wi-Fi

static String jsonText(const String &in) {  // network names can contain anything
  String out = "\"";
  for (char c : in) {
    if (c == '"' || c == '\\') out += '\\';
    if ((uint8_t)c >= 0x20) out += c;
  }
  return out + "\"";
}

// When Wi-Fi fails: say why, and list the networks this board can actually see.
static void explainWifiFailure() {
  Serial.printf("Router reason %d: %s\n", lastReason, WiFi.disconnectReasonName((wifi_err_reason_t)lastReason));
  Serial.println("(NO_AP_FOUND = wrong name or 5 GHz only. HANDSHAKE_TIMEOUT or AUTH_FAIL = usually wrong password.)");
}

static bool joinWifi() {
  String ssid = deviceStore.getString("ssid"), pass = deviceStore.getString("wifipass");
#ifdef WIFI_SSID
  if (ssid.isEmpty()) {
    ssid = WIFI_SSID;
    pass = WIFI_PASSWORD;
  }
#endif
  if (ssid.isEmpty()) return false;
  Serial.printf("Joining Wi-Fi \"%s\" (2.4 GHz only)...\n", ssid.c_str());
  WiFi.setHostname(deviceName.c_str());
  WiFi.begin(ssid, pass);
  WiFi.setSleep(false);  // no radio naps, smoother video
  for (int i = 0; i < 50 && WiFi.status() != WL_CONNECTED; i++) delay(500);
  if (WiFi.status() == WL_CONNECTED) return true;
  explainWifiFailure();
  return false;
}

static void startSetup() {
  setupMode = true;
  static String networks = "[";
  WiFi.disconnect();
  int n = WiFi.scanNetworks();
  Serial.printf("Board sees %d networks:\n", max(n, 0));
  for (int i = 0; i < n; i++) {
    Serial.printf("  \"%s\" %d dBm\n", WiFi.SSID(i).c_str(), WiFi.RSSI(i));
    networks += (i ? "," : "") + jsonText(WiFi.SSID(i));
  }
  networks += "]";
  WiFi.scanDelete();
  WiFi.mode(WIFI_AP);
  WiFi.softAP(SETUP_WIFI);
  dns.start(53, "*", WiFi.softAPIP());  // every address leads here, so phones open the page by themselves
  server.on("/networks", [] { server.send(200, "application/json", networks); });
  server.on("/save", HTTP_POST, [] {
    String ssid = server.arg("ssid"), pass = server.arg("password");
    if (ssid.isEmpty() || ssid.length() > 32) return server.send(400, "text/plain", "Wi-Fi name missing or too long");
    if (pass.length() && (pass.length() < 8 || pass.length() > 63))
      return server.send(400, "text/plain", "a Wi-Fi password has 8 to 63 characters");
    deviceStore.putString("ssid", ssid);
    deviceStore.putString("wifipass", pass);
    answerThenRestart("saved");
  });
  server.onNotFound([] { server.send_P(200, "text/html", SETUP_PAGE); });
  server.begin();
}

static void forgetDevice() {  // Wi-Fi, name and password; picture settings stay
  deviceStore.clear();
  Serial.println("Wi-Fi, name and password erased, restarting");
  delay(300);
  ESP.restart();
}

// ---------------------------------------------------------------- start and loop

void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(true);  // also show the camera driver's own warnings
  delay(1500);
  pinMode(BOOT_BUTTON, INPUT_PULLUP);
  Serial.println("ESP32-S3 CAM app " APP_VERSION);

  pictureStore.begin("camera");
  deviceStore.begin("device");
  deviceName = deviceStore.getString("name", "esp32cam");
  password = deviceStore.getString("password");

  esp_err_t err = startCamera();
  cameraOk = err == ESP_OK;
  Serial.printf("Camera: %s (0x%x)\n", cameraOk ? "ready" : "FAILED", err);
  loadPictureSettings();

  WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t info) { lastReason = info.wifi_sta_disconnected.reason; },
               ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  if (!joinWifi()) return startSetup();

  MDNS.begin(deviceName.c_str());
  MDNS.addService("http", "tcp", 80);
  static const char *wanted[] = {"Origin"};
  server.collectHeaders(wanted, 1);
  on("/", HTTP_GET, [] { server.send_P(200, "text/html", PAGE); });
  on("/stream", HTTP_GET, handleStream);
  on("/photo", HTTP_GET, handlePhoto);
  on("/status", HTTP_GET, handleStatus);
  on("/set", HTTP_POST, handleSet);  // POST, so opening a link can never change anything
  on("/device", HTTP_POST, handleDevice);
  on("/defaults", HTTP_POST, [] { pictureStore.clear(); answerThenRestart("defaults restored, restarting"); });
  on("/restart", HTTP_POST, [] { answerThenRestart("restarting"); });
  on("/restart-camera", HTTP_POST, [] { restartCamera(); server.send(cameraOk ? 200 : 500, "text/plain", cameraOk ? "ok" : "failed"); });
  on("/forget", HTTP_POST, [] { server.send(200, "text/plain", "erased, restarting"); delay(500); forgetDevice(); });
  server.on("/update", HTTP_POST, handleUpdateResult, handleUpdateData);
  server.begin();
}

void loop() {
  static uint32_t pressed, last;
  if (digitalRead(BOOT_BUTTON)) pressed = 0;
  else if (!pressed) pressed = millis() | 1;
  else if (millis() - pressed > 5000) forgetDevice();

  server.handle();
  if (setupMode) {
    dns.processNextRequest();
    // After a power cut the camera can be up before the router. Try again if nobody is using the setup page.
    if (millis() > 180000 && WiFi.softAPgetStationNum() == 0) ESP.restart();
  } else if (viewerCount()) {
    sendFrame();
    maybeRaiseClock();
  }

  if (millis() - last >= 10000) {  // repeat the address so you never miss it
    last = millis();
    if (!cameraOk) Serial.println("Camera FAILED, check pins and ribbon");
    if (setupMode) Serial.printf("Setup: join Wi-Fi \"%s\", then open http://%s/\n", SETUP_WIFI, WiFi.softAPIP().toString().c_str());
    else if (WiFi.status() == WL_CONNECTED)
      Serial.printf("Open http://%s/ or http://%s.local/\n", WiFi.localIP().toString().c_str(), deviceName.c_str());
    else explainWifiFailure();  // the Wi-Fi library keeps trying by itself
  }
  delay(1);
}
