**Status: NOT fully accepted. Awaiting closure of background setup tabs before the final isolated rerun. Node 1 remains on its isolated candidate; no fleet rollout.**

# Node 1 harness acceptance â€” December 19, 2026

Scope: Node 1 only, esp32-d01de2f4e9d4 on COM5. Firmware remains on the isolated source branch; do not merge firmware to main while other nodes must remain unchanged.

## Harness changes

- UART parsing extracts only intact JSON objects, including those surrounded by unrelated log text. Damaged JSON is never invented. Journal scans pause periodic status commands, require a newly observed result and allow a bounded 90-second scan window.
- The laptop records its exact original interface, SSID and profile. It reconnects with bounded retries, verifies profile as well as SSID, removes its unique temporary profile and cannot return PASS if cleanup/reader checks fail.
- The temporary ESP32 AP profile is given automatic reconnect and highest priority only for the test. Deleting it restores the other profiles' relative order. GET retries retain connection resets, truncated transfers and route errors as evidence, rejoin the AP if necessary, and validate complete Content-Length before accepting data.
- Fresh-baseline mode captures current record IDs/hashes rather than treating normal rotation of yesterday's acknowledged records as data loss. Saved calibration remains checked against its prior reference.
- Hardware failures remain fatal. Allocation and TLS reserve failures are not ignored or reset by the harness. Five independent helper tests cover intact/corrupt UART frames, multiple objects, exact-profile restoration and bounded restoration failure.

## Results so far

The first revised 20-cycle run reached cycle14 then lost the laptop/AP connection; Node 1 remained cloud-connected and cleanup restored the original network. The following full-download retry was truncated. After those disconnects, the strict allocation check caught 139 failed general allocations (last4096 bytes) with zero TLS reserve misses. This was preserved and not passed.

After an explicit USB restart, a full20-cycle run passed every integrated check: page/settings, repeated recent logs, OTA manifest TLS probes, client abort and recovery, exact thirty-record retention, complete exports, journal256 valid/zero invalid, zero allocation failures, zero TLS misses and original network restoration. It lasted354 seconds. The journal scan took33,711ms. Before/after exports had255/238 records in common with the fresh baseline, all common payload hashes identical.

The post-reboot repeat then exposed another non-TLS allocation failure (2308 bytes), despite zero reserve misses and valid completed exports. Thus the clean run is not fleet acceptance. A Node 1-only diagnostic build is being used to identify the failed allocation caller and worker stack headroom before further tuning. Earlier incomplete attempts, resets and successful checks remain archived under docs/calibration/node1-harness-*. No other node or fleet manifest is modified.

## Commands

Run helper checks: `python scripts/test-node1-harness-support.py`.

With a fresh startup portal window, use `python scripts/test-node1-tls-portal.py --credentials PRIVATE_AP_JSON --version CURRENT_NODE1_CANDIDATE --baseline work/node1-tls-pre-install-log --fresh-baseline --output work/NEW_NODE1_TEST --cycles 20`.

Keep the phone hotspot at2.4GHz and USB connected. Leave the laptop Wi-Fi selection unchanged during the test; the harness temporarily joins setup and restores the original profile. Never commit private AP credentials, XML profiles, NVS or loader backups. An accepted test still does not certify measured brownout, interrupted flash writes or endurance.


## Call trace and additional memory correction

The diagnostic V3 reproduced 4KiB failures. Normalizing Xtensa return PCs and resolving them against the exact diagnostic ELF identified `heap_caps_malloc_default -> _malloc_r -> __smakebuf_r -> __srefill_r -> fread -> VFSFileImpl::read -> File::read`. This was newlib's implicit stdio read buffer, not exhaustion of the reserved TLS record buffers.

V4 configures committed-record readers with a128-byte stdio buffer before first read. Temporary-record writes use unbuffered stdio while retaining the existing fflush/fsync/fclose/atomic-rename durability procedure. The LittleFS cache remains in place. V3 measured minimum unused worker stacks of11,928 bytes (upload) and12,504 bytes (heartbeat) from16KiB allocations, so V4 uses12KiB per worker, returning8KiB to general heap while retaining more than7KiB of observed stack margin. The main-loop stack remains16KiB. Acceptance additionally fails if any observed stack margin drops below2KiB.

The failed-allocation hook stores a bounded caller trace without allocating or logging; the task stack and trace fields remain available in USB status. Tests still fail on any observed allocation failure or TLS pool miss. No failure counter is cleared by the test harness; any reboot is an explicit, documented maintenance step.


