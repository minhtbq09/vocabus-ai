
#pragma once

#include <Arduino.h>

enum class Answer { Played, NotUnderstood, Failed };

bool wifiConnect();

bool serverReachable();

Answer askServer(uint8_t* audio, size_t length, void (*onReply)(const String& routes));
void wifiOff();
