#include "cloud.h"

#include <HTTPClient.h>
#include <NetworkClientSecure.h>
#include <WiFi.h>

#include "audio.h"
#include "config.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "Chua co include/secrets.h. Hay sao chep secrets.example.h thanh secrets.h roi dien WiFi."
#endif


extern const uint8_t caBundleStart[] asm("_binary_x509_crt_bundle_start");
extern const uint8_t caBundleEnd[] asm("_binary_x509_crt_bundle_end");

namespace {

NetworkClient plainClient;
NetworkClientSecure secureClient;

void openUrl(HTTPClient& http, const char* path, uint32_t timeoutMs) {
  String url = SERVER_URL;
  while (url.endsWith("/")) url.remove(url.length() - 1);
  url += path;
  http.setConnectTimeout(HEALTH_TIMEOUT_MS);
  http.setTimeout(timeoutMs);
  
  http.setReuse(false);
  if (url.startsWith("https://")) {
    secureClient.setCACertBundle(caBundleStart, caBundleEnd - caBundleStart);
    http.begin(secureClient, url);
  } else {
    http.begin(plainClient, url);
  }
}

}  

bool wifiConnect() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  const uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - start > WIFI_TIMEOUT_MS) {
      Serial.println("[MANG] Khong ket noi duoc WiFi.");
      return false;
    }
    delay(50);
  }
  Serial.printf("[MANG] WiFi OK sau %lu ms\n", static_cast<unsigned long>(millis() - start));
  return true;
}

bool serverReachable() {
  HTTPClient http;
  openUrl(http, "/health", HEALTH_TIMEOUT_MS);
  const int code = http.GET();
  http.end();
  if (code != 200) Serial.printf("[MANG] May chu khong tra loi (ma %d)\n", code);
  return code == 200;
}

Answer askServer(uint8_t* audio, size_t length, void (*onReply)(const String& routes)) {
  HTTPClient http;
  openUrl(http, "/ask", ANSWER_TIMEOUT_MS);
  http.addHeader("Content-Type", "audio/x-mulaw");
  http.addHeader("X-Device-Token", DEVICE_TOKEN);
  const char* wanted[] = {"X-Status", "X-Routes"};
  http.collectHeaders(wanted, 2);

  const uint32_t start = millis();
  const int code = http.POST(audio, length);
  const int size = http.getSize();
  Serial.printf("[MANG] /ask ma=%d sau %lu ms\n", code,
                static_cast<unsigned long>(millis() - start));
  if (code != 200 || size <= 0) {
    http.end();
    return Answer::Failed;
  }

  const bool understood = http.header("X-Status") != "not_understood";
  onReply(http.header("X-Routes"));
  const bool played = playWav(*http.getStreamPtr(), size);
  http.end();
  if (!played) return Answer::Failed;
  return understood ? Answer::Played : Answer::NotUnderstood;
}

void wifiOff() {
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}
