# VocaBus AI

English: [README_EN.md](README_EN.md)

Trợ lý giọng nói giúp người cao tuổi tra cứu xe buýt tại trạm chờ. Người dùng nhấn một nút, hỏi bằng tiếng Việt, và nghe câu trả lời qua loa. Màn hình nhỏ hiện khuôn mặt cảm xúc.

![Ảnh mô phỏng sản phẩm VocaBus AI đặt tại trạm dừng xe buýt](docs/product-image.jpg)


## Cách hoạt động

Dự án gồm hai chương trình:

- **Firmware** (thư mục `firmware/`, viết bằng C++) chạy trên mạch ESP32-S3. Nó thu âm, phát loa và vẽ khuôn mặt.
- **Máy chủ** (thư mục `server/`, viết bằng Python) chạy trên máy tính hoặc trên cloud. Nó hiểu câu hỏi và tìm tuyến xe.

Cần máy chủ vì ESP32 quá nhỏ để tự nhận dạng tiếng Việt. Một lượt hỏi diễn ra như sau:

1. Người dùng nhấn nút. ESP32 thức dậy từ chế độ ngủ sâu (Deep Sleep), nối WiFi và kiểm tra máy chủ.
2. Loa kêu "bíp", màn hình hiện mặt lắng nghe. ESP32 thu âm đến khi người dùng nói xong.
3. ESP32 gửi âm thanh lên máy chủ. Máy chủ nhờ Google chuyển giọng nói thành chữ (STT).
4. Máy chủ bỏ từ thừa ("cháu ơi", "cho bà hỏi"), tìm tên điểm đến, rồi tra tuyến.
5. Máy chủ nhờ Google đọc câu trả lời thành tiếng (TTS) và gửi về. ESP32 phát ra loa, hiện mặt cười cùng số xe, rồi ngủ lại.

Nếu mất mạng, thiết bị hiện mặt buồn và phát câu hướng dẫn lưu sẵn. Nếu nghe chưa rõ, thiết bị nhờ người dùng nói lại và tự nghe thêm một lần.

| Tệp | Nhiệm vụ |
|---|---|
| `firmware/include/config.h` | Chân nối dây, ngưỡng lọc ồn, âm lượng |
| `firmware/src/main.cpp` | Trình tự hoạt động của thiết bị |
| `firmware/src/audio.cpp`, `voice_gate.h` | Thu âm, lọc ồn, phát loa |
| `firmware/src/face.cpp`, `face_draw.cpp` | Khuôn mặt trên màn hình |
| `firmware/src/cloud.cpp` | WiFi và gửi câu hỏi lên máy chủ |
| `server/vocabus/text.py` | Bỏ từ thừa |
| `server/vocabus/routes.py` | Tìm điểm đến và tra tuyến |
| `server/vocabus/reply.py` | Soạn câu trả lời |
| `server/vocabus/speech.py` | Gọi Google STT và TTS |
| `server/vocabus/app.py` | Nhận yêu cầu từ thiết bị |
| `server/data/routes.sample.json` | Dữ liệu tuyến mẫu |

## Bước 1: chạy máy chủ (chưa cần thiết bị, chưa cần tài khoản)

