
#pragma once

#include <math.h>
#include <stddef.h>
#include <stdint.h>



inline uint8_t mulawEncode(int16_t sample) {
  constexpr int BIAS = 0x84;
  constexpr int CLIP = 32635;
  int value = sample;
  const int sign = value < 0 ? 0x80 : 0;
  if (value < 0) value = -value;
  if (value > CLIP) value = CLIP;
  value += BIAS;
  int exponent = 7;
  for (int mask = 0x4000; exponent > 0 && !(value & mask); mask >>= 1) exponent--;
  const int mantissa = (value >> (exponent + 3)) & 0x0F;
  return static_cast<uint8_t>(~(sign | (exponent << 4) | mantissa));
}


inline float frameRms(const int16_t* samples, size_t count) {
  if (count == 0) return 0;
  double sum = 0, squares = 0;
  for (size_t i = 0; i < count; i++) {
    sum += samples[i];
    squares += static_cast<double>(samples[i]) * samples[i];
  }
  const double mean = sum / count;
  const double variance = squares / count - mean * mean;
  return variance > 0 ? static_cast<float>(sqrt(variance)) : 0;
}


class VoiceGate {
 public:
  enum class State { Waiting, Speaking, Finished, NoSpeech };

  VoiceGate(float threshold, uint32_t waitMs, uint32_t endSilenceMs)
      : minThreshold_(threshold), waitMs_(waitMs), endSilenceMs_(endSilenceMs) {}

  // Nguong tu tang theo tieng on nen, de may van biet khi nao nguoi dung noi xong o noi on.
  float threshold() const {
    const float adaptive = floor_ * 2.5f;
    const float highest = minThreshold_ * 8;
    if (adaptive < minThreshold_) return minThreshold_;
    return adaptive > highest ? highest : adaptive;
  }

  State update(float rms, uint32_t frameMs) {
    // Muc on nen: giam ngay khi yen hon, chi tang rat cham khi on hon.
    floor_ = (floor_ < 0 || rms < floor_) ? rms : floor_ * 1.002f;
    const bool loud = rms > threshold();
    loudMs_ = loud ? loudMs_ + frameMs : 0;
    const bool voice = loudMs_ >= 60;  // Tieng dong ngan hon 60 ms khong tinh la giong noi.
    if (state_ == State::Waiting) {
      elapsedMs_ += frameMs;
      if (voice) {
        state_ = State::Speaking;
      } else if (elapsedMs_ >= waitMs_) {
        state_ = State::NoSpeech;
      }
    } else if (state_ == State::Speaking) {
      quietMs_ = voice ? 0 : quietMs_ + frameMs;
      if (quietMs_ >= endSilenceMs_) state_ = State::Finished;
    }
    return state_;
  }

 private:
  const float minThreshold_;
  const uint32_t waitMs_;
  const uint32_t endSilenceMs_;
  float floor_ = -1;
  State state_ = State::Waiting;
  uint32_t elapsedMs_ = 0;
  uint32_t loudMs_ = 0;
  uint32_t quietMs_ = 0;
};
