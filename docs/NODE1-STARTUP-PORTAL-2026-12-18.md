# Node 1 startup portal update — December 18, 2026

## Result

Node 1 (`esp32-d01de2f4e9d4`, MAC `d4:e9:f4:e2:1d:d0`, verified USB COM5) now runs published release **`1b42219bcad75930aef5550f9c83df82add388cf`**. The setup AP opened automatically on the first updated boot and again after a separate USB-triggered restart. The laptop successfully joined the password-protected AP, opened its page/status/settings and downloaded all 256 committed local records. Saved Wi-Fi/cloud recovered, time synchronized, calibration stayed exact and the queue reached zero. No `portal` command was used to open the updated startup session.

The test used software/EN-style USB restart, not observed removal of the USB power supply. The subsequent full 15-minute expiry check passed as described below. Blocked-router behavior of this new release remains unverified. Nodes 2–4 have not been verified on this release here. This installation result does not complete the remaining individual power-cut/rollback acceptance checks.

## Diagnosis and release availability

When the operator first reported no visible portal, Node 1 still ran `c0e1dc4`, had no usable saved-network connection, and reported its automatic fallback AP active. Its identity, ADXL345 address `0x53`, storage and saved `n1-20261125-v1` correction were read over USB. The first laptop scan did not see the fallback AP; a later scan did. Thus the initial scan alone did not establish a failed AP. USB `portal` selected a manual session, and the older AP was actually joined/exported before updating.

