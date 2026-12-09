#include <DHT.h>
#include <DallasTemperature.h>
#include <HTTPClient.h>
#include <OneWire.h>
#include <WiFi.h>
#include <math.h>

#include "secrets.h" // Salin dari secrets.example.h dan isi Wi-Fi + IP laptop Anda

const char *DEVICE_ID = "esp32-freshcheck-01";
const char *DEVICE_NAME = "FreshCheck ESP32 DevKit V1";
const char *FIRMWARE_VERSION = "2.1.0";

#define DHTPIN 4
#define DHTTYPE DHT22
#define DS18B20_PIN 18
#define LED_HIJAU 25
#define LED_KUNING 26
#define LED_MERAH 27
#define BUZZER_PIN 33

DHT dht(DHTPIN, DHTTYPE);
OneWire oneWire(DS18B20_PIN);
DallasTemperature ds18b20(&oneWire);

// Interval cepat terpisah agar LED/Buzzer & perubahan suhu merespons instan
const unsigned long INTERVAL_DS18B20_MS       = 250;   // Baca suhu buah & update LED/buzzer tiap 250 ms
const unsigned long INTERVAL_DHT_MS           = 2000;  // Batas hardware DHT22 tiap 2 detik
const unsigned long INTERVAL_KIRIM_NORMAL_MS  = 1000;  // Heartbeat rutin ke backend tiap 1 detik
const unsigned long INTERVAL_KIRIM_CEPAT_MIN_MS = 300; // Debounce minimal untuk push instan saat suhu/status berubah
const unsigned long INTERVAL_RECONNECT_MS     = 10000;
const unsigned long INTERVAL_SYNC_CFG_MS      = 30000;

unsigned long lastDsMs         = 0;
unsigned long lastDhtMs        = 0;
unsigned long lastSendMs       = 0;
unsigned long lastErrSendMs    = 0;
unsigned long lastReconnectMs  = 0;
unsigned long lastConfigSyncMs = 0;

float cachedSuhuUdara = NAN;
float cachedKelembapan = NAN;
bool hasValidDht = false;
bool dhtErrorActive = false;

String lastSentStatus = "";
float lastSentSuhuBuah = NAN;
float lastSentSuhuUdara = NAN;
int lastSentSkor = -1;

struct ActiveProfileConfig {
  String fruitId;
  float suhuMin;
  float suhuMax;
  float suhuMaksAman;
  float rhMin;
  float rhMax;
  float selisihToleransi;
  bool hasChillingMin;
  float chillingMin;
};

// Nilai bawaan identik dengan profil "umum" di backend SQLite
ActiveProfileConfig activeCfg = {"umum", 10.0, 25.0,  28.0, 40.0,
                                 75.0,   1.5,  false, 0.0};

String extractJsonString(const String &json, const String &key,
                         const String &fallback) {
  String pattern = "\"" + key + "\":\"";
  int start = json.indexOf(pattern);
  if (start < 0)
    return fallback;
  start += pattern.length();
  int end = json.indexOf("\"", start);
  if (end < 0)
    return fallback;
  return json.substring(start, end);
}

bool extractJsonFloat(const String &json, const String &key, float &outVal) {
  String pattern = "\"" + key + "\":";
  int start = json.indexOf(pattern);
  if (start < 0)
    return false;
  start += pattern.length();
  while (start < (int)json.length() && json[start] == ' ')
    start++;
  if (json.startsWith("null", start))
    return false;

  int end = start;
  while (end < (int)json.length()) {
    char c = json[end];
    if ((c >= '0' && c <= '9') || c == '.' || c == '-') {
      end++;
    } else {
      break;
    }
  }
  if (end == start)
    return false;
  outVal = json.substring(start, end).toFloat();
  return true;
}

