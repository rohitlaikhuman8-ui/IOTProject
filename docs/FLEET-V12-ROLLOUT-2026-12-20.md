# Sequential V12 update and bench checks

The operator authorized updating Nodes2–4 individually after [Node1 acceptance](NODE1-HARNESS-ACCEPTANCE-2026-12-19.md). Keep the stable fleet manifest unchanged while these USB installations and per-board tests are performed. A firmware merge to main publishes an OTA release, so this work stays on `codex/node1-tls-memory-fix` until sequential acceptance is complete.

| Board | Node ID | Expected calibration | Current checkpoint |
| --- | --- | --- | --- |
| Node1 | esp32-d01de2f4e9d4 | n1-20261125-v1 | Node1/V12 passed two ten-cycle batches across restart and final cloud checks |
| Node2 | esp32-7839a3f4e9d4 | n2-20261126-v2 | V13 controlled bench passed twice across restart, normal logging/Atlas verified; earlier uncontrolled-load failures remain open |
| Node3 | esp32-986aa3f4e9d4 | n3-20261126-v1 | Identified on COM8; sensor/calibration ready, isolated baseline captured; V13 staging in progress |
| Node4 | esp32-3013a5f4e9d4 | n4-20261126-v1 | Waiting for its individual USB session |

## Guarded tools

The existing `build-node1-tls-canary.py`, `install-node1-canary.py` and `test-node1-tls-portal.py` filenames remain for compatibility. They now accept `--node` for an explicitly registered target from `scripts/fleet_hardware.py`. Omitting it retains the historical Node1 default. Always supply it for Nodes2–4. The installer checks that target's exact MAC, confirmed image, expected saved calibration, partition layout, baseline identity/hash, preserved confirmed slot and unchanged boot/NVS metadata before activation. Following the missed Node2 sensor precondition below, it now also reads fresh USB status before entering the loader and refuses missing ADXL345, unavailable storage/network, disabled/mismatched calibration or an unconfirmed prior image. Unknown Node IDs are rejected. No filesystem format, credential replacement or recalibration is part of this update.

The candidate `fleet-harness-canary-v12` uses the exact production firmware source tested on Node1 (SHA256 `919fb91b8cfc75f7ab2e3e3065767656699cc51544f1b4672d66ae9954a903ec`). Only its build version and the canary diagnostic wording differ. The canary guard inspects the stable manifest with normal TLS without replacing the test image. Node identities are still derived from each board; credentials/calibration remain per-node. The fleet candidate image is1239408bytes, SHA256 `c46b49e4b649218a26f113fd8e48945e17c13b17da5fdbf2c551c74a54541604`.

`observe-fleet-node.py` records bounded USB observations in ignored `work/` directories. It checks identity and calibration before maintenance commands or a requested USB reset. `--version` additionally enforces the same allocation, TLS reserve and minimum2048-byte stack-margin gates. `--drain` requires a zero queue checkpoint followed by sixty seconds of cloud status under15seconds old with at most two pending records. AP credentials, when observed, are stored only in a separate private file; never publish that file or XML/flash/NVS backups.

## Per-node operating procedure

1. Connect only the selected board to the laptop data cable. Keep other nodes powered. Read USB status first; verify Node ID and saved calibration against the table. Stop on a mismatch. Keep Sensor Testing available on2.4GHz.
2. Capture a complete256-record acknowledged baseline and thirty protected IDs/hashes, restoring the laptop's exact original Wi-Fi profile and IPv4 subnet afterward. The capture tool now checks actual DHCP readiness and temporary-profile cleanup, using the same helpers as acceptance.
3. Build or reuse the exact verified fleet candidate. Supply the selected node to the installer along with its actual confirmed image/hash and its own baseline. Never use another node's baseline. Writes go only to the inactive application slot; verification precedes activation. Preserve the confirmed rollback image and local filesystem.
4. Observe startup portal reopening, saved-network reconnection, expected calibration, sensor/storage/time health, boot confirmation and queue recovery. If USB boot entry fails, report it immediately. A fully staged image can be resumed with `--verify-staged`, which skips application writes but retains full verification/activation gates. Ask for BOOT only if automatic entry cannot recover.
5. Run ten integrated portal/TLS cycles with complete page/settings/recent/full exports, telemetryHTTP200, manifest TLS, client-abort recovery, exact protected-record comparison, zero allocation/reserve failures and journal256valid/zero invalid. Require laptop-network restoration and temporary-profile removal.
6. Restart that board, verify identity/calibration/network/startup setup again, and repeat ten cycles using the same protected baseline. Do not replace the baseline to hide missing records. Then verify sustained queue clearance and confirm the same protected event IDs exactly once in Atlas.
7. Close only the test portal, retain settings and automatic startup-portal behavior, confirm normal cloud logging, archive sanitized evidence and update this table. Only then ask the operator to connect the next board.

