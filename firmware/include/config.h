
#pragma once

#include <stdint.h>




constexpr int PIN_MIC_SCK = 16;
constexpr int PIN_MIC_WS = 15;
constexpr int PIN_MIC_SD = 17;


constexpr int PIN_AMP_BCLK = 6;
constexpr int PIN_AMP_LRC = 5;
constexpr int PIN_AMP_DIN = 7;






constexpr int PIN_OLED_SCL = 9;
constexpr int PIN_OLED_SDA = 46;
constexpr uint8_t OLED_ADDRESS = 0x3C;



constexpr int PIN_BUTTON = 4;



constexpr uint32_t SAMPLE_RATE = 16000;
constexpr uint32_t MAX_RECORD_MS = 8000;   
constexpr uint32_t WAIT_SPEECH_MS = 6000;  
constexpr uint32_t END_SILENCE_MS = 1300;  



constexpr float NOISE_GATE_RMS = 500.0f;

constexpr int MIC_SHIFT = 14;         
constexpr float SPEAKER_VOLUME = 1.0f;  



constexpr uint32_t WIFI_TIMEOUT_MS = 10000;
constexpr uint32_t HEALTH_TIMEOUT_MS = 3000;
constexpr uint32_t ANSWER_TIMEOUT_MS = 20000;



constexpr int MAX_RETRIES = 1;            
constexpr bool KEEP_SLEEP_FACE = true;    