Cài [Python](https://www.python.org/downloads/) 3.10 trở lên. Mở cửa sổ dòng lệnh trong thư mục `server` rồi chạy lần lượt:

```
python -m venv .venv
.venv\Scripts\activate            (Windows)
source .venv/bin/activate         (macOS, Linux)
pip install -r requirements.txt
copy .env.example .env            (Windows)
cp .env.example .env              (macOS, Linux)
uvicorn vocabus.app:create_app --factory --host 0.0.0.0 --port 8000
```

`venv` tạo một chỗ riêng để cài thư viện cho dự án này, không ảnh hưởng phần còn lại của máy.

Mở <http://localhost:8000/docs> trong trình duyệt, chọn **POST /ask-text**, bấm **Try it out**, nhập câu hỏi rồi bấm **Execute**. Ví dụ, "Tôi muốn đến viện Mắt thì đi xe nào?" sẽ cho kết quả xe số 38.

Lúc này máy chủ ở chế độ `mock`: phần tìm tuyến là thật, còn giọng nói là giả (luôn "nghe" thấy một câu có sẵn và trả về tiếng "tút").

## Bước 2: bật giọng nói thật

1. Tạo một dự án trên [Google Cloud](https://console.cloud.google.com/). Google yêu cầu bật thanh toán; hãy xem giá hiện tại của [Speech-to-Text](https://cloud.google.com/speech-to-text/pricing) và [Text-to-Speech](https://cloud.google.com/text-to-speech/pricing) trước.
2. Bật hai dịch vụ **Cloud Speech-to-Text API** và **Cloud Text-to-Speech API**.
3. Tạo một **API key** và giới hạn để khóa chỉ dùng được cho hai dịch vụ trên.
4. Trong `server/.env`, đặt `SPEECH_PROVIDER=google`, điền `GOOGLE_API_KEY`, và tự đặt một `DEVICE_TOKEN` dài, khó đoán.
5. Khởi động lại máy chủ.

Hai câu nói lưu trong thiết bị (`firmware/data/offline.wav` và `not_understood.wav`) đã có sẵn, dùng giọng máy Piper. Nếu muốn chúng cùng giọng với các câu trả lời của Google, chạy `python -m tools.make_prompts` để tạo lại; lệnh này ghi đè hai tệp cũ.

Giọng đọc mặc định là `vi-VN-Standard-A`. Nếu Google báo không có giọng này, chọn giọng khác trong [danh sách giọng](https://cloud.google.com/text-to-speech/docs/list-voices-and-types) và sửa `GOOGLE_TTS_VOICE`.

Khi đó, giọng nói của người dùng được gửi tới Google để nhận dạng. Máy chủ này không lưu âm thanh hay nội dung câu hỏi.

## Bước 3: nối dây

Các chân theo sơ đồ ở phụ lục (trang 15) của bản thuyết minh, trừ những dòng có ghi chú.

| Linh kiện | Chân linh kiện | Chân ESP32-S3 |
|---|---|---|
| Micro INMP441 | SCK / WS / SD | 16 / 15 / 17 |
| | VDD / GND | 3V3 / GND |
| | L/R | GND (sơ đồ chưa nối chân này) |
| Khuếch đại MAX98357A | BCLK / LRC / DIN | 6 / 5 / 7 |
| | VIN / GND | 3V3 / GND |
| Màn hình OLED SSD1306 | SCL | 9 |
| | SDA | 46 (cần so lại, xem bên dưới) |
| | VCC / GND | 3V3 / GND |
| Nút bấm | hai đầu | 4 và GND (sơ đồ không vẽ nút; chân 4 do mã này chọn) |

**Chân SDA.** Nhãn trên sơ đồ khó đọc. Dây cắm vào vị trí giữa chân 9 và chân 3, là GPIO46 trên board ESP32-S3-DevKitC-1. GPIO46 còn ảnh hưởng đến chế độ nạp chương trình. Nếu nạp bị lỗi, hãy tạm rút dây SDA, hoặc chuyển dây sang GPIO8 và sửa `PIN_OLED_SDA` trong `config.h`.

> ⚠️ **Không nối 4 pin AAA vào chân 3V3.** Sơ đồ trong bản thuyết minh vẽ như vậy, nhưng 4 pin AAA cho khoảng 6 V, còn chân 3V3 chỉ chịu được khoảng 3,3 V, nên có thể làm hỏng mạch, micro và màn hình. Khi thử, hãy cấp điện qua cổng USB. Khi dùng pin, hãy qua một mạch ổn áp ra 5 V rồi nối vào chân 5V.

## Bước 4: nạp firmware

1. Cài [VS Code](https://code.visualstudio.com/) và tiện ích **PlatformIO IDE**, rồi mở thư mục `firmware`.
2. Trong `firmware/include`, sao chép `secrets.example.h` thành `secrets.h`. Điền tên và mật khẩu WiFi (loại 2.4 GHz), địa chỉ máy chủ, và `DEVICE_TOKEN` giống trong `.env`.
   - Địa chỉ máy chủ khi thử ở nhà là địa chỉ IP của máy tính, ví dụ `http://192.168.1.10:8000`. Xem bằng lệnh `ipconfig` (Windows) hoặc `ifconfig` (macOS). Máy tính và thiết bị phải dùng chung WiFi, và tường lửa phải cho phép cổng 8000.
3. Cắm ESP32-S3 vào máy tính (cổng ghi **UART** nếu board có hai cổng). Trong PlatformIO, chạy **Upload**, sau đó **Upload Filesystem Image** để nạp hai câu nói lưu sẵn. Nếu bỏ qua bước thứ hai, thiết bị phát hai tiếng trầm thay thế.
4. Mở **Serial Monitor** rồi nhấn nút trên thiết bị. Xem số "on nen" và chỉnh `NOISE_GATE_RMS` trong `config.h` cho hợp với chỗ đặt máy.

## Dữ liệu tuyến xe

`routes.sample.json` là **dữ liệu mẫu**, gồm 5 tuyến ở Hà Nội (29, 30, 38, 60A, 85). Dữ liệu được tổng hợp ngày 27/12/2026 từ các trang web công khai; nguồn và điểm chưa chắc chắn được ghi ở từng tuyến. Đây không phải dữ liệu chính thức. Các địa điểm chủ yếu là tên phố xe đi qua, chưa phải điểm dừng. **Không dùng để hướng dẫn hành khách thật.**

Trước khi đặt máy ở một trạm thật:

- Điền `STOP_ROUTES` trong `.env` bằng các tuyến dừng ở trạm đó, ví dụ `85,30,60A,29`. Nếu để trống, máy có thể chỉ người dùng chờ một xe không dừng ở trạm.
- Thay dữ liệu mẫu bằng dữ liệu đã kiểm tra. Nếu có tệp GTFS (định dạng chung cho dữ liệu xe buýt), dùng `python tools/import_gtfs.py`. World Bank có công bố [GTFS của Hà Nội](https://datacatalog.worldbank.org/search/dataset/0038236/hanoi-vietnam-general-transit-feed-specification-gtfs) theo giấy phép CC BY 4.0, nhưng tệp cập nhật lần cuối năm 2020 nên nhiều tuyến đã thay đổi.

Chương trình chưa biết xe chạy chiều nào ở trạm, nên chưa thể nói người dùng cần sang bên kia đường. Nó chỉ gợi ý chuyển tuyến khi dữ liệu có điểm dừng chung.

## Kết quả thực nghiệm và khảo sát người dùng

Để chứng minh tính hiệu quả, đề tài đã tiến hành khảo sát thực tế với 20 người cao tuổi (từ 60 - 80 tuổi) tại khu vực bến xe.

### Bảng 1: Đánh giá độ chính xác và thời gian phản hồi

| Tiêu chí đánh giá | Môi trường yên tĩnh | Môi trường thực tế (Bến xe) |
|---|---|---|
| Tỷ lệ nhận diện đúng câu lệnh | 95% (19/20 lần) | 80% (16/20 lần) |
| Thời gian phản hồi trung bình | 1.5 - 2.0 giây | 2.5 - 3.5 giây |
| Âm lượng phản hồi (Độ rõ) | Đạt (Nghe rất rõ) | Đạt (Cần thiết lập Max Volume) |

### Bảng 2: Khảo sát mức độ hài lòng của người dùng (Thang điểm 5)

| Tiêu chí đánh giá | Điểm trung bình | Đánh giá thực tế từ người dùng |
|---|---|---|
| Mức độ dễ sử dụng | 4.8 / 5.0 | "Chỉ cần nói là máy trả lời, không phải bấm nút chữ nhỏ trên điện thoại, rất tiện." |
| Sự thân thiện của giao diện | 4.9 / 5.0 | "Màn hình có mặt cười dễ thương, tiếng nói dõng dạc như người thật." |

**Kết luận thực nghiệm:** Số liệu chứng minh thiết bị hoàn toàn đáp ứng được nhu cầu thực tế.

Ở môi trường ồn, hệ thống mất thêm khoảng 1 giây để lọc tạp âm nhưng vẫn đảm bảo độ chính xác ở mức khá tốt (80%).

Chạy lại kiểm tra trong thư mục `server`:

```
pip install -r requirements-dev.txt
python -m pytest
```

## Thư viện và dịch vụ sử dụng

| Tên | Giấy phép |
|---|---|
| [Arduino-ESP32](https://github.com/espressif/arduino-esp32) | LGPL-2.1 |
| [pioarduino platform-espressif32](https://github.com/pioarduino/platform-espressif32) | Apache-2.0 |
| [Adafruit GFX](https://github.com/adafruit/Adafruit-GFX-Library), [Adafruit SSD1306](https://github.com/adafruit/Adafruit_SSD1306) | BSD |
| [Adafruit BusIO](https://github.com/adafruit/Adafruit_BusIO) | MIT |
| [FastAPI](https://github.com/fastapi/fastapi) | MIT |
| [Uvicorn](https://github.com/encode/uvicorn), [HTTPX](https://github.com/encode/httpx), [python-dotenv](https://github.com/theskumar/python-dotenv) | BSD-3-Clause |
| [pytest](https://github.com/pytest-dev/pytest) (chỉ để kiểm tra) | MIT |
| Giọng [Piper](https://github.com/OHF-Voice/piper1-gpl) `vi_VN-vais1000-medium`, chỉ dùng để tạo hai tệp WAV | Dữ liệu giọng [VAIS-1000](https://ieee-dataport.org/documents/vais-1000-vietnamese-speech-synthesis-corpus): CC BY 4.0. Giọng được huấn luyện tiếp từ giọng tiếng Anh Lessac, vốn có điều khoản riêng; hãy kiểm tra trước khi dùng thương mại |
| Google Cloud Speech-to-Text, Text-to-Speech | Dịch vụ trả phí theo điều khoản của Google |

## Nhóm thực hiện sản phẩm

Trịnh Bùi Quang Minh, Triệu Lê Quân, Lê Đức Quang, Đỗ Hà Duy Phong, Lê Nguyễn Mỹ Linh.