The [release workflow](https://github.com/rohitlaikhuman8-ui/IOTProject/actions/runs/47765610045) completed successfully. The production `/v1/firmware` manifest and downloaded binary independently matched **1,236,144 bytes**, SHA-256 **`5b4bef9684908a5085a9e23f904b2fc8207ea36a3c9031b215822f7c15cf6647`**, with the exact release ID embedded. Publication had succeeded even though this offline node had not adopted it.

After the operator enabled Sensor Testing, the laptop eventually detected it at strong signal on **2.4 GHz/channel 2**. The old firmware's portal-close attempt was followed by renewed automatic fallback, so its scheduled saved-network probe was allowed to run. It acquired `10.101.116.128`; initial cloud HTTP transport errors recovered to HTTP 200 and the queued backlog began draining. No Wi-Fi/password/calibration save was issued.

Two normal OTA downloads over the hotspot stalled and were correctly rejected, leaving the old confirmed application running. Captured timeout remaining-byte counts were **1,192,765** and **1,219,638** of the 1,236,144-byte requested image. The incomplete transfer was not accepted as an update. The operator had expressly requested continuing installation with USB connected, so the same hash-verified published image was installed through USB.

## USB installation and preservation

The USB installer checked Node 1's MAC on every loader operation and backed up the first 64 KiB privately before mutation. Exact partition boundaries were checked: NVS `0x9000/0x5000`, two OTA sectors `0xe000/0x2000`, app0 `0x10000/0x140000`, app1 `0x150000/0x140000`, LittleFS `0x290000/0x160000`.

Both entry CRCs were valid. Selected **sequence 3 / VALID / app0** matched the previous published production image by full flash verification. The update was written in bounded sections only to inactive **app1**, then whole-image verified. The active old image was reverified; the first 64 KiB including NVS, bootloader, partition table and both OTA sectors was byte-identical after staging. No filesystem/NVS formatting or writes were issued by the installer.

Only after those checks did the installer write a single new **sequence 4 / NEW / app1** selection sector, preserving the original confirmed entry. Esptool's written-data hash verification preceded the final restart. No extra loader connection interrupted the pending first boot. UART then showed **“OTA boot confirmed: storage, sensor and cloud heartbeat healthy”**, production `1b42219`, and `pendingVerification=false`. The subsequent restart continued on that confirmed release.

Boot/NVS/loader/image files and AP credentials remain under ignored `work/`; they are never committed. [Sanitized installation, UART, AP and comparison evidence](calibration/node1-startup-portal-verification-2026-12-18.json) links the observed checks. A separate cloud snapshot confirms Node 1 with this version, expected revision, healthy sensor/storage/time, 256 records and zero queue at its checkpoint. `mode=setup` is expected while the startup window is available.

## Portal and record checks

The pre-update and updated AP exports both contained 256 parsed committed records. All **249 common event IDs** retained byte-identical raw JSON payloads. Older acknowledged records can rotate in the bounded journal; seven old IDs outside the common set were replaced by new samples. This is an update-continuity check and does not claim permanent retention of every original record or a controlled pending-data power-cut pass.

The portal's nonsecret settings matched exactly except the intended firmware version. Calibration remained enabled with revision `n1-20261125-v1`, bias `[0.124301, -0.196011, -1.757719]`, scale `[0.990319, 0.971404, 1.026839]`. The original saved AP password still permitted the updated AP join. No configuration was submitted. The laptop returned to **Airtel_2G** after each AP export and its temporary profiles were removed.

An initial diagnostic reader produced duplicated/garbled output; a fresh buffered reader obtained complete identity/status JSON and retained only sanitized evidence. One observer launch overlapped a still-running COM5 reader and was refused with port access denied; no command from that failed launch reached the device. It was retried after the prior reader closed. These host-side diagnostic attempts are not firmware/storage failures and are retained privately rather than hidden.

## How to use Node 1 now

1. On an ordinary boot, look for **`ESP32-Setup-d01de2f4e9d4`**. Allow the board time to initialize its retained journal and radio. Refresh the phone's Wi-Fi list if it is stale.
2. Join using Node 1's existing private setup-AP password, and stay connected despite “no internet.” That password is different from the hotspot/router or dashboard password.
3. Open **http://192.168.4.1/** if no captive popup appears. Verify Node ID, then change the intended SSID/password and save only when needed. Existing backend credentials/calibration should remain saved.
4. The startup window is configured for 15 minutes; fast status blinking and Online/setup mode during that period are expected. Cloud logging can proceed in parallel. A normal restart reopens the window if no touch pad is fitted.
5. If the setup network appears briefly then changes during initial Wi-Fi association, reconnect to its same SSID; AP and station share the router's channel. If it never appears, check USB serial/status before reflashing or erasing anything.

Keep a reliable supply connected during updates. Other nodes must separately receive the published release through their saved network (or verified application-only USB maintenance) before they have this startup behavior. See the [startup portal operating guide](STARTUP-SETUP-PORTAL.md).


## Follow-up: natural expiry and next power-cycle baseline

The [expiry observation](calibration/node1-startup-expiry-2026-12-18.json) ran without a reset or `portal-close` command. The startup AP was still active at 887.160 seconds after its opening UART marker. Its automatic closure message arrived at 900.076 seconds, and the next status at 902.194 seconds reported setup inactive, saved Wi-Fi connected, zero pending records and cloud age 1,649 ms. Host UART timing can lag the actual firmware timer slightly.

The read-only journal check validated all 256 committed records with zero invalid records in 30,188 ms. Calibration remained exactly `n1-20261125-v1` with the coefficients above. A temporary upload backlog reached eight records and drained automatically. The release stayed confirmed; no reboot was observed during this window.

After that completed test, a separate maintenance portal session captured a [power-cycle baseline](calibration/node1-powercycle-baseline-2026-12-18.json) and [raw 256-record export](retention/node1-powercycle-baseline-2026-12-18.ndjson). Its queue was zero before export, 30 recent event IDs were saved for an exact comparison, and the export SHA-256 is `2158d9e1c84d0a9c14fc11fbe1b1d487e98cfec056e8f870408fbfa0ca814053`. The helper closed only its own maintenance session and restored the laptop's original Wi-Fi. This later portal-close command was outside the natural-expiry test.

**Next physical step remains pending:** with Node 1 powered only through its USB cable, unplug that cable until its LEDs are off, then reconnect the same cable. Keep Sensor Testing enabled and other nodes powered. Do not interrupt an active firmware update. Verify a new boot, automatic setup reopening, exact saved calibration/settings, cloud/time recovery and matching protected record IDs after reconnection. If delayed long enough for the bounded acknowledged log to rotate, take a fresh baseline before the test; missing old acknowledged records must not be misreported as power-loss damage. This is a normal power-cycle check, not a measured brownout or a cut timed during flash programming.
