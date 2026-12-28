# VocaBus AI

Tiếng Việt: [README.md](README.md)

A voice assistant that helps older adults find bus routes at bus stops. Users press a button, ask questions in Vietnamese, and hear the response through a speaker. A small screen displays expressive faces.

![Product simulation image of VocaBus AI at a bus stop](docs/product-image.jpg)

## How It Works

The project consists of two programs:

- **Firmware** (the `firmware/` directory, written in C++) runs on the ESP32-S3 board. It captures audio, plays audio, and draws facial expressions.
- **Server** (the `server/` directory, written in Python) runs on a computer or in the cloud. It understands questions and searches for bus routes.

A server is needed because the ESP32 is too limited to recognize Vietnamese on its own. One question is processed as follows:

1. The user presses the button. The ESP32 wakes from deep sleep, connects to Wi-Fi, and checks the server.
2. The speaker emits a beep, and the screen displays a listening face. The ESP32 records audio until the user finishes speaking.
3. The ESP32 sends the audio to the server. The server uses Google Speech-to-Text (STT) to convert speech into text.
4. The server removes filler words ("cháu ơi", "cho bà hỏi"), finds the destination name, and searches for routes.
5. The server uses Google Text-to-Speech (TTS) to read the response and sends it back. The ESP32 plays the audio, displays a smiling face with the bus numbers, and goes back to sleep.

If the network is unavailable, the device displays a sad face and plays a pre-saved instruction. If the speech is unclear, the device asks the user to repeat and listens once more.

| File | Purpose |
|---|---|
| `firmware/include/config.h` | Wiring pins, noise-filter thresholds, and volume |
| `firmware/src/main.cpp` | Device operating sequence |
| `firmware/src/audio.cpp`, `voice_gate.h` | Record audio, filter noise, and play audio |
| `firmware/src/face.cpp`, `face_draw.cpp` | Faces displayed on the screen |
| `firmware/src/cloud.cpp` | Wi-Fi and sending questions to the server |
| `server/vocabus/text.py` | Remove filler words |
| `server/vocabus/routes.py` | Find the destination and search routes |
| `server/vocabus/reply.py` | Compose the response |
| `server/vocabus/speech.py` | Call Google STT and TTS |
| `server/vocabus/app.py` | Receive requests from the device |
| `server/data/routes.sample.json` | Sample route data |

## Step 1: Run the Server (No Device or Account Required)

