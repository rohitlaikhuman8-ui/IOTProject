# Setup portal on every boot — December 7, 2026

**December 18 update:** release `1b42219` is published and installed/boot-confirmed on Node 1. Its automatically opened portal was joined and its full 256-record log downloaded; a separate USB-triggered restart reopened setup while saved Wi-Fi/cloud recovered. [Complete Node 1 result and remaining limits](NODE1-STARTUP-PORTAL-2026-12-18.md). Node 1 subsequently passed full 15-minute expiry without intervention, retaining cloud connectivity and calibration. Node 1 also passed operator-confirmed USB power-cycle portal reopening and exact retention of 31 protected records; subsequent cloud transport failures and eventual hotspot-restart recovery to zero pending are documented in its result. Nodes 2–4 adoption and new-release blocked-router checks remain unverified. The earlier no-hardware checkpoint below is retained as history.

## Requested behavior

The operator confirmed that no GPIO4 touch pad is fitted and requested setup access whenever a node is powered up. The new firmware opens a **password-protected, 15-minute captive-portal window on every boot**, including power-on, reset and an OTA restart. Saved Wi-Fi/configuration, Node ID, credentials, calibration and local logs are retained. Opening setup does not require saving configuration again.

The operator has no sensor available for USB testing. Only Bluetooth COM3/COM4 ports were detected. Software build checks and release publication can be performed, but physical AP visibility, captive-page access, reboot retention and fleet adoption cannot be claimed from this session. Verify those when the nodes become available.

## Change Wi-Fi without a touch pad

1. **Install this firmware first.** A node still running `c0e1dc4` must initially reach its saved Wi-Fi/internet to receive the OTA release. Merely powering old firmware on at a different network cannot install an update. Keep it on its old network through download/reboot/healthy boot confirmation, or use application-only USB recovery later if that network is unavailable.
2. Power the updated node from its normal stable supply. Wait for `ESP32-Setup-<12-digit node suffix>` to appear. Each of the four nodes has its own setup SSID and saved private AP password. The status LED blinks fast while setup is active, even if cloud reporting is healthy.
3. Join only the intended node's setup Wi-Fi using that node's saved AP password. The password is printed at 115200 baud when setup opens and should be kept in private commissioning records; it is not the router password or the dashboard password. Do not publish it in Git.
4. Stay connected despite the “no internet” warning. Open **http://192.168.4.1/** if the captive popup does not appear. Confirm the read-only Node ID before changing anything.
5. Enter the new **2.4 GHz Wi-Fi SSID and password**, then save. Keep the existing backend/node secret/OTA URL and calibration unless intentionally changing them. The node restarts and offers a new startup setup window.
6. Return the phone/laptop to internet access and confirm that node's fresh dashboard reports. Online setup mode during the first 15 minutes is expected. If settings are already correct, do not submit a save just to exit setup; allow expiry or use the authenticated local/USB maintenance procedure.
7. If the window expires, power-cycle the updated node to reopen it. Do not cut power during OTA/flashing or an intentional storage write. No BOOT-button press or touch pad is needed for ordinary startup access.

Configure nodes individually even if all four APs appear. They may use different routers/hotspots and continue independently reporting to the same dashboard. Captive AP access itself does not provide internet routing.

## Runtime details and recovery

- `setup()` explicitly requests `startPortal(false, true)` after registering the existing portal routes. `portalAutomatic=false` prevents healthy Wi-Fi/cloud from closing the startup window after the fallback recovery timer. The existing 15-minute lifetime still closes it.
- When an SSID is saved and station Wi-Fi is not ready, startup uses AP+STA and immediately begins the saved-network connection. It does not wait for the 60-second AP-only fallback interval before its first attempt. Sensor acquisition and local logging continue; cloud delivery/OTA health checks can proceed once a valid IP/internet connection is available.
- If the first connection fails, the existing bounded 15-second station probe and offline-client pause rules apply. A setup client takes priority while offline; after it leaves, AP-only scheduling and later saved-network attempts continue. A client accessing an already healthy AP+STA node does not deliberately stop that station connection.
- With no saved SSID, setup remains AP-only until configuration is saved. No placeholder network is written.
- Explicit USB `portal` and a fitted touch pad remain available. Offline automatic recovery remains available after the startup window closes; an automatically opened recovery portal retains its earlier healthy-recovery closure behavior.
- AP and station share one radio/channel. The AP can change to the router channel as Wi-Fi connects; if joining during initial association fails, reconnect to the same setup SSID. [Espressif's version-matched AP/STA channel behavior](https://docs.espressif.com/projects/esp-idf/en/v4.4.8/esp32/api-guides/wifi.html).
- If `softAP` creation fails, firmware returns to station mode rather than deleting saved settings. The normal offline fallback can try setup again. Check serial diagnostics and power before assuming credentials were lost.

The setup password, single-client limit, AP-interface-only settings/log routes and form-token checks remain in place. The new default does not expose a passwordless configuration page on the router network. Fast LED blinking and dashboard `setup` mode are expected during each startup window; they are not by themselves a Wi-Fi fault.

## Software validation and remaining hardware check

The pinned PlatformIO build (`espressif32 6.10.0`, Arduino ESP32 2.0.17, ArduinoJson 7.3.1) compiled and linked successfully. Reported usage was **50,532 bytes RAM** and **1,229,701 bytes application flash** within the existing 1,310,720-byte OTA application slot. That flash usage is not the binary's transport length. Firmware source review confirms unchanged persistent configuration/calibration/journal writes and unchanged portal authentication routes. There is no physical test pass for this change.

When hardware is available: verify the exact release and Node ID, observe the AP immediately after a normal restart with saved credentials, join/open the captive page, confirm automatic cloud/time recovery while setup stays available, and verify expiry without saving settings. Repeat with the router unavailable, then restore it and verify the existing local records/calibration and pending delivery. A subsequent boot must reopen setup. Do not erase NVS, upload a filesystem image or disable rollback to perform this check.

The stable GitHub Actions release publishes only after source finalization on `main`; offline nodes receive it only after reconnecting. Publication status and the verified manifest/image are recorded below when available. Release availability is separate from confirmed adoption on each node.

The [release workflow run 47765610045](https://github.com/rohitlaikhuman8-ui/IOTProject/actions/runs/47765610045) succeeded for commit `1b42219bcad75930aef5550f9c83df82add388cf`. The production manifest and downloaded image were verified at **1,236,144 bytes**, SHA-256 `5b4bef9684908a5085a9e23f904b2fc8207ea36a3c9031b215822f7c15cf6647`, with the exact commit embedded. Node 1's two hotspot OTA transfers were safely rejected after stalling; the same published bytes were subsequently installed into its inactive slot over USB with the old confirmed slot preserved. Boot confirmation, actual AP join/export, exact saved calibration and cloud recovery were observed. No release manifest change was needed for that per-node installation.