Example Node2 commands (use new output directories for every attempt):

```powershell
python scripts/capture-local-log.py --port COM5 --node esp32-7839a3f4e9d4 --output work/NEW_NODE2_BASELINE
python scripts/build-node1-tls-canary.py --node esp32-7839a3f4e9d4 --version CANDIDATE_VERSION --output .build/NEW_FLEET_BUILD
python scripts/install-node1-canary.py --node esp32-7839a3f4e9d4 --port COM5 --image IMAGE_BIN --sha256 IMAGE_SHA256 --known-good CURRENT_CONFIRMED_BIN --known-good-sha256 CURRENT_CONFIRMED_SHA256 --baseline work/NEW_NODE2_BASELINE --output work/NEW_NODE2_INSTALL
python scripts/observe-fleet-node.py --node esp32-7839a3f4e9d4 --version CANDIDATE_VERSION --output work/NEW_NODE2_BOOT --seconds 135
python scripts/test-node1-tls-portal.py --node esp32-7839a3f4e9d4 --version CANDIDATE_VERSION --credentials PRIVATE_AP_JSON --baseline work/NEW_NODE2_BASELINE --output work/NEW_NODE2_BATCH1 --cycles 10 --manual-isolation
```

## Observed Node2 legacy-capture failures

The connected board identified as Node2, version `c0e1dc440b9b24d856098d845483aa49904e6a7e`, with the correct saved calibration, Wi-Fi connected and zero pending. The first pre-install capture hit HTTP503 on `/logs`; cleanup restored the laptop network. A second attempt encountered an HTTP connection timeout. These are incomplete baseline captures, not passed tests, and no firmware was written during either attempt.

The legacy `/logs` handler reserves a32KiB response buffer; the V12 fix replaces that allocation with streaming. For a legacy board whose recent endpoint cannot complete, `capture-local-log.py --full-export-only` captures the complete full log and chooses thirty timestamped records from it as protected IDs. It explicitly records that legacy `/logs` was not passed. It still requires an acknowledged baseline,256unique same-node records, exact HTTP length, saved calibration and full laptop-network cleanup. After installation, the ordinary V12 acceptance must test `/logs`; this option does not waive that test.

An immediate setup-Wi-Fi connection request also failed once while Windows had not yet joined the newly opened AP. The capture now follows acceptance's bounded connection retries, automatic temporary-profile reconnect and priority, and rechecks/renews DHCP after a transport failure. The next complete full-export-only capture passed:256unique same-node records, thirty protected timestamped IDs, zero pending before export, matching calibration, exact HTTP length, original profile/subnet restored and temporary profile removed. That baseline is used for installation and both integrated batches, so its protected records must survive the firmware change and the later restart. The installer then verified Node2's exact MAC/layout and confirmed c0 image before beginning inactive-slot writes.

These are limited bench checks. Measured brownout, actual interruption during flash writes, long endurance and complete OTA binary-download/rollback checks remain separate from this rollout.

## Node2 sensor blocker and protective rollback

The first V12 installation verified the complete staged image, preserved the confirmed c0 slot, and verified unchanged boot/NVS/partition metadata before selecting the candidate. USB download entry succeeded without operator BOOT input. V12 opened its startup AP, joined saved Wi-Fi and uploaded heartbeats with zero observed allocation/reserve failures, but never confirmed healthy boot because `sensorAddress=0`.