void terapkanConfigJson(const String &body) {
  int idx = body.indexOf("\"active_profile\"");
  String slice = (idx >= 0) ? body.substring(idx) : body;

  String newFruit = extractJsonString(slice, "id", activeCfg.fruitId);
  float sMin = activeCfg.suhuMin;
  float sMax = activeCfg.suhuMax;
  float sAman = activeCfg.suhuMaksAman;
  float rMin = activeCfg.rhMin;
  float rMax = activeCfg.rhMax;
  float tol = activeCfg.selisihToleransi;
  float chill = 0.0;

  bool okSMin = extractJsonFloat(slice, "suhu_min", sMin);
  bool okSAman = extractJsonFloat(slice, "suhu_maks_aman", sAman);
  bool okRMin = extractJsonFloat(slice, "rh_min", rMin);
  bool okRMax = extractJsonFloat(slice, "rh_max", rMax);

  if (okSMin && okSAman && okRMin && okRMax) {
    bool changed = (newFruit != activeCfg.fruitId) ||
                   (fabs(sMin - activeCfg.suhuMin) > 0.01) ||
                   (fabs(sAman - activeCfg.suhuMaksAman) > 0.01) ||
                   (fabs(rMin - activeCfg.rhMin) > 0.01) ||
                   (fabs(rMax - activeCfg.rhMax) > 0.01);

    activeCfg.fruitId = newFruit;
    activeCfg.suhuMin = sMin;
    if (extractJsonFloat(slice, "suhu_max", sMax))
      activeCfg.suhuMax = sMax;
    activeCfg.suhuMaksAman = sAman;
    activeCfg.rhMin = rMin;
    activeCfg.rhMax = rMax;
    if (extractJsonFloat(slice, "selisih_toleransi", tol))
      activeCfg.selisihToleransi = tol;
    if (extractJsonFloat(slice, "chilling_min", chill)) {
      activeCfg.hasChillingMin = true;
      activeCfg.chillingMin = chill;
    } else {
      activeCfg.hasChillingMin = false;
    }
    if (changed) {
      Serial.printf("[Config] Profil aktif tersinkron: %s (SuhuMin=%.1f, "
                    "MaksAman=%.1f, RH=%.0f-%.0f%%, Tol=%.1f)\n",
                    activeCfg.fruitId.c_str(), activeCfg.suhuMin,
                    activeCfg.suhuMaksAman, activeCfg.rhMin, activeCfg.rhMax,
                    activeCfg.selisihToleransi);
    }
  }
}

void sinkronisasiProfil() {
  if (WiFi.status() != WL_CONNECTED)
    return;

  HTTPClient http;
  http.setReuse(false);
  http.setConnectTimeout(800);
  http.setTimeout(800);
  if (!http.begin(CONFIG_URL))
    return;

  int code = http.GET();
  if (code == 200) {
    String body = http.getString();
    terapkanConfigJson(body);
  }
  http.end();
}

