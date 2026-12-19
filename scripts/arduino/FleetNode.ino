// The exported fleet_main.cpp supplies setup() and loop().
// Generate this sketch with scripts/export-arduino.ps1 from the repository root.
#ifndef FLEET_BOUNDED_WIFI_INIT
#error "This firmware requires the bounded WiFi init linker wrapper. Use the documented PlatformIO build, or Arduino CLI with both FLEET_BOUNDED_WIFI_INIT=1 and --wrap=esp_wifi_init."
#endif
