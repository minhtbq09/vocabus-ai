
#pragma once

#include <Adafruit_GFX.h>

enum class Face { Sleeping, Listening, Thinking, Happy, Sad };



void drawFace(Adafruit_GFX& gfx, Face face, uint32_t frame, const char* caption);