void updateIndikator(const String &status) {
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

void setIndikatorSensorError() {
  digitalWrite(LED_HIJAU, LOW);
  digitalWrite(LED_KUNING, HIGH);
  digitalWrite(LED_MERAH, HIGH);
  noTone(BUZZER_PIN);
}

// Rumus identik dengan backend/analyzer.py::compute_profile_score()
int hitungSkorKesegaran(float suhuUdara, float suhuBuah, float kelembapan) {
  float skor = 100.0;

  if (suhuUdara > activeCfg.suhuMaksAman) {
    skor -= (suhuUdara - activeCfg.suhuMaksAman) * 4.0;
  } else if (suhuUdara < activeCfg.suhuMin) {
    float bobot =
        (activeCfg.hasChillingMin && suhuUdara < activeCfg.chillingMin) ? 3.0
                                                                        : 2.0;
    skor -= (activeCfg.suhuMin - suhuUdara) * bobot;
  }

  if (suhuBuah > activeCfg.suhuMaksAman) {
    skor -= (suhuBuah - activeCfg.suhuMaksAman) * 6.0;
  } else if (suhuBuah < activeCfg.suhuMin) {
    float bobotBuah =
        (activeCfg.hasChillingMin && suhuBuah < activeCfg.chillingMin) ? 4.0
                                                                       : 2.5;
    skor -= (activeCfg.suhuMin - suhuBuah) * bobotBuah;
  }

  if (kelembapan > activeCfg.rhMax) {
    skor -= (kelembapan - activeCfg.rhMax) * 2.0;
  } else if (kelembapan < activeCfg.rhMin) {
    skor -= (activeCfg.rhMin - kelembapan) * 1.0;
  }

  float selisih = suhuBuah - suhuUdara;
  if (selisih > activeCfg.selisihToleransi) {
    skor -= (selisih - activeCfg.selisihToleransi) * 8.0;
  }

  if (skor < 0.0)
    skor = 0.0;
  if (skor > 100.0)
    skor = 100.0;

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

void kirimDiagnostikSensorError(bool dhtOk, bool dsOk, const String &errMsg) {
  if (WiFi.status() != WL_CONNECTED)
    return;

  HTTPClient http;
  http.setReuse(true);
  http.setConnectTimeout(800);
  http.setTimeout(800);
  if (!http.begin(SERVER_URL))
    return;

  http.addHeader("Content-Type", "application/json");
  String payload = "{";
  payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
  payload += "\"device_name\":\"" + String(DEVICE_NAME) + "\",";
  payload += "\"firmware_version\":\"" + String(FIRMWARE_VERSION) + "\",";
  payload += "\"dht22_ok\":" + String(dhtOk ? "true" : "false") + ",";
  payload += "\"ds18b20_ok\":" + String(dsOk ? "true" : "false") + ",";
  payload += "\"interval_ms\":" + String(INTERVAL_KIRIM_NORMAL_MS) + ",";
  payload += "\"sensor_error\":\"" + errMsg + "\"";
  payload += "}";

  int httpCode = http.POST(payload);
  Serial.printf("[Diagnostik] HTTP %d -> %s\n", httpCode, errMsg.c_str());
  http.end();
}

void kirimDataKeServer(float suhuUdara, float kelembapan, float suhuBuah,
                       int skor, const String &status) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println(
        "[Wi-Fi] Terputus - mode offline lokal tetap berjalan normal.");
    return;
  }

  HTTPClient http;
  http.setReuse(true);
  http.setConnectTimeout(800);
  http.setTimeout(800);

  if (!http.begin(SERVER_URL)) {
    Serial.println("[HTTP] Gagal inisialisasi koneksi server.");
    return;
  }

  http.addHeader("Content-Type", "application/json");

  String payload = "{";
  payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
  payload += "\"device_name\":\"" + String(DEVICE_NAME) + "\",";
  payload += "\"firmware_version\":\"" + String(FIRMWARE_VERSION) + "\",";
  payload += "\"fruit_id\":\"" + activeCfg.fruitId + "\",";
  payload += "\"dht22_ok\":true,";
  payload += "\"ds18b20_ok\":true,";
  payload += "\"interval_ms\":" + String(INTERVAL_KIRIM_NORMAL_MS) + ",";
  payload += "\"suhu_udara\":" + String(suhuUdara, 2) + ",";
  payload += "\"kelembapan\":" + String(kelembapan, 2) + ",";
  payload += "\"suhu_buah\":" + String(suhuBuah, 2) + ",";
  payload += "\"skor\":" + String(skor) + ",";
  payload += "\"status\":\"" + status + "\"";
  payload += "}";

  int httpCode = http.POST(payload);
  if (httpCode > 0) {
    Serial.printf("[HTTP] POST %d -> %s\n", httpCode, payload.c_str());
    if (httpCode == 201) {
      String resp = http.getString();
      terapkanConfigJson(resp);
    }
  } else {
    Serial.printf("[HTTP] Gagal POST (%s) - alat tetap berjalan normal.\n",
                  http.errorToString(httpCode).c_str());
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
  ds18b20.setResolution(10);           // Konversi 10-bit (~187ms, jauh lebih cepat dari 12-bit 750ms)
  ds18b20.setWaitForConversion(false); // Non-blocking agar loop tetap responsif
  ds18b20.requestTemperatures();

  Serial.println("\n=== FreshCheck AI ESP32 v2.1.0 (Fast Response) Memulai ===");
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false); // Matikan modem sleep agar HTTP POST langsung terkirim tanpa lag
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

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
    sinkronisasiProfil();
  } else {
    Serial.println("[Wi-Fi] Belum terhubung saat boot. Melanjutkan dalam mode "
                   "non-blocking...");
  }
}

