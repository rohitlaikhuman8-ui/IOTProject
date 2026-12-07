# Firmware and OTA

## Build configuration

| Component | Version or target |
| --- | --- |
| PlatformIO Core | 6.1.18 in GitHub Actions |
| Espressif32 platform | 6.10.0 |
| Framework | Arduino ESP32 2.0.17 family supplied by the platform |
| Board | Classic `esp32dev`, 4 MB flash |
| ArduinoJson | 7.3.1 |
| Filesystem | LittleFS |
| Serial baud | 115200 |

Local builds use version `usb-dev`. The release workflow generates a Git-ignored header containing the exact commit SHA.

## Source responsibilities

The [startup setup-portal update](STARTUP-SETUP-PORTAL.md) requests an explicit 15-minute AP on every boot, supporting boards without a touch pad. Its first saved-network probe starts immediately in AP+STA mode; normal offline-client stabilization/fallback scheduling remains available. Firmware publication does not establish physical fleet adoption; the linked record distinguishes build/release verification from the pending hardware check.

| Function | Responsibility |
| --- | --- |
| `setup()` | Identity, NVS, filesystem, portal routes, rollback state |
| `loop()` | Watchdog, touch, acquisition, local sampling, portal and Wi-Fi |
| `fleetUpload` task | Telemetry retries and OTA, with its own watchdog subscription |
| `fleetStatus` task | Independent heartbeat scheduling and watchdog subscription |
| `saveSettings()` | Validate and persist one configuration record |
| `decodeCalibration()` / `persistCalibration()` | Validate Node ID and finite per-axis bounds; save a separate calibration NVS record |
| `readRawAcceleration()` / `readAcceleration()` | Read sensor units; apply immutable boot-loaded bias/scale to corrected acquisition |
| `saveSample()` | Create and commit a local telemetry record |
| `scanLog()` | Rebuild filename index at boot, then select pending/acknowledged records in RAM |
| `uploadOne()` | Upload one event and record local acknowledgment |
| `startPortal()` | Start temporary AP and captive DNS |
| `exportLog()` | Stream local committed records |
| `diagnoseStorage()` | Validate retained JSON and measure read latency without opening the AP |
| `closePortal()` | Close AP/DNS/server while retaining NVS settings and station Wi-Fi |
| `checkOta()` | Fetch manifest and verify the new application |

Per-axis calibration is stored separately from network settings and survives application-only USB/OTA updates. Missing/invalid calibration uses identity defaults; older firmware ignores the saved key. New telemetry records carry the active revision. Calibration changes take effect across a reboot to avoid mixing coefficients within one running acquisition session. See [the full calibration procedure](CALIBRATION.md).

## Timing

Production release **`c0e1dc4`** adds valid-IPv4 readiness and protected AP-only periods with bounded station probes. It is verified on all four nodes through OTA, including Node 4's automatic retry after an incomplete download. See [fallback AP validation and release evidence](FALLBACK-AP-AVAILABILITY.md).

- Touch activates setup after four continuous seconds.
- The AP expires after 15 minutes and accepts one client.
- From `d05bb40`, an automatically opened fallback AP closes after fifteen seconds of continuous Wi-Fi recovery plus a fresh cloud success since reconnecting. AP-client association, explicit USB setup or a touch hold preserves manual setup instead. Recovery timers reset on disconnect; restart/OTA activity defers auto-close. See [implementation validation](PORTAL-RECOVERY-FIX.md).
- Outside setup, Wi-Fi retries start approximately every 30 seconds. Offline setup uses sixty-second AP-only periods with fifteen-second saved-network probes; connected setup clients pause those probes until they leave. Wi-Fi/cloud readiness requires a valid station IPv4 address, not association alone.
- Upload failures retry from five seconds to five minutes with jitter.
- The first OTA check is scheduled around 60–120 seconds after boot.
- Successful OTA checks schedule the next check after 15 minutes plus up to 30 seconds of jitter.
- Failed OTA checks retry after two minutes plus up to 30 seconds of jitter.
- The task watchdog timeout is 45 seconds.
- The loop task stack is explicitly 16 KiB. OTA manifest and transfer buffers are heap-allocated to leave stack space for TLS.
- Hardware brownout detection is enabled by the board framework.

An independent status task reports presence while the upload task handles telemetry and OTA. The main loop services the sensor, touch and portal. Filesystem operations are mutex protected. Cloud POSTs use the ESP-IDF HTTP client with bounded timeouts, and OTA uses the pinned Arduino transport.