Inspection of the pre-install baseline showed the same missing sensor on c0: the sensor issue preceded this flash and should have blocked staging. That precondition was missed. The installer now requires a fresh, same-node USB status with detected ADXL345 address0x53or0x1D, healthy storage/network, confirmed current image and enabled expected calibration before any loader operation. The integrated harness also rejects missing sensor/storage, and the drain observer cannot pass on fresh heartbeats alone when no sensor is detected. Eleven helper tests pass, including installation rejection for missing sensor, wrong node, unavailable storage/network and unconfirmed firmware.

The candidate was left unconfirmed; boot-health protection returned the board to `c0e1dc440b9b24d856098d845483aa49904e6a7e`. A fresh USB checkpoint confirmed c0, correct calibration, healthy Wi-Fi/storage and no pending records. The operator checked wiring; a subsequent explicit restart still showed sensor address0. A second request asks for power-off reseating at both ends of SDA→GPIO21, SCL→GPIO22, VCC→3V3 and GND→GND, followed by reconnecting USB. Do not change wiring while powered. Do not bypass boot confirmation or reinstall while the sensor remains absent.

At this checkpoint Node2 had **not** passed V12 acceptance. A zero pending queue did not prove new acceleration samples: heartbeats could report while the sensor was unavailable. Nodes3–4 remained untouched while this physical blocker was resolved. The repair and subsequent controlled V13 results are recorded below; the failed V12 results remain unchanged.

### Sensor repair and staged-image retry

The operator powered off/reseated the four connections and reconnected USB. Fresh c0 status then detected the ADXL345 at83decimal (`0x53`), retained the expected calibration, resumed acceleration uploads and reached zero pending. The newly added live installation preflight passed. `--verify-staged` then verified the same complete V12 image and preserved confirmed c0 slot, verified unchanged metadata, and reactivated V12 without rewriting application chunks. Boot observation starts immediately after activation to capture startup status and private setup credentials. The original protected baseline is retained for the upcoming checks.

Archived observations: [pre-install baseline metadata](acceptance/node2-v12-2026-12-20/baseline.json), [complete baseline](acceptance/node2-v12-2026-12-20/baseline.ndjson), [legacy recent-endpoint failure](acceptance/node2-v12-2026-12-20/capture-503.json), [legacy transport timeout](acceptance/node2-v12-2026-12-20/capture-timeout.json), [initial join failure](acceptance/node2-v12-2026-12-20/capture-join-failed.json), [initial verified install](acceptance/node2-v12-2026-12-20/install.json), [failed health confirmation](acceptance/node2-v12-2026-12-20/boot-health-failed.json), [confirmed rollback](acceptance/node2-v12-2026-12-20/rollback-check.json), and [first wiring-check restart](acceptance/node2-v12-2026-12-20/sensor-rescan.json).

### V12 integrated tests and open journal discrepancy

After repair, V12 boot-confirmed, detected the ADXL345 at0x53, retained calibration and resumed new sample uploads. Atlas independently reported ready sensor/storage, synchronized time and zero pending. The first ten-cycle integrated batch passed all portal/TLS, telemetry, client-abort, exact protected-record, journal and laptop-cleanup gates with zero allocation failures or TLS reserve misses.

After an explicit restart, startup setup reopened, the sensor/network recovered and the queue cleared. The second batch completed all ten cycles, client-abort recovery and both complete exports, retaining the same thirty pre-install record IDs and bytes. Memory gates remained zero and stack margins stayed above2048bytes. However, its final journal scan reported256records,255valid and1invalid, so the run failed. The complete after-export immediately before that scan had256valid JSON records. A separate later journal check found256valid/zero invalid. This does not explain or erase the failed scan; acceptance remains incomplete.

The [retention proof](acceptance/node2-v12-2026-12-20/retention-proof.json) independently re-parses the baseline and both after-exports and verifies all thirty protected payload hashes. It explicitly marks overall acceptance false. See [first passing batch](acceptance/node2-v12-2026-12-20/batch1.json), [failed repeat](acceptance/node2-v12-2026-12-20/batch2-failed.json), [repeat after-export](acceptance/node2-v12-2026-12-20/batch2-after.ndjson) and [separate journal recheck](acceptance/node2-v12-2026-12-20/journal-recheck.json).

