#include "face.h"

#include <Adafruit_SSD1306.h>
#include <Arduino.h>
#include <Wire.h>

#include "config.h"

namespace {

Adafruit_SSD1306 display(128, 64, &Wire, -1, 400000);
SemaphoreHandle_t mutex = nullptr;
Face currentFace = Face::Thinking;
char currentCaption[24] = "";
bool ready = false;
bool stopped = false;

void faceTask(void*) {
  for (uint32_t frame = 0;; frame++) {
    xSemaphoreTake(mutex, portMAX_DELAY);
    if (!stopped) {
      drawFace(display, currentFace, frame, currentCaption);
      display.display();
    }
    xSemaphoreGive(mutex);
    vTaskDelay(pdMS_TO_TICKS(120));
  }
}

}  

bool faceBegin() {
  Wire.begin(PIN_OLED_SDA, PIN_OLED_SCL);
  
  Wire.beginTransmission(OLED_ADDRESS);
  if (Wire.endTransmission() != 0 || !display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    Serial.println("[OLED] Khong tim thay man hinh. Kiem tra day SDA/SCL.");
    return false;
  }
  mutex = xSemaphoreCreateMutex();
  ready = true;
  xTaskCreatePinnedToCore(faceTask, "face", 4096, nullptr, 1, nullptr, 0);
  return true;
}

void faceShow(Face face, const char* caption) {
  if (!ready) return;
  xSemaphoreTake(mutex, portMAX_DELAY);
  currentFace = face;
  strlcpy(currentCaption, caption, sizeof(currentCaption));
  xSemaphoreGive(mutex);
}

void faceSleep() {
  if (!ready) return;
  xSemaphoreTake(mutex, portMAX_DELAY);
  stopped = true;
  if (KEEP_SLEEP_FACE) {
    drawFace(display, Face::Sleeping, 0, "");
    display.display();
    display.dim(true);
  } else {
    display.ssd1306_command(SSD1306_DISPLAYOFF);
  }
  xSemaphoreGive(mutex);
}
