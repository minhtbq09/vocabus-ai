




#include <Arduino.h>
#include <LittleFS.h>
#include <driver/rtc_io.h>
#include <esp_sleep.h>

#include "audio.h"
#include "cloud.h"
#include "config.h"
#include "face.h"

namespace {

const gpio_num_t BUTTON = static_cast<gpio_num_t>(PIN_BUTTON);


void playLocalPrompt(const char* path) {
  if (!playFile(path)) playErrorTone();
}

void goOffline() {
  faceShow(Face::Sad);
  playLocalPrompt("/offline.wav");
}

void showReply(const String& routes) {
  String caption = routes;
  caption.replace(",", " ");
  faceShow(Face::Happy, caption.c_str());
}

void handleQuestion() {
  if (!audioBegin()) {
    faceShow(Face::Sad);
    playErrorTone();
    return;
  }
  if (!wifiConnect() || !serverReachable()) {
    goOffline();
    return;
  }

  for (int attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    faceShow(Face::Listening);
    playBeep();
    const size_t length = recordQuestion();
    if (length == 0) {
      faceShow(Face::Happy);
      playLocalPrompt("/not_understood.wav");
      continue;
    }

    faceShow(Face::Thinking);
    switch (askServer(recordingData(), length, showReply)) {
      case Answer::Played:
        return;
      case Answer::NotUnderstood:
        continue;
      case Answer::Failed:
        goOffline();
        return;
    }
  }
}

[[noreturn]] void deepSleep() {
  wifiOff();
  faceSleep();
  
  while (digitalRead(PIN_BUTTON) == LOW) delay(20);
  delay(50);
  rtc_gpio_pullup_en(BUTTON);
  rtc_gpio_pulldown_dis(BUTTON);
  esp_sleep_enable_ext0_wakeup(BUTTON, 0);
  Serial.println("[MAY] Ngu sau. Nhan nut de danh thuc.");
  Serial.flush();
  esp_deep_sleep_start();
}

}  

void setup() {
  Serial.begin(115200);
  rtc_gpio_deinit(BUTTON);  
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  if (!LittleFS.begin(true)) Serial.println("[MAY] Khong mo duoc bo nho tep.");
  faceBegin();

  
  if (esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT0) handleQuestion();
  deepSleep();
}

void loop() {}
