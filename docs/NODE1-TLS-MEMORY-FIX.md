**December20 follow-up:** [integrated harness repair and repeat acceptance](NODE1-HARNESS-ACCEPTANCE-2026-12-19.md) supersedes this earlier limited-check conclusion. V12 passed two isolated ten-cycle batches across restart, exact protected-record retention and final cloud/queue verification. Earlier failed candidates remain documented. Other nodes remain unchanged; physical brownout/write-interruption and endurance checks are outside this limited bench result.

# Node 1 TLS memory repair â€” December 18, 2026

Scope: Node 1 `esp32-d01de2f4e9d4`, COM5, ADXL345 SDA21/SCL22, existing calibration `n1-20261125-v1`. Other nodes and the stable fleet manifest must remain unchanged during acceptance. Source branch: `codex/node1-tls-memory-fix`. Do not merge firmware into main until fleet rollout is intended: its Actions workflow automatically publishes updates.

## Diagnosis and implementation

The first candidate replaced the recent-log endpoint's 32 KiB response allocation with bounded streaming, preserved reusable cloud TLS during portal reads, and added allocation diagnostics. Its actual hardware stress test failed: mbedTLS could not allocate 16,717 bytes, with 73,600 free internal byte-addressable bytes but a largest block of 18,420 bytes. Free RAM alone was misleading: the two TLS record buffers could not both fit fragmented heap. This failed candidate is retained as evidence, not a pass.

The second candidate reserves two SDK-sized TLS record buffers in static internal RAM. The standard mbedTLS allocator hook serves only allocations of that exact size from those buffers; other allocations continue using the SDK allocator. Slots are synchronized, zero-initialized on allocation, securely cleared before reuse, and counted. The pinned SDK buffer sizes are checked at compile time. Certificate validation, full TLS record capacity and OTA image integrity checks remain enabled. Cloud and OTA sessions remain serialized; cloud client resources are cleaned up before OTA.

New USB status fields: `freeInternal8bit`, `largestInternal8bit`, `allocationFailures`, `lastAllocationBytes`, `lastAllocationCaps`, `tlsRecordUses`, `tlsRecordMisses`, `tlsRecordsInUse`, `lastCloudEspError`, `lastCloudSocketError`. Allocation hooks never allocate or log. Pool exhaustion must be treated as a failed acceptance, not hidden with retries.

## Installation and operating procedure

Keep USB power stable and Sensor Testing on **2.4 GHz**. A scan during this work found it on 5 GHz/channel157; that separately prevented reconnection, and the operator changed compatibility settings. USB flashing itself also pauses reporting. Neither condition proves a TLS repair.

1. Save an acknowledged baseline with `scripts/capture-local-log.py`; retain its metadata and raw NDJSON privately under `work/`.
2. On the fix branch, build with `python scripts/build-node1-tls-canary.py --output .build/node1-tls-new`. Use the image hash printed in `canary.json`.
3. Run `python scripts/install-node1-canary.py --image .build/node1-tls-new/.pio/build/esp32dev/firmware.bin --sha256 IMAGE_SHA256 --known-good work/startup-portal-published/firmware.bin --baseline work/node1-tls-pre-install-log --output work/node1-tls-new-install`. The known-good image is pinned to published 1b42219. The installer checks Node 1 MAC, partitions and confirmed image, writes/verifies the inactive application, verifies unchanged boot/NVS staging metadata, then selects NEW. No filesystem erase is performed.
4. Observe USB boot health confirmation, expected calibration, setup AP and cloud recovery before testing. If BOOT is needed, stop and prompt the operator. If a USB operation fails, preserve its logs and report the failure; do not erase the chip.
5. Run `python scripts/test-node1-tls-portal.py --credentials PRIVATE_AP_JSON --version node1-tls-memory-canary-v2 --baseline work/node1-tls-pre-install-log --output work/node1-tls-new-stress --cycles 20`. Private AP JSON contains `ssid` and `password`; never commit it. The test temporarily joins the AP, restores laptop Wi-Fi, and never submits settings.
6. Verify complete full exports, repeated recent-log responses, OTA manifest TLS, client-abort recovery, exact protected record hashes, zero allocation/pool failures, journal integrity and subsequent cloud queue drainage. Repeat after a reboot. A short bench pass is not endurance certification.

Windows commands require the project's Python environment (`PYTHONPATH=.build/py`, `PLATFORMIO_CORE_DIR=.build/pio`) and installed PlatformIO/pyserial. Preserve boot/NVS backups and profiles outside Git. The candidate-only build guard inspects the prior stable OTA manifest but prevents that old release replacing the candidate; future different releases can still be processed normally.

## Checkpoints

V1 compiled and boot-confirmed, but failed stress acceptance. It was restored to the hash-verified original published app1, selection sequence6 VALID. V2 compiled: 84,028 bytes static RAM, 1,238,640-byte binary, SHA-256 `bbae8fbd02f5659c4186d55c31261915befdbc6510fa304cb413eea6105fbbd9`. Installation and acceptance outcomes are recorded below as observed. No production pass is implied by compilation alone.


## Observed V2 acceptance and retained incomplete attempts

V2 boot-confirmed on Node 1 in app0, sequence7 NEW followed by normal health confirmation, while confirmed published app1 was preserved. The installer verified the full new image, original known-good image and unchanged first64KiB staging metadata.

Twenty recent-log cycles completed with zero allocation failures/misses, and 22 record-buffer allocations were served from the reserve. The harness stopped on a connection-reset response immediately after intentionally abandoning a client read; its network restoration also failed. The original network in that attempt was a hidden profile; the laptop was subsequently connected explicitly to Airtel_2G. This attempt is retained as incomplete, not described as a fully passing harness.

A subsequent four-cycle attempt completed both full exports, all thirty tracked IDs byte-identical, and all common record payload hashes unchanged. Its post-abort request recovered with retries. It observed 42 reserve uses, zero reserve misses and zero allocation failures. That harness timed out awaiting a parseable journal response and failed Wi-Fi restoration. An independent read-only journal check then verified 256 valid, zero invalid, elapsed33,897ms, with healthy reporting and a zero-queue checkpoint. The laptop was explicitly restored to Airtel_2G. No unexplained test failures have been discarded.

Thus the targeted TLS allocation/record-continuity checks passed under the observed load; the combined end-to-end harness still has host/serial-restoration limitations and must not be called an unqualified pass. Evidence files under docs/calibration/node1-tls-* preserve these stages; raw compared exports are under docs/retention/. No new TLS -0x7F00 was observed on V2. Earlier V1 errors remain archived. A boot/recovery follow-up is recorded next. Endurance and fault-injection certification remain outside this short bench check.


The final USB-triggered restart retained V2, automatically reopened setup, rejoined saved Wi-Fi, preserved exact calibration and reached zero pending. It remained confirmed, with zero allocation failures and zero reserve misses. This was a USB/EN-style restart, not a measured power cut. No update was sent to Nodes 2–4. The firmware changes remain on the fix branch because merging them to main would automatically publish to the whole fleet. The final independent Atlas lookup failed with INVALID_ARGUMENT (expired connection/tool context); final recovery is established by USB HTTP-success/status evidence, not a fresh independent database query.

References: [Espressif memory-error guidance](https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/advanced-development/protocol/mbedtls-troubleshooting.html), [ESP-IDF HTTP client cleanup](https://docs.espressif.com/projects/esp-idf/en/v4.4.4/esp32/api-reference/protocols/esp_http_client.html).
