#include "face_draw.h"

#include <math.h>
#include <string.h>

namespace {

constexpr uint16_t ON = 1;
constexpr int LEFT_EYE = 40;
constexpr int RIGHT_EYE = 88;
constexpr int EYE_Y = 24;


void arc(Adafruit_GFX& gfx, int cx, int cy, int radius, int fromDeg, int toDeg) {
  for (int deg = fromDeg; deg <= toDeg; deg += 3) {
    const float a = deg * static_cast<float>(M_PI) / 180.0f;
    gfx.fillCircle(lroundf(cx + radius * cosf(a)), lroundf(cy + radius * sinf(a)), 1, ON);
  }
}

void openEye(Adafruit_GFX& gfx, int x, int halfHeight) {
  gfx.fillRoundRect(x - 11, EYE_Y - halfHeight, 22, halfHeight * 2, min(halfHeight, 10), ON);
}

void closedEye(Adafruit_GFX& gfx, int x) { arc(gfx, x, EYE_Y - 4, 11, 20, 160); }

void soundWaves(Adafruit_GFX& gfx, uint32_t frame) {
  const int waves = 1 + (frame / 3) % 3;
  for (int i = 0; i < waves; i++) {
    arc(gfx, 104, EYE_Y, 7 + i * 6, -40, 40);
    arc(gfx, 24, EYE_Y, 7 + i * 6, 140, 220);
  }
}

}  

void drawFace(Adafruit_GFX& gfx, Face face, uint32_t frame, const char* caption) {
  gfx.fillScreen(0);
  switch (face) {
    case Face::Sleeping:
      closedEye(gfx, LEFT_EYE);
      closedEye(gfx, RIGHT_EYE);
      gfx.fillRoundRect(57, 46, 14, 3, 1, ON);
      break;

    case Face::Listening:
      openEye(gfx, LEFT_EYE + 6, 16);
      openEye(gfx, RIGHT_EYE - 6, 16);
      soundWaves(gfx, frame);
      gfx.drawCircle(64, 53, 4, ON);
      break;

    case Face::Thinking:
      
      if (frame % 8 < 6) {
        openEye(gfx, LEFT_EYE, 12);
        openEye(gfx, RIGHT_EYE, 12);
      } else {
        openEye(gfx, LEFT_EYE, 2);
        openEye(gfx, RIGHT_EYE, 2);
      }
      for (int i = 0; i < 3; i++) {
        gfx.fillCircle(52 + i * 12, 52, (frame / 2) % 3 == static_cast<uint32_t>(i) ? 4 : 2, ON);
      }
      break;

    case Face::Happy: {
      const bool hasCaption = caption != nullptr && caption[0] != '\0';
      const int eyeY = hasCaption ? 16 : 26;
      arc(gfx, LEFT_EYE, eyeY, 10, 200, 340);
      arc(gfx, RIGHT_EYE, eyeY, 10, 200, 340);
      
      const int mouthY = hasCaption ? 18 : 32;
      arc(gfx, 64, mouthY, 14, 20, 160);
      if (frame % 4 < 2) arc(gfx, 64, mouthY - 2, 11, 20, 160);
      if (hasCaption) {
        const int size = strlen(caption) <= 7 ? 3 : 2;
        const int width = static_cast<int>(strlen(caption)) * 6 * size;
        gfx.setTextSize(size);
        gfx.setTextColor(ON);
        gfx.setTextWrap(false);
        gfx.setCursor(max(0, (128 - width) / 2), 41);
        gfx.print(caption);
      }
      break;
    }

    case Face::Sad:
      openEye(gfx, LEFT_EYE, 8);
      openEye(gfx, RIGHT_EYE, 8);
      arc(gfx, 64, 62, 14, 210, 330);
      break;
  }
}
