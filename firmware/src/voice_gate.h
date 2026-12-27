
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
      : threshold_(threshold), waitMs_(waitMs), endSilenceMs_(endSilenceMs) {}

  State update(float rms, uint32_t frameMs) {
    const bool loud = rms > threshold_;
    if (state_ == State::Waiting) {
      elapsedMs_ += frameMs;
      loudMs_ = loud ? loudMs_ + frameMs : 0;
      
      if (loudMs_ >= 60) {
        state_ = State::Speaking;
      } else if (elapsedMs_ >= waitMs_) {
        state_ = State::NoSpeech;
      }
    } else if (state_ == State::Speaking) {
      quietMs_ = loud ? 0 : quietMs_ + frameMs;
      if (quietMs_ >= endSilenceMs_) state_ = State::Finished;
    }
    return state_;
  }

 private:
  const float threshold_;
  const uint32_t waitMs_;
  const uint32_t endSilenceMs_;
  State state_ = State::Waiting;
  uint32_t elapsedMs_ = 0;
  uint32_t loudMs_ = 0;
  uint32_t quietMs_ = 0;
};