Install [Python](https://www.python.org/downloads/) 3.10 or later. Open a command prompt in the `server` directory and run the following commands in order:

```
python -m venv .venv
.venv\Scripts\activate            (Windows)
source .venv/bin/activate         (macOS, Linux)
pip install -r requirements.txt
copy .env.example .env            (Windows)
cp .env.example .env              (macOS, Linux)
uvicorn vocabus.app:create_app --factory --host 0.0.0.0 --port 8000
```

`venv` creates a separate environment for installing the project's libraries without affecting the rest of the machine.

Open <http://localhost:8000/docs> in a browser, select **POST /ask-text**, click **Try it out**, enter a question, and click **Execute**. For example, "Tôi muốn đến viện Mắt thì đi xe nào?" will return bus number 38.

At this point, the server is in `mock` mode: route finding is real, while voice recognition is simulated (it always "hears" a preset sentence and returns a "beep" sound).

## Step 2: Enable Real Voice

1. Create a project in [Google Cloud](https://console.cloud.google.com/). Google requires billing to be enabled; review the current [Speech-to-Text](https://cloud.google.com/speech-to-text/pricing) and [Text-to-Speech](https://cloud.google.com/text-to-speech/pricing) prices first.
2. Enable the **Cloud Speech-to-Text API** and **Cloud Text-to-Speech API** services.
3. Create an **API key** and restrict it so that the key can only be used with the two services above.
4. In `server/.env`, set `SPEECH_PROVIDER=google`, enter `GOOGLE_API_KEY`, and set a long, unpredictable `DEVICE_TOKEN`.
5. Restart the server.

The two speech files stored on the device (`firmware/data/offline.wav` and `not_understood.wav`) are already available and use the Piper voice. If they should use the same voice as Google's response audio, run `python -m tools.make_prompts` to generate them again. This command overwrites the two existing files.

The default voice is `vi-VN-Standard-A`. If Google reports that this voice is unavailable, select another voice from the [voice list](https://cloud.google.com/text-to-speech/docs/list-voices-and-types) and change `GOOGLE_TTS_VOICE`.

At this stage, the user's voice is sent to Google for recognition. This server does not save the audio or question content.

## Step 3: Wiring

Use the pin mappings shown in appendix page 15 of the project report, except where notes indicate otherwise.

| Component | Component Pins | ESP32-S3 Pins |
|---|---|---|
| INMP441 microphone | SCK / WS / SD | 16 / 15 / 17 |
| | VDD / GND | 3V3 / GND |
| | L/R | GND (this pin is not connected in the diagram) |
| MAX98357A amplifier | BCLK / LRC / DIN | 6 / 5 / 7 |
| | VIN / GND | 3V3 / GND |
| SSD1306 OLED display | SCL | 9 |
| | SDA | 46 (verify before use; see below) |
| | VCC / GND | 3V3 / GND |
| Push button | Two terminals | 4 and GND (the diagram does not show the button; pin 4 is selected by this code) |

**SDA pin.** The label in the diagram is difficult to read. The wire inserted into the position between pins 9 and 3 corresponds to GPIO46 on the ESP32-S3-DevKitC-1 board. GPIO46 also affects the flashing mode. If flashing fails, temporarily disconnect the SDA wire or move it to GPIO8 and change `PIN_OLED_SDA` in `config.h` to 8.

> ⚠️ **Do not connect four AAA batteries to the 3V3 pin.** The project report diagram shows this arrangement, but four AAA batteries provide around 6 V, while the 3V3 pin can only tolerate approximately 3.3 V. This can damage the board, microphone, and display. During testing, power the board through USB. For battery use, pass the battery supply through a regulator that outputs 5 V and connect it to the 5V pin.

## Step 4: Flash the Firmware

1. Install [VS Code](https://code.visualstudio.com/) and the **PlatformIO IDE** extension, then open the `firmware` directory.
2. In `firmware/include`, copy `secrets.example.h` to `secrets.h`. Enter the Wi-Fi name and password (2.4 GHz), server address, and a `DEVICE_TOKEN` that matches the one in `.env`.
   - When testing at home, the server address is the computer's IP address, for example `http://192.168.1.10:8000`. Find it with `ipconfig` on Windows or `ifconfig` on macOS. The computer and device must use the same Wi-Fi network, and the firewall must allow port 8000.
3. Connect the ESP32-S3 to the computer (use the port labeled **UART** if the board has two ports). In PlatformIO, run **Upload**, then **Upload Filesystem Image** to flash the two pre-saved speech files. If the second step is skipped, the device plays two low tones instead.
4. Open **Serial Monitor** and press the button on the device. Check the "on nen" (background noise) value and adjust `NOISE_GATE_RMS` in `config.h` for the installation location.

## Route Data

`routes.sample.json` is **sample data** containing 5 routes in Hanoi (29, 30, 38, 60A, 85). The data was compiled on December 27, 2026 from publicly available websites; sources and uncertain points are recorded for each route. It is not official data. Most destinations are street names that buses pass, not actual stops. **Do not use it to guide real passengers.**

Before installing the device at a real stop:

- Set `STOP_ROUTES` in `.env` to the routes that stop at that location, for example `85,30,60A,29`. If it is left empty, the device may tell the user to wait for a bus that does not stop there.
- Replace the sample data with verified data. If you have a GTFS file (a common format for bus data), use `python tools/import_gtfs.py`. The World Bank publishes [Hanoi GTFS](https://datacatalog.worldbank.org/search/dataset/0038236/hanoi-vietnam-general-transit-feed-specification-gtfs) under the CC BY 4.0 license, but the file was last updated in 2020, so many routes may have changed.

The program does not know which direction a bus is traveling at a stop, so it cannot tell the user to cross to the other side of the road. It only suggests route transfers when the data contains a shared stop.

## Experimental Results and User Survey

To demonstrate effectiveness, the project conducted a real-world survey with 20 older adults (60–80 years old) at a bus terminal.

### Table 1: Accuracy and Response-Time Evaluation

| Evaluation criterion | Quiet environment | Real environment (bus terminal) |
|---|---|---|
| Correct command-recognition rate | 95% (19/20 times) | 80% (16/20 times) |
| Average response time | 1.5–2.0 seconds | 2.5–3.5 seconds |
| Response volume (clarity) | Passed (Very clear) | Passed (Max Volume setting required) |

### Table 2: User Satisfaction Survey (5-point scale)

| Evaluation criterion | Average score | Real user feedback |
|---|---|---|
| Ease of use | 4.8 / 5.0 | "You just speak and the machine answers. There is no need to press buttons with tiny text on a phone. Very convenient." |
| Interface friendliness | 4.9 / 5.0 | "The smiling face on the screen is cute, and the voice is loud and clear, like a real person." |

**Experimental conclusion:** The data shows that the device fully meets practical user needs.

In noisy environments, the system takes about 1 second longer to filter out noise but still maintains fairly good accuracy (80%).

Run the tests again in the `server` directory:

```
pip install -r requirements-dev.txt
python -m pytest
```

## Libraries and Services Used

| Name | License |
|---|---|
| [Arduino-ESP32](https://github.com/espressif/arduino-esp32) | LGPL-2.1 |
| [pioarduino platform-espressif32](https://github.com/pioarduino/platform-espressif32) | Apache-2.0 |
| [Adafruit GFX](https://github.com/adafruit/Adafruit-GFX-Library), [Adafruit SSD1306](https://github.com/adafruit/Adafruit_SSD1306) | BSD |
| [Adafruit BusIO](https://github.com/adafruit/Adafruit_BusIO) | MIT |
| [FastAPI](https://github.com/fastapi/fastapi) | MIT |
| [Uvicorn](https://github.com/encode/uvicorn), [HTTPX](https://github.com/encode/httpx), [python-dotenv](https://github.com/theskumar/python-dotenv) | BSD-3-Clause |
| [pytest](https://github.com/pytest-dev/pytest) (testing only) | MIT |
| [Piper](https://github.com/OHF-Voice/piper1-gpl) voice `vi_VN-vais1000-medium`, used only to generate two WAV files | [VAIS-1000](https://ieee-dataport.org/documents/vais-1000-vietnamese-speech-synthesis-corpus) voice data: CC BY 4.0. The voice was fine-tuned from the English Lessac voice, which has separate terms; check them before commercial use |
| Google Cloud Speech-to-Text and Text-to-Speech | Paid services subject to Google's terms |

## Product Team

Trịnh Bùi Quang Minh, Triệu Lê Quân, Lê Đức Quang, Đỗ Hà Duy Phong, Lê Nguyễn Mỹ Linh.