void loop() {
  unsigned long now = millis();

  if (WiFi.status() != WL_CONNECTED &&
      (now - lastReconnectMs >= INTERVAL_RECONNECT_MS)) {
    lastReconnectMs = now;
    Serial.println(
        "[Wi-Fi] Mencoba menghubungkan ulang secara latar belakang...");
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }

  if (WiFi.status() == WL_CONNECTED &&
      (now - lastConfigSyncMs >= INTERVAL_SYNC_CFG_MS)) {
    lastConfigSyncMs = now;
    sinkronisasiProfil();
  }

  // 1. Pembacaan DHT22 setiap 2 detik (batas hardware DHT22)
  if ((now - lastDhtMs >= INTERVAL_DHT_MS) || (!hasValidDht && now >= 1500 && lastDhtMs == 0)) {
    lastDhtMs = now;
    float tUdara = dht.readTemperature();
    float rh = dht.readHumidity();

    if (isnan(tUdara) || isnan(rh)) {
      dhtErrorActive = true;
      Serial.println("[Sensor] DHT22 gagal membaca (Pin D4).");
    } else {
      cachedSuhuUdara = tUdara;
      cachedKelembapan = rh;
      hasValidDht = true;
      dhtErrorActive = false;
    }
  }

  // 2. Pembacaan cepat DS18B20 + aktuasi LED/buzzer instan setiap 250 ms
  if (now - lastDsMs >= INTERVAL_DS18B20_MS) {
    lastDsMs = now;

    float suhuBuah = ds18b20.getTempCByIndex(0);
    ds18b20.requestTemperatures(); // Mulai konversi berikutnya secara asinkron

    bool dsOk = !(suhuBuah == DEVICE_DISCONNECTED_C || suhuBuah < -50.0);

    if (!dsOk || dhtErrorActive) {
      setIndikatorSensorError();
      if (now - lastErrSendMs >= INTERVAL_KIRIM_NORMAL_MS) {
        lastErrSendMs = now;
        String errMsg = "";
        if (dhtErrorActive)
          errMsg += "DHT22 gagal membaca (Pin D4). ";
        if (!dsOk)
          errMsg += "DS18B20 terputus/error (Pin D18).";
        errMsg.trim();
        kirimDiagnostikSensorError(!dhtErrorActive, dsOk, errMsg);
      }
      return;
    }

    if (!hasValidDht) {
      return;
    }

    int skor = hitungSkorKesegaran(cachedSuhuUdara, suhuBuah, cachedKelembapan);
    String status = tentukanStatus(skor);
    float selisih = suhuBuah - cachedSuhuUdara;

    // Update LED & Buzzer langsung pada siklus 250 ms (tanpa tunggu HTTP)
    updateIndikator(status);

    // Kirim ke server secepat mungkin jika status berubah / suhu berubah >= 0.3 C / skor berubah >= 3
    bool statusBerubah = (status != lastSentStatus);
    bool suhuLonjak = isnan(lastSentSuhuBuah) ||
                      fabs(suhuBuah - lastSentSuhuBuah) >= 0.3 ||
                      fabs(cachedSuhuUdara - lastSentSuhuUdara) >= 0.3 ||
                      abs(skor - lastSentSkor) >= 3;
    bool bolehKirimCepat =
        (now - lastSendMs >= INTERVAL_KIRIM_CEPAT_MIN_MS) &&
        (statusBerubah || suhuLonjak);
    bool waktunyaRutin = (now - lastSendMs >= INTERVAL_KIRIM_NORMAL_MS);

    if (bolehKirimCepat || waktunyaRutin) {
      lastSendMs = now;
      lastSentStatus = status;
      lastSentSuhuBuah = suhuBuah;
      lastSentSuhuUdara = cachedSuhuUdara;
      lastSentSkor = skor;

      Serial.printf("[FreshCheck:%s] Udara: %.2f C | RH: %.2f %% | Buah: %.2f C "
                    "| Selisih: %+.2f C | Skor: %d%% | Status: %s%s\n",
                    activeCfg.fruitId.c_str(), cachedSuhuUdara, cachedKelembapan,
                    suhuBuah, selisih, skor, status.c_str(),
                    bolehKirimCepat ? " [FAST]" : "");

      kirimDataKeServer(cachedSuhuUdara, cachedKelembapan, suhuBuah, skor, status);
    }
  }
}
