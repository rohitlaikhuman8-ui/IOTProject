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

**Physical procedure (completed in the follow-up below):** with Node 1 powered only through its USB cable, unplug that cable until its LEDs are off, then reconnect the same cable. Keep Sensor Testing enabled and other nodes powered. Do not interrupt an active firmware update. Verify a new boot, automatic setup reopening, exact saved calibration/settings, cloud/time recovery and matching protected record IDs after reconnection. If delayed long enough for the bounded acknowledged log to rotate, take a fresh baseline before the test; missing old acknowledged records must not be misreported as power-loss damage. This is a normal power-cycle check, not a measured brownout or a cut timed during flash programming.


## Physical USB power-cycle follow-up

The operator confirmed “Node 1 power-cycle done.” No USB reset, `portal` or settings-save command was issued by the verification tools. A fresh Atlas report showed boot ID `30d382f9b0f7e2a7438bb4358a296b79`, replacing pre-cycle `9e0038c2bf404b627ebfda9fe0eb0cc6`. The earliest retained sample from the new boot reports reset reason 1 (power-on); its clock was initially unset, and later records have synchronized capture timestamps. UART confirmed the expected production version, saved Wi-Fi, active nonautomatic startup portal and confirmed application. This establishes a new boot following the operator-reported power removal; the rail voltage/cut timing was not instrumented.

The laptop joined the existing password-protected startup AP, loaded its page/status/settings and downloaded all 256 records. No touch pad or serial portal-opening command was needed. Nonsecret portal settings and calibration matched the pre-cycle values exactly; the saved AP password still worked. The laptop's original Wi-Fi was restored afterward.

The [exact comparison](calibration/node1-physical-cycle-2026-12-18-comparison.json) passed all 30 tracked IDs and the additional most-recent protected record: **31 protected records survived byte-for-byte**. All **208 common records** had identical raw payload hashes. Forty-eight older acknowledged records outside the protected set rotated as 48 new records arrived. The captures were about 495 seconds apart; the post-export timestamp is a conservative capture-completion timestamp rather than the exact instant the last export byte arrived. Both complete exports contain 256 distinct IDs. [Post-cycle raw export](retention/node1-physical-cycle-2026-12-18.ndjson).

The [read-only journal scan](calibration/node1-physical-cycle-2026-12-18-journal.json) found **256 valid / zero invalid**, elapsed 24,150 ms. [Boot status](calibration/node1-physical-cycle-2026-12-18-boot.json), [actual portal access](calibration/node1-physical-cycle-2026-12-18-portal.json) and [capture hashes](calibration/node1-physical-cycle-2026-12-18-capture.json) preserve the evidence.

Cloud reporting succeeded after the new boot with synchronized time and expected calibration. During subsequent AP export/journal follow-up, requests began returning HTTP -1 despite continued strong Wi-Fi association. Samples continued committing locally and the pending count grew. Recovery observation and the final cloud checkpoint are recorded below; the retained-record pass must not be interpreted as proof of uninterrupted connectivity.

Remaining scope: blocked-router startup on this release, pending-data cut/rollback replication for Node 1, Nodes 2–4 release adoption, measured brownout, timed flash-write interruption and endurance. This normal power-cycle result does not replace those checks.


### Cloud transport regression found during follow-up

[Expanded UART errors](calibration/node1-physical-cycle-2026-12-18-tls-errors.json) identify `mbedtls_ssl_setup returned -0x7F00`, which the installed ESP32 SDK's `mbedtls/ssl.h` defines as `MBEDTLS_ERR_SSL_ALLOC_FAILED`. This is a TLS memory-allocation failure on the node; the radio stayed associated with zero setup clients and no paused station retries. The laptop could independently fetch the production HTTPS manifest. These observations do not prove a phone internet outage or database/authentication failure. The exact allocation/fragmentation cause has not yet been isolated.

After all startup-AP and retention captures were complete, USB `portal-close` was issued as a separate recovery intervention. [Recovery UART](calibration/node1-physical-cycle-2026-12-18-portal-close.json) shows setup closed with saved settings retained, followed by repeated heartbeat HTTP 200 without a reboot. Telemetry remained pending awaiting its existing exponential retry deadline; heartbeat recovery alone is not queue-drain proof. [Earlier retry window](calibration/node1-physical-cycle-2026-12-18-retry.json) and [pre-intervention Atlas checkpoint](calibration/node1-physical-cycle-2026-12-18-cloud.json) retain both stages.

This regression prevents claiming uninterrupted cloud reporting with the portal open or production acceptance from this check. No firmware change, filesystem erase, settings rewrite or rollback was performed during the verification. Setup closure was an explicit workaround after the actual automatic startup access was verified; it must not be described as unattended recovery.


Extended observation found that the recovered heartbeats were temporary: reporting stalled again with setup already inactive. Thus closing setup is not a durable fix and does not establish that the AP alone caused the allocation failure. The operator confirmed the hotspot phone could load webpages. The five first-boot sample IDs in the local post-cycle export were [independently found in Atlas](calibration/node1-physical-cycle-2026-12-18-fresh-events.json), with authoritative receipt timestamps; later pending samples are a separate backlog. The unsynchronized first sample has no invented capture time.