`--storage-diagnostics` on the candidate builder instruments only its generated test source, leaving `firmware/src/main.cpp` unchanged. It reports up to four failed journal paths/indexes, expected/file/read/line byte counts, and the read or JSON-parse reason. It does not reclassify failed records as valid. The diagnostic image `fleet-storage-diagnostic-v13` is1240880bytes, SHA256 `2f375020909d976a7cd673ff116622d962d28b418e2d143f36dcf4ea1e971a8b`. It is being installed only on Node2 to identify the discrepancy; it is not an accepted fleet release. The confirmed V12 image is preserved as the current rollback slot. Nodes1/3/4 and the shared manifest remain unchanged.

### Background setup tabs and paused isolated rerun

The diagnostic image installed and boot-confirmed with the sensor detected and calibration intact. Its first load attempt failed after three cycles with ten general allocation failures, last2308bytes/capabilities6144; the exact diagnostic ELF resolved the caller chain to Wi-Fi RX allocation (`wifi_malloc -> esf_buf_alloc_dynamic -> esf_buf_alloc -> wDev_IndicateFrame -> wDev_ProcessRxSucData`). TLS reserve misses remained zero. The test failed and restored laptop Wi-Fi.

A Windows accessibility inspection found three ESP32 setup tabs in Brave. Each setup page periodically requests status/recent logs, creating uncontrolled traffic alongside the harness. Only those three tabs were closed; an immediate inspection showed zero remaining setup tabs. This is an observed confounder, not proof of the journal discrepancy's cause.

`--wait-for-isolation` now pauses the integrated harness after AP association and verified DHCP routing. It writes `network-ready.json` in the new private output directory and waits up to120seconds for `browser-isolated.json`, containing the same `nodeId`, `remainingSetupTabs: 0` and a current `confirmedEpoch`. This is a test-readiness marker, not user approval. It may be written only after observing that no ESP32 setup tabs remain following the AP join. All memory, record and cleanup gates remain enforced. Do not disable Windows captive-portal behavior globally or claim isolation based only on a check before switching networks.

An explicit maintenance restart was performed after tab closure; the previous allocation failures remain archived. The subsequent run reached its isolation gate, but Computer Use reported that the operator pressed physical Escape. Browser control stopped immediately and no readiness marker was written. The harness timed out as incomplete, restored the original Wi-Fi profile/subnet and removed its temporary profile. No stress cycles or successful acceptance are claimed for that run.

That USB checkpoint showed Node2 running confirmed `fleet-storage-diagnostic-v13`, ADXL345 address83, Wi-Fi connected, zero allocation failures/TLS reserve misses since the explicit restart, fresh cloud status and the expected calibration. It was a reporting checkpoint, not acceptance. The subsequent manually isolated runs and their scope are recorded below.

Evidence: [diagnostic build](acceptance/node2-v12-2026-12-20/diagnostic-build.json), [verified diagnostic install](acceptance/node2-v12-2026-12-20/diagnostic-install.json), [diagnostic boot](acceptance/node2-v12-2026-12-20/diagnostic-boot.json), [failed load](acceptance/node2-v12-2026-12-20/diagnostic-load-failed.json), [browser inspection summary](acceptance/node2-v12-2026-12-20/browser-isolation.json), [explicit restart](acceptance/node2-v12-2026-12-20/isolated-reset.json), and [unverified isolation outcome](acceptance/node2-v12-2026-12-20/isolation-not-verified.json).

### Operator-controlled browser isolation

The operator requested manual browser actions instead of automation; no further browser control is used. `--manual-isolation` displays a local Tk window after the laptop joins setup. The operator closes every ESP32 setup tab (including any Windows opens automatically), leaves Wi-Fi/USB unchanged, and clicks **Continue**. This writes the readiness marker with `confirmationSource` identifying the operator's click. **Cancel**, closing the prompt, a120-second timeout or a failed UART gate stops the test and restores the laptop network. Chat may temporarily lose connectivity on the no-Internet setup AP, so the local prompt does not depend on a chat reply.

