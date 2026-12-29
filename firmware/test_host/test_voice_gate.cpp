

#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

#include "../src/voice_gate.h"

using State = VoiceGate::State;

static int mulawDecode(uint8_t byte) {
  byte = ~byte;
  const int value = (((byte & 0x0F) << 3) + 0x84) << ((byte >> 4) & 7);
  return (byte & 0x80) ? 0x84 - value : value - 0x84;
}

static State feed(VoiceGate& gate, float rms, int ms) {
  State state = State::Waiting;
  for (int t = 0; t < ms; t += 20) state = gate.update(rms, 20);
  return state;
}

int main() {
  
  for (int s = -32768; s <= 32767; s++) {
    assert(abs(mulawDecode(mulawEncode(static_cast<int16_t>(s))) - s) <= 8 + abs(s) / 16);
  }
  assert(mulawEncode(0) == 0xFF);

  const int16_t flat[4] = {900, 900, 900, 900};
  const int16_t square[4] = {1000, -1000, 1000, -1000};
  assert(frameRms(flat, 4) == 0);  
  assert(fabsf(frameRms(square, 4) - 1000) < 0.01f);

  {
    VoiceGate gate(500, 6000, 1300);
    assert(feed(gate, 100, 5980) == State::Waiting);
    assert(feed(gate, 100, 20) == State::NoSpeech);
  }
  {
    VoiceGate gate(500, 6000, 1300);
    assert(feed(gate, 2000, 40) == State::Waiting);  
    assert(feed(gate, 100, 200) == State::Waiting);
    assert(feed(gate, 2000, 60) == State::Speaking);
    assert(feed(gate, 100, 1200) == State::Speaking);  
    assert(feed(gate, 2000, 500) == State::Speaking);
    assert(feed(gate, 100, 1300) == State::Finished);
  }
  {
    // Noi on: tieng nen 700 da vuot nguong 500, nhung may van phai biet khi nao noi xong.
    VoiceGate gate(500, 6000, 1300);
    assert(feed(gate, 700, 1000) == State::Waiting);
    assert(feed(gate, 4000, 1500) == State::Speaking);
    assert(feed(gate, 700, 600) == State::Speaking);
    assert(feed(gate, 4000, 40) == State::Speaking);  // Tieng dong ngan, khong phai giong noi.
    assert(feed(gate, 700, 660) == State::Finished);
  }
  puts("OK");
}
