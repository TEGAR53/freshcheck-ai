#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>
#include <OneWire.h>
#include <DallasTemperature.h>

const char* WIFI_SSID     = "NAMA_WIFI_ANDA";                      // Ganti dengan nama Wi-Fi / hotspot Anda
const char* WIFI_PASSWORD = "PASSWORD_WIFI_ANDA";                  // Ganti dengan password Wi-Fi / hotspot Anda
const char* SERVER_URL    = "http://<IP_LAPTOP>:8000/api/sensor";  // Ganti <IP_LAPTOP> dengan IPv4 laptop Anda (cek via ipconfig)

#define DHTPIN        4
#define DHTTYPE       DHT22
#define DS18B20_PIN   18
#define LED_HIJAU     25
#define LED_KUNING    26
#define LED_MERAH     27
#define BUZZER_PIN    33

DHT dht(DHTPIN, DHTTYPE);
OneWire oneWire(DS18B20_PIN);
DallasTemperature ds18b20(&oneWire);

const unsigned long INTERVAL_KIRIM_MS     = 2000;
const unsigned long INTERVAL_RECONNECT_MS = 10000;

unsigned long lastCycleMs     = 0;
unsigned long lastReconnectMs = 0;

void updateIndikator(const String& status) {
  if (status == "SEGAR") {
    digitalWrite(LED_HIJAU, HIGH);
    digitalWrite(LED_KUNING, LOW);
    digitalWrite(LED_MERAH, LOW);
    noTone(BUZZER_PIN);
  } else if (status == "WASPADA") {
    digitalWrite(LED_HIJAU, LOW);
    digitalWrite(LED_KUNING, HIGH);
    digitalWrite(LED_MERAH, LOW);
    noTone(BUZZER_PIN);
  } else {
    digitalWrite(LED_HIJAU, LOW);
    digitalWrite(LED_KUNING, LOW);
    digitalWrite(LED_MERAH, HIGH);
    tone(BUZZER_PIN, 4000);
  }
}

int hitungSkorKesegaran(float suhuUdara, float suhuBuah, float kelembapan) {
  float skor = 100.0;

  if (suhuUdara > 28.0) {
    skor -= (suhuUdara - 28.0) * 4.0;
  }
  if (suhuBuah > 28.0) {
    skor -= (suhuBuah - 28.0) * 6.0;
  }
  if (kelembapan > 75.0) {
    skor -= (kelembapan - 75.0) * 2.0;
  } else if (kelembapan < 40.0) {
    skor -= (40.0 - kelembapan) * 1.0;
  }

  float selisih = suhuBuah - suhuUdara;
  if (selisih > 1.5) {
    skor -= (selisih - 1.5) * 8.0;
  }

  if (skor < 0.0) skor = 0.0;
  if (skor > 100.0) skor = 100.0;

  return (int)round(skor);
}

String tentukanStatus(int skor) {
  if (skor >= 75) {
    return "SEGAR";
  } else if (skor >= 45) {
    return "WASPADA";
  }
  return "TIDAK SEGAR";
}

void kirimDataKeServer(float suhuUdara, float kelembapan, float suhuBuah, int skor, const String& status) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[Wi-Fi] Terputus — mode offline lokal tetap berjalan normal.");
    return;
  }

  HTTPClient http;
  http.setConnectTimeout(1500);
  http.setTimeout(1500);

  if (!http.begin(SERVER_URL)) {
    Serial.println("[HTTP] Gagal inisialisasi koneksi server.");
    return;
  }

  http.addHeader("Content-Type", "application/json");

  String payload = "{";
  payload += "\"suhu_udara\":" + String(suhuUdara, 2) + ",";
  payload += "\"kelembapan\":" + String(kelembapan, 2) + ",";
  payload += "\"suhu_buah\":" + String(suhuBuah, 2) + ",";
  payload += "\"skor\":" + String(skor) + ",";
  payload += "\"status\":\"" + status + "\"";
  payload += "}";

  int httpCode = http.POST(payload);
  if (httpCode > 0) {
    Serial.printf("[HTTP] POST %d -> %s\n", httpCode, payload.c_str());
  } else {
    Serial.printf("[HTTP] Gagal POST (%s) — alat tetap berjalan normal.\n", http.errorToString(httpCode).c_str());
  }
  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(200);

  pinMode(LED_HIJAU, OUTPUT);
  pinMode(LED_KUNING, OUTPUT);
  pinMode(LED_MERAH, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  digitalWrite(LED_HIJAU, LOW);
  digitalWrite(LED_KUNING, LOW);
  digitalWrite(LED_MERAH, LOW);
  noTone(BUZZER_PIN);

  dht.begin();
  ds18b20.begin();

  Serial.println("\n=== FreshCheck AI ESP32 Memulai ===");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  // Batasi tunggu boot maks 5 detik agar alat tidak hang jika router mati
  unsigned long startAttempt = millis();
  Serial.print("[Wi-Fi] Menghubungkan");
  while (WiFi.status() != WL_CONNECTED && millis() - startAttempt < 5000) {
    delay(250);
    Serial.print(".");
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[Wi-Fi] Terhubung! IP ESP32: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("[Wi-Fi] Belum terhubung saat boot. Melanjutkan dalam mode non-blocking...");
  }
}

void loop() {
  unsigned long now = millis();

  if (WiFi.status() != WL_CONNECTED && (now - lastReconnectMs >= INTERVAL_RECONNECT_MS)) {
    lastReconnectMs = now;
    Serial.println("[Wi-Fi] Mencoba menghubungkan ulang secara latar belakang...");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }

  if (now - lastCycleMs >= INTERVAL_KIRIM_MS) {
    lastCycleMs = now;

    float suhuUdara  = dht.readTemperature();
    float kelembapan = dht.readHumidity();

    ds18b20.requestTemperatures();
    float suhuBuah = ds18b20.getTempCByIndex(0);

    if (isnan(suhuUdara) || isnan(kelembapan)) {
      Serial.println("[Sensor] Gagal membaca DHT22 (Pin D4). Periksa kabel/pull-up!");
      return;
    }
    if (suhuBuah == DEVICE_DISCONNECTED_C || suhuBuah < -50.0) {
      Serial.println("[Sensor] Gagal membaca DS18B20 (Pin D18). Periksa resistor 4.7k & koneksi!");
      return;
    }

    int skor = hitungSkorKesegaran(suhuUdara, suhuBuah, kelembapan);
    String status = tentukanStatus(skor);
    float selisih = suhuBuah - suhuUdara;

    updateIndikator(status);

    Serial.printf(
      "[FreshCheck] Udara: %.2f C | RH: %.2f %% | Buah: %.2f C | Selisih: %+.2f C | Skor: %d%% | Status: %s\n",
      suhuUdara, kelembapan, suhuBuah, selisih, skor, status.c_str()
    );

    kirimDataKeServer(suhuUdara, kelembapan, suhuBuah, skor, status);
  }
}