Cloud POSTs share a mutex-protected persistent HTTPS client, changing only the request path and payload between telemetry and heartbeat. Failed transports are discarded for retry. Cold connections allow ten seconds. OTA handshakes may wait up to fifteen seconds for the same transport budget, instead of failing while a cloud handshake is active. Before downloading, the upload task reports `updating` and releases cloud TLS state. The heartbeat task defers during OTA, including requests already waiting for the mutex, so cloud TLS cannot compete with the download and flash buffers. Sensor acquisition and local logging continue. Reporting resumes after failure or reboot. A sufficiently slow update can cross the dashboard's 90-second online threshold; Last seen remains authoritative. Idle cloud TLS state is also released before memory-intensive portal logs. The `ota-check` serial command schedules a check without changing credentials or bypassing manifest/image validation. Serial reports download progress every 128 KiB and identifies allocation, transfer, length and validation failures.

This follows the [ESP-IDF persistent-connection API](https://docs.espressif.com/projects/esp-idf/en/v4.4.4/esp32/api-reference/protocols/esp_http_client.html#persistent-connections). Server Date can bootstrap an unset clock. Once time is plausible, only replies completed in under one second may correct it, preventing a delayed response from pulling a synchronized clock backward. Server receive timestamps in Atlas remain authoritative.

## Persistence

The device writes a complete event to `/littlefs/new.tmp`, flushes, syncs, closes, and renames it to a `p-<20-digit sequence>` file for a sample or `m-<20-digit sequence>` for movement. After a 2xx acknowledgment, it renames that file to `s-<sequence>` in the same directory. Pending movement is selected ahead of ordinary samples. A mutex-protected RAM index is rebuilt from committed filenames on each boot and updated after successful file changes.

Storage schema 2 distributes these filenames across `/log0` through `/log7`, selected by sequence modulo eight. This bounds each directory to roughly 32 records at the 256-record limit. On first boot, legacy root records are moved by atomic rename without changing content, sequence or acknowledgment state. Interrupted migration is resumed by scanning both layouts; failed moves and collisions preserve the original file. No formatting is used for migration.

OTA manifests for this revision must include `storageSchema: 2`. Older updaters can install this revision, but the new updater rejects manifests lacking the compatible schema. This prevents automatic downgrade to old firmware that ignores the new directories. A rollback must retain schema-2 storage support. The three-minute boot-health window starts after setup and migration finish.

Up to 256 records are retained. Acknowledged history is reclaimed first. An all-pending log skips new samples. An interrupted temporary file is ignored on restart. NVS namespace `fleet` stores `config` and the previously attempted OTA version.

Committed records are read in bounded blocks of at most 1024 bytes. The portal renders at most 30 recent records without retaining 30 parsed JSON documents simultaneously. The RAM index also tracks file sizes, allowing full-log export to send a Content-Length header immediately and stream each record using bulk reads/writes. During the handler, main-loop logging/reclamation pauses and workers may only rename acknowledgment markers, so the indexed record contents and sizes remain stable. Filesystem locks are released between records. Disconnected clients, short writes or a three-minute transfer deadline stop delivery without changing history. Old temporary export files are removed on boot.

Portal status/log polling waits for each request cycle to finish before scheduling the next one. This avoids overlapping requests when a flash operation or a slow client delays a response.

The recent-log response reserves bounded output space while holding the TLS budget mutex. A failed reservation or a busy update returns 503 for retry instead of emitting incomplete JSON. Sorting uses filename indices rather than a duplicate string list.

## OTA release procedure

The release workflow runs for firmware or release-workflow changes pushed to `main`. The initial project push qualifies. Documentation-only commits do not publish firmware.

1. Checkout the commit and install pinned PlatformIO.
2. Generate the version header with the commit SHA.
3. Build the application.
4. Calculate SHA-256 and byte count.
5. Publish `esp32dev-<sha>.bin` under tag `fleet-<sha>`.
6. Publish or replace `manifest.json` under stable tag `firmware-latest`.

A rerun reuses an already published commit-specific binary. The workflow uses GitHub's `GITHUB_TOKEN` with `contents: write`. Actions must be enabled and permitted to create releases.

Example manifest, with placeholders and illustrative size:

```json
{
  "board": "esp32dev",
  "storageSchema": 2,
  "version": "<40-character commit SHA>",
  "url": "https://github.com/rohitlaikhuman8-ui/IOTProject/releases/download/fleet-<sha>/esp32dev-<sha>.bin",
  "sha256": "<64-character SHA-256>",
  "size": 1111376
}
```

Provision this stable URL on nodes:

```text
https://github.com/rohitlaikhuman8-ui/IOTProject/releases/download/firmware-latest/manifest.json
```

Public release assets download without a GitHub credential on devices.

GitHub asset redirects include long signed URLs. The download path permits verified HTTPS redirect URLs up to 4096 characters, while operator-configured origins and manifest URLs retain the shorter configuration limit. Every redirect is still certificate verified.

## Inspect a release

Open the GitHub Actions run and inspect the build and publish steps. After completion, verify the published asset locally:

```powershell
$manifestUrl = 'https://github.com/rohitlaikhuman8-ui/IOTProject/releases/download/firmware-latest/manifest.json'
$manifest = Invoke-RestMethod $manifestUrl
$manifest | Format-List
Invoke-WebRequest $manifest.url -OutFile firmware-release.bin
$hash = (Get-FileHash firmware-release.bin -Algorithm SHA256).Hash.ToLowerInvariant()
if ($hash -ne $manifest.sha256) { throw 'Firmware hash mismatch' }
if ((Get-Item firmware-release.bin).Length -ne $manifest.size) { throw 'Firmware length mismatch' }
```

Compare the dashboard firmware prefixes to the release SHA after a node update window.

## Device update and confirmation

The firmware follows at most five verified HTTPS redirect hops. It rejects the wrong board, unchanged version, a previously attempted failed version, incorrect length, or incorrect hash. It writes the inactive application slot and selects it only after a complete validated download.

Each TCP connection allows 15 seconds and each TLS handshake 12 seconds. Failed connections log hostname, resolved IP, elapsed time and free heap. Certificate verification remains mandatory on every redirect.

Each valid manifest prints its advertised version and the running version, making stale channel responses visible without changing configuration.

## Vercel firmware origin

Networks that cannot reach GitHub release-asset hosts can use `https://esp32-fleet-iot-project3.vercel.app/v1/firmware` as the node's OTA manifest URL. GitHub Actions still publishes the commit image and stable manifest. The Vercel route reads that fixed repository's manifest, validates its board/schema/version/size/origin, and advertises a same-origin binary URL pinned by commit, SHA-256 and length. It downloads at most one OTA slot's worth of bytes and checks the hash before responding. The ESP32 independently validates the image again over verified HTTPS. No arbitrary upstream URL is accepted.

The manifest is not cached; its upstream query changes each minute to bound stale redirect responses. Binary references are immutable and publicly cacheable. Firmware is already public on GitHub, so this endpoint is public too; it exposes no Wi-Fi, dashboard, database or node credentials. This adds Vercel transfer/function usage and depends on Vercel reaching GitHub. Upstream failures return 502 with a retry hint; the running firmware and local history remain intact. Node ingestion and dashboard authentication are unchanged.

Run `node scripts/test-firmware-origin.cjs` after installing dashboard dependencies to check invalid references, fixed-origin enforcement, payload limits, hash failures and binary delivery.

The download accepts partial stream reads, writes and hashes exactly the bytes received, and tolerates temporary zero-byte reads while the connection remains open. It aborts after 30 seconds without data or a ten-minute total download deadline. Wi-Fi modem sleep is disabled during OTA and its previous mode is restored after a failed or unchanged-version check; reboot restores normal initialization after success. A closed connection, write failure or incomplete image keeps the existing application selected. The watchdog is serviced during transfer waits.

OTA requests use HTTP/1.0. Origins may close the response instead of supplying Content-Length. Unknown-length manifests are read into the same bounded 2 KiB buffer; unknown-length binaries are limited to the validated manifest size and one application slot. A supplied length must match. Exact received length, SHA-256 and complete-image validation are still required before boot selection. This supports Vercel Function responses without accepting an unbounded download.

Manifest and image reads use available TLS bytes in bulk instead of the framework's byte-at-a-time `Stream::readBytes()`. Manifest reads have a 15-second total/5-second idle bound. Image reads retain the 30-second idle/ten-minute total bound. All waits service the watchdog and yield; image writes yield briefly so sensor/status tasks can run.

A pending boot checks readable storage, the sensor identity, Wi-Fi, plausible time, and a successful cloud heartbeat. It confirms after at least 20 seconds. If conditions remain unmet after three minutes, it requests rollback. Reset before confirmation can also cause bootloader rollback.

The cloud heartbeat uses an acknowledged Atlas status write. This health check still does not verify sensor calibration or every device operation. Verify failed-image rollback on the exact board and bootloader being used.

## Rollback

For a confirmed faulty release, create a new commit that reverts it:

```powershell
git switch -c fix/revert-firmware
git revert <bad-firmware-commit>
git push -u origin fix/revert-firmware
```

Review and merge to publish a distinct SHA. A failed attempted version is suppressed locally, so publishing a corrected new SHA provides recovery.

USB recovery should export logs first when possible and upload only the application. Keep the partition layout unchanged to preserve NVS and LittleFS.

OTA updates the application image. Changes to the bootloader, partition layout, hardware family, Secure Boot, or flash encryption need a separate compatibility procedure.
