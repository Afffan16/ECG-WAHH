// secrets.example.h -> copy to secrets.h (same folder) and fill in your values.
// secrets.h is listed in .gitignore: never commit your real password or API key.
#pragma once
#define WIFI_SSID  "your-2.4GHz-hotspot"                     // the ESP32 only supports 2.4 GHz
#define WIFI_PASS  "your-hotspot-password"
#define SERVER_URL "http://192.168.43.20:5000/api/records"   // laptop IPv4 address from ipconfig
#define API_KEY    "same-value-as-ECG_API_KEY-on-the-server"
#define DEVICE_ID  "ecg-01"