The first local prompt timed out without confirmation; no cycles ran, and cleanup passed. The operator then confirmed the window was visible and was ready for retry. The next run received the local Continue click and passed all ten cycles in245seconds, with exact protected-record hashes, complete exports, client-abort recovery, manifest TLS/telemetry, journal256valid/zero invalid, zero allocation failures/reserve misses and restored original Wi-Fi. Minimum observed stack margins were3244/3724/4312bytes. A fresh protected baseline was captured for these diagnostic tests because the earlier lengthy investigation allows normal rotation of acknowledged records; the original pre-update thirty-record proof remains preserved separately.

A restart repeat now carries this new baseline unchanged. These controlled observations do not prove the cause of the earlier one-record journal discrepancy or certify behavior under uncontrolled multi-page load; those failed results remain open for that broader scenario. For current Node2 use `CANDIDATE_VERSION=fleet-storage-diagnostic-v13`, its exact diagnostic image/hash above, and retain `--storage-diagnostics` when reproducing the generated build. Do not substitute the earlier V12 version or hash.

### Node2 final controlled bench result

The second manually isolated ten-cycle batch passed after an explicit restart, carrying the same thirty protected IDs/hashes unchanged. Both batches passed complete portal responses, OTA manifest TLS, telemetryHTTP200, partial-response client abort/recovery, journal256valid/zero invalid, zero observed general allocation failures and zero TLS reserve misses. The minimum observed stacks remained above2048bytes. Both local prompts were confirmed by the operator, and both runs restored laptop Wi-Fi and removed their temporary profiles.

The test portal was closed without changing saved settings. Final USB observation passed the zero-pending checkpoint plus sixty seconds of fresh cloud status with at most two in-flight records. Atlas at19:46:44IST showed `running`, zero pending,256local records, ready sensor/storage, synchronized time and calibration `n2-20261126-v2`. A read-only query found every one of the same thirty protected IDs exactly once. Node2 is left on confirmed `fleet-storage-diagnostic-v13` and logging normally.

This completes the **controlled isolated bench procedure** for Node2. It does not close the earlier overloaded/multi-page journal discrepancy or certify uncontrolled portal load, physical brownout/write interruption, endurance or full OTA binary-download/rollback. Those limitations remain separate from the successful controlled runs. Node3 proceeds only after this checkpoint. Source `firmware/src/main.cpp` remains the Node1-tested base; Node2's generated image adds bounded journal-failure details only.

Evidence: [controlled batch1](acceptance/node2-v12-2026-12-20/controlled-batch1.json), [controlled batch2](acceptance/node2-v12-2026-12-20/controlled-batch2.json), [protected-record proof](acceptance/node2-v12-2026-12-20/controlled-retention-proof.json), [final cloud observation](acceptance/node2-v12-2026-12-20/controlled-final-cloud.json), [final Atlas state](acceptance/node2-v12-2026-12-20/controlled-final-atlas.json) and [thirty unique Atlas matches](acceptance/node2-v12-2026-12-20/controlled-atlas-events.json).

## Node3 identification and baseline

With several boards connected, COM5 remained Node2. The target-specific observer stopped on identity mismatch without issuing a maintenance command. Read-only identification then found Node1 on COM6 and Node3 on COM8. Node3 was running `1b42219bcad75930aef5550f9c83df82add388cf`, with ADXL345 address83, expected calibration `n3-20261126-v1`, healthy Wi-Fi/storage and zero pending. All subsequent Node3 commands explicitly use COM8.

The first legacy baseline download was incomplete (19,165bytes received,89,500more expected), so it was rejected and no flash write followed. Capture now retries truncated HTTP responses with the same bounded route/DHCP checks as acceptance, and supports `--manual-isolation` through the shared local prompt. The next operator-isolated full-export baseline passed:256unique records, thirty protected timestamped IDs, acknowledged checkpoint, exact HTTP length, restored laptop network and removed temporary profile. The confirmed published1b image SHA256 is `5b4bef9684908a5085a9e23f904b2fc8207ea36a3c9031b215822f7c15cf6647`; this is the expected current image for Node3 staging.
