
#pragma once

#include <Arduino.h>


bool audioBegin();


size_t recordQuestion();
uint8_t* recordingData();

void playBeep();
void playErrorTone();



bool playWav(Stream& source, size_t length);

bool playFile(const char* path);
