#include "audio.h"

#include <ESP_I2S.h>
#include <LittleFS.h>

#include "config.h"
#include "voice_gate.h"

namespace {

constexpr size_t FRAME_SAMPLES = SAMPLE_RATE / 50;  
constexpr uint32_t FRAME_MS = 20;
constexpr size_t MAX_BYTES = SAMPLE_RATE / 1000 * MAX_RECORD_MS;  

constexpr size_t PRE_ROLL_BYTES = SAMPLE_RATE / 1000 * 300;
constexpr size_t WAV_HEADER_BYTES = 44;

uint8_t* recording = nullptr;

int16_t clamp16(int32_t value) { return static_cast<int16_t>(constrain(value, -32768, 32767)); }

bool readMicFrame(I2SClass& mic, int16_t* out) {
  static int32_t raw[FRAME_SAMPLES];
  if (mic.readBytes(reinterpret_cast<char*>(raw), sizeof(raw)) != sizeof(raw)) return false;
  
  for (size_t i = 0; i < FRAME_SAMPLES; i++) out[i] = clamp16(raw[i] >> MIC_SHIFT);
  return true;
}

class Speaker {
 public:
  Speaker() {
    i2s_.setPins(PIN_AMP_BCLK, PIN_AMP_LRC, PIN_AMP_DIN);
    ok_ = i2s_.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
    if (!ok_) Serial.println("[LOA] Khong mo duoc I2S.");
  }

  ~Speaker() {
    if (!ok_) return;
    
    const int16_t silence[128] = {};
    for (int i = 0; i < 25; i++) write(silence, 128);
    i2s_.end();
  }

  
  void write(const int16_t* samples, size_t count) {
    int16_t stereo[256];
    while (ok_ && count > 0) {
      const size_t n = min(count, static_cast<size_t>(128));
      for (size_t i = 0; i < n; i++) stereo[2 * i] = stereo[2 * i + 1] = samples[i];
      i2s_.write(reinterpret_cast<const uint8_t*>(stereo), n * 4);
      samples += n;
      count -= n;
    }
  }

 private:
  I2SClass i2s_;
  bool ok_ = false;
};

void playTone(Speaker& speaker, float hz, uint32_t ms) {
  int16_t samples[128];
  const uint32_t total = SAMPLE_RATE * ms / 1000;
  for (uint32_t done = 0; done < total;) {
    const uint32_t n = min(total - done, static_cast<uint32_t>(128));
    for (uint32_t i = 0; i < n; i++) {
      samples[i] = static_cast<int16_t>(9000 * sinf(2 * PI * hz * (done + i) / SAMPLE_RATE));
    }
    speaker.write(samples, n);
    done += n;
  }
}

}  

bool audioBegin() {
  recording = static_cast<uint8_t*>(malloc(MAX_BYTES));
  if (recording == nullptr) Serial.println("[MIC] Khong du bo nho de thu am.");
  return recording != nullptr;
}

uint8_t* recordingData() { return recording; }

size_t recordQuestion() {
  I2SClass mic;
  mic.setPins(PIN_MIC_SCK, PIN_MIC_WS, -1, PIN_MIC_SD);
  if (!mic.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO,
                 I2S_STD_SLOT_LEFT)) {
    Serial.println("[MIC] Khong mo duoc I2S.");
    return 0;
  }

  int16_t frame[FRAME_SAMPLES];
  for (int i = 0; i < 10; i++) readMicFrame(mic, frame);  

  VoiceGate gate(NOISE_GATE_RMS, WAIT_SPEECH_MS, END_SILENCE_MS);
  VoiceGate::State state = VoiceGate::State::Waiting;
  size_t length = 0;
  float background = 0;
  bool ok = true;

  while (length + FRAME_SAMPLES <= MAX_BYTES) {
    if (!readMicFrame(mic, frame)) {
      Serial.println("[MIC] Khong doc duoc du lieu.");
      ok = false;
      break;
    }
    if (state == VoiceGate::State::Waiting && length + FRAME_SAMPLES > PRE_ROLL_BYTES) {
      memmove(recording, recording + FRAME_SAMPLES, length - FRAME_SAMPLES);
      length -= FRAME_SAMPLES;
    }
    for (size_t i = 0; i < FRAME_SAMPLES; i++) recording[length++] = mulawEncode(frame[i]);

    const float rms = frameRms(frame, FRAME_SAMPLES);
    if (state == VoiceGate::State::Waiting) {
      background = background == 0 ? rms : 0.9f * background + 0.1f * rms;
    }
    state = gate.update(rms, FRAME_MS);
    if (state == VoiceGate::State::Finished || state == VoiceGate::State::NoSpeech) break;
  }
  mic.end();

  const bool heard =
      ok && (state == VoiceGate::State::Speaking || state == VoiceGate::State::Finished);
  Serial.printf("[MIC] on nen=%.0f, nguong=%.0f, thu duoc %u ms\n", background, gate.threshold(),
                heard ? static_cast<unsigned>(length / (SAMPLE_RATE / 1000)) : 0);
  return heard ? length : 0;
}

void playBeep() {
  Speaker speaker;
  playTone(speaker, 1000, 180);
}

void playErrorTone() {
  Speaker speaker;
  playTone(speaker, 500, 250);
  playTone(speaker, 350, 400);
}

bool playWav(Stream& source, size_t length) {
  uint8_t header[WAV_HEADER_BYTES];
  if (length <= WAV_HEADER_BYTES || source.readBytes(header, sizeof(header)) != sizeof(header) ||
      memcmp(header, "RIFF", 4) != 0 || memcmp(header + 36, "data", 4) != 0) {
    Serial.println("[LOA] Du lieu khong phai WAV dung dinh dang.");
    return false;
  }

  Speaker speaker;
  int16_t samples[512];
  size_t remaining = (length - WAV_HEADER_BYTES) & ~static_cast<size_t>(1);
  while (remaining > 0) {
    const size_t want = min(remaining, sizeof(samples));
    const size_t got = source.readBytes(reinterpret_cast<uint8_t*>(samples), want);
    if (got != want) {
      Serial.println("[LOA] Am thanh bi dut giua chung.");
      return false;
    }
    for (size_t i = 0; i < got / 2; i++) {
      samples[i] = clamp16(static_cast<int32_t>(samples[i] * SPEAKER_VOLUME));
    }
    speaker.write(samples, got / 2);
    remaining -= got;
  }
  return true;
}

bool playFile(const char* path) {
  if (!LittleFS.exists(path)) return false;
  File file = LittleFS.open(path, "r");
  return file && playWav(file, file.size());
}