The [extended post-close retry window](calibration/node1-physical-cycle-2026-12-18-extended-retry.json) additionally records DNS lookup failures (`getaddrinfo() returns 202`) while Wi-Fi remains associated. That later failure window contains no captured `-0x7F00` messages; it must not be assigned the same proven cause as the earlier TLS allocation errors. The queue reached 51 locally pending samples. [Initial post-close observation](calibration/node1-physical-cycle-2026-12-18-post-close.json) also shows a successful unchanged-version manifest lookup between failures. A subsequent USB RTS restart was then issued as a separate maintenance recovery attempt, after preserving these results; it is not the operator's original power-cycle and does not change the pass/fail scope above.


The [maintenance restart observation](calibration/node1-physical-cycle-2026-12-18-maintenance-restart.json) reopened setup, rejoined the saved Wi-Fi and retained calibration and a local pending queue. At its final checkpoint the queue was **64**, with no successful cloud report yet in that boot. A hotspot-service restart (off ten seconds, then on with unchanged settings and USB power maintained) was requested from the operator to test recovery from persistent DNS failures. Its result remains pending. No claim of queue clearance, sustained cloud recovery or installation readiness is made. Keep power on while restoring connectivity; the local journal is bounded, not unlimited storage.


## Hotspot restart follow-up

After the operator confirmed the hotspot restart, [read-only USB observation](calibration/node1-hotspot-restart-2026-12-18.json) initially found no station address. The setup AP remained available and the queue reached 70. A laptop scan did not initially show Sensor Testing, but Node 1 later rejoined it automatically at `10.101.116.128`, without saving settings, opening another portal session or resetting the ESP32. Cloud heartbeat and telemetry HTTP 200 resumed, and the queue began falling. A 10-second telemetry transport timeout also occurred in this first window; initial reconnection alone does not prove that the backlog cleared.

The existing release, exact calibration coefficients and private network credentials were retained. Only status commands were sent over USB during this recovery observation. No firmware patch or additional power-cycle was issued. The hotspot's unchanged internet availability does not explain away the earlier separately captured TLS allocation error; that firmware/resource investigation remains open.


A [same-hotspot laptop probe](calibration/node1-hotspot-laptop-probe-2026-12-18.json) joined Sensor Testing temporarily, resolved the production hostname and fetched the public firmware manifest three times with HTTP 200. DNS took 0–15 ms; total HTTPS requests took 13,156, 6,282 and 5,813 ms. These timings include connection/TLS/response reading and are not direct API/Atlas latency measurements. The laptop returned to its original Wi-Fi and its temporary profile was deleted. Successful laptop requests establish a working route at those instants; they do not establish that the ESP32 had no DNS/allocation failures. One request exceeded the firmware's configured 10,000-ms cloud timeout, which warrants further slow-network investigation without claiming a proven common cause.


The [five-minute drain observation](calibration/node1-hotspot-drain-2026-12-18.json) recorded 59 successful telemetry HTTP 200 responses and seven telemetry HTTP -1 responses, with seven captured DNS lookup errors and no new `-0x7F00` allocation errors. Its pending count peaked at 76 and ended at 38, so its explicit queue-clear criterion was not met. [Example delayed events independently present in Atlas](calibration/node1-hotspot-backlog-events-2026-12-18.json) came from the pre-maintenance boot `30d382f9b0f7e2a7438bb4358a296b79`, demonstrating delivery of previously queued samples rather than only a fresh presence heartbeat. A further read-only observation continued because the backlog was actively falling; all earlier failure evidence is retained.


### Final recovery checkpoint

The [continued drain and stability observation](calibration/node1-hotspot-drain-followup-2026-12-18.json) passed: zero pending records was observed, followed by at least 60 seconds of fresh cloud status (cloud age below 15 seconds) and no more than two in-flight records. The actual final USB checkpoint was **zero pending**, Wi-Fi connected, setup still active and application confirmed. Exact firmware and saved calibration coefficients matched the original baseline throughout. No additional ESP32 reset, portal-close or settings write was issued in either hotspot-recovery observation.

An [independent Atlas checkpoint](calibration/node1-hotspot-cloud-2026-12-18.json) at **20:08:32.561 IST** reports boot `14aab26f8903aef4c63a6ed87d0727b2`, release `1b42219`, zero pending, 256 retained records in the preceding USB statuses, expected `n1-20261125-v1`, healthy sensor/storage and synchronized time. The presence mode is setup because the startup window remained open; that mode does not imply disconnected status. The cloud snapshot itself contains the selected fields only, not an independent export of all 256 local records.

This passes eventual hotspot reconnection/backlog recovery after the operator intervention, with a short observed stability window. It does not establish a fixed reconnect deadline, indefinite outage capacity, exact once-only delivery of every queued ID, endurance, or resolution of the earlier TLS allocation failure. Those failures remain archived and the allocation investigation remains open before production acceptance. The node can remain powered and reporting while that separate work continues.