V4 completed19 cycles before the allocation gate failed on a2308-byte Wi-Fi receive request. The decoded trace was `wifi_malloc -> esf_buf_alloc_dynamic -> esf_buf_alloc -> wDev_IndicateFrame -> wDev_ProcessRxSucData`. TLS record misses remained zero. Original-network restoration also timed out when Airtel_2G was reported unavailable; a manual explicit reconnect was attempted and the actual resulting network was recorded before further work.

V5 therefore keeps the bounded file buffers and uses10KiB per network worker and12KiB for the main loop. V4 measured worst-case worker usage below4.5KiB and main usage about5.1KiB, leaving more than5KiB worker and7KiB main observed margin with the new allocations. Compared with the original three16KiB stacks, this returns16KiB total to general heap. Both log-stream paths enable TCP coalescing rather than forcing small-record packets immediately. No allocation, TLS, stack or cleanup acceptance gate is relaxed. Candidate build/install and both acceptance runs are recorded below as observed.


V5 completed20cycles with zero allocation failures and worker stack margins of5,816/6,392 bytes (main7,356). The abort request initially failed before a partial response was obtained; that setup path now uses bounded retries and verifies128 bytes actually read before claiming the abort. A second run without resetting eventually caught more2308-byte Wi-Fi RX allocations, so V5 was not promoted.

V6 adds a constrained b/g-only protocol mask on the local setup AP to avoid HT aggregate receive bursts competing for heap. The normal station/hotspot link retains its b/g/n configuration. USB status exposes `apProtocol`, and the V6 test requires mask3 while the portal is active. All memory, TLS, hash, journal, stack and cleanup gates remain strict. This is a Node1-only mitigation under test, not a fleet release.


V6's legacy-AP restriction did not remove RX pressure and was removed. V7 (awake-radio experiment) compiled but was not installed. V8 keeps normal b/g/n capabilities and disables power saving for this continuously powered logger, with higher idle radio power consumption. It wraps the supported `esp_wifi_init` configuration through the linker: six static RX buffers, eight dynamic RX buffers, eight TX buffers, four cached TX buffers and a four-frame RX block-ack window. The framework and crypto callbacks remain intact. The hardware status `wifiInitBounded=true` confirms that the configured init path ran. However V8 still failed under queued portal traffic and was not promoted.

V9 additionally bounds the WebServer listener backlog to one waiting TCP connection alongside its one active request, rather than retaining four waiting receive windows. Tests require the bounded-init flag, awake-radio state and backlog1. All original allocation-failure gates remain enforced.

### Build compatibility

`firmware/platformio.ini` now supplies `-Wl,--wrap=esp_wifi_init`. PlatformIO is the tested build path. The exported Arduino sketch deliberately stops compilation unless its explicit bounded-init configuration is selected; Arduino CLI requires both `compiler.cpp.extra_flags=-DFLEET_BOUNDED_WIFI_INIT=1` and `compiler.c.elf.extra_flags=-Wl,--wrap=esp_wifi_init`. The Arduino IDE/CLI path has not been independently uploaded in this acceptance session. Do not omit the linker option and silently build an unbounded configuration.

[Espressif's driver documentation](https://docs.espressif.com/projects/esp-idf/en/release-v4.4/esp32/api-guides/wifi.html) describes the dynamic Wi-Fi buffer heap use. Local SDK source and the actual failure caller traces were used for this node's diagnosis, rather than assuming all HTTP -1 errors had the same cause.


## Background browser load discovered before isolated rerun

A read-only Windows accessibility inspection found **seven open Brave tabs titled ESP32 setup**, including the active page for Node1/V9 at192.168.4.1. Each page executes periodic status/recent-log fetches. This uncontrolled background load was present alongside the automated requests, so earlier attempts cannot be interpreted as isolated harness trials. It is an observed confounder, not proof that every earlier TLS/file allocation error had that cause.

Two attempts to activate the window failed with `failed to activate captured window`; no UI input succeeded. The operator was asked to close only those setup tabs and keep USB/2.4GHz hotspot unchanged. A sanitized summary is archived in [background-tab evidence](calibration/node1-harness-background-tabs-2026-12-19.json). Unrelated browser titles, full accessibility trees and credentials are not published. The same strict acceptance gates will be used after an explicit fresh boot; historical failures remain in the record.


The final passive USB checkpoint while waiting found Node1/V9 confirmed, Wi-Fi connected, setup window inactive after expiry and a zero-pending checkpoint followed by one in-flight sample. It is reporting; this is not a full acceptance result. The operator tab-closure step remains pending.
