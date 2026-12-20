**December20 result: Node1/V12 passed two integrated ten-cycle batches across a USB-triggered restart, followed by queue/cloud verification. Earlier failed candidates remain documented. This is limited Node1 bench acceptance; no fleet rollout.**

# Node 1 harness acceptance â€” December 19, 2026

Scope: Node 1 only, esp32-d01de2f4e9d4 on COM5. Firmware remains on the isolated source branch; do not merge firmware to main while other nodes must remain unchanged.

## Harness changes

- UART parsing extracts only intact JSON objects, including those surrounded by unrelated log text. Damaged JSON is never invented. Journal scans pause periodic status commands, require a newly observed result and allow a bounded 90-second scan window.
- The laptop records its exact original interface, SSID and profile. It reconnects with bounded retries, verifies profile as well as SSID, removes its unique temporary profile and cannot return PASS if cleanup/reader checks fail.
- The temporary ESP32 AP profile is given automatic reconnect and highest priority only for the test. Deleting it restores the other profiles' relative order. GET retries retain connection resets, truncated transfers and route errors as evidence, rejoin the AP if necessary, and validate complete Content-Length before accepting data.
- Fresh-baseline mode captures current record IDs/hashes rather than treating normal rotation of yesterday's acknowledged records as data loss. Saved calibration remains checked against its prior reference.
- Hardware failures remain fatal. Allocation and TLS reserve failures are not ignored or reset by the harness. Eight independent helper tests cover intact/corrupt UART frames, multiple objects, exact-profile restoration, bounded restoration failure and DHCP subnet readiness/recovery.

## Results so far

The first revised 20-cycle run reached cycle14 then lost the laptop/AP connection; Node 1 remained cloud-connected and cleanup restored the original network. The following full-download retry was truncated. After those disconnects, the strict allocation check caught 139 failed general allocations (last4096 bytes) with zero TLS reserve misses. This was preserved and not passed.

After an explicit USB restart, a full20-cycle run passed every integrated check: page/settings, repeated recent logs, OTA manifest TLS probes, client abort and recovery, exact thirty-record retention, complete exports, journal256 valid/zero invalid, zero allocation failures, zero TLS misses and original network restoration. It lasted354 seconds. The journal scan took33,711ms. Before/after exports had255/238 records in common with the fresh baseline, all common payload hashes identical.

The post-reboot repeat then exposed another non-TLS allocation failure (2308 bytes), despite zero reserve misses and valid completed exports. Thus the clean run is not fleet acceptance. A Node 1-only diagnostic build is being used to identify the failed allocation caller and worker stack headroom before further tuning. Earlier incomplete attempts, resets and successful checks remain archived under docs/calibration/node1-harness-*. No other node or fleet manifest is modified.

## Commands

Run helper checks: `python scripts/test-node1-harness-support.py`.

With a fresh startup portal window and confirmed saved-network connection, use `python scripts/test-node1-tls-portal.py --credentials PRIVATE_AP_JSON --version CURRENT_NODE1_CANDIDATE --baseline work/node1-tls-pre-install-log --fresh-baseline --output work/NEW_NODE1_TEST --cycles 10`. Repeat in a separate fresh setup window, carrying the first batch's baseline IDs and hashes into the second batch instead of replacing them. A single twenty-cycle run can exceed the fifteen-minute setup window and cannot be counted as a completed test.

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

### Experimental build compatibility (superseded December20)

The V8–V11 experiments supplied `-Wl,--wrap=esp_wifi_init`. Their exported Arduino sketch blocked compilation unless the explicit bounded-init configuration was selected. Those experiments were rejected, and the current restored V5 source uses the normal build configuration without the wrapper or compile guard. The Arduino IDE/CLI path has not been independently uploaded in this acceptance session.

[Espressif's driver documentation](https://docs.espressif.com/projects/esp-idf/en/release-v4.4/esp32/api-guides/wifi.html) describes the dynamic Wi-Fi buffer heap use. Local SDK source and the actual failure caller traces were used for this node's diagnosis, rather than assuming all HTTP -1 errors had the same cause.


## Background browser load discovered before isolated rerun

A read-only Windows accessibility inspection found **seven open Brave tabs titled ESP32 setup**, including the active page for Node1/V9 at192.168.4.1. Each page executes periodic status/recent-log fetches. This uncontrolled background load was present alongside the automated requests, so earlier attempts cannot be interpreted as isolated harness trials. It is an observed confounder, not proof that every earlier TLS/file allocation error had that cause.

Two attempts to activate the window failed with `failed to activate captured window`; no UI input succeeded. The operator was asked to close only those setup tabs and keep USB/2.4GHz hotspot unchanged. A sanitized summary is archived in [background-tab evidence](calibration/node1-harness-background-tabs-2026-12-19.json). Unrelated browser titles, full accessibility trees and credentials are not published. The same strict acceptance gates will be used after an explicit fresh boot; historical failures remain in the record.


The final passive USB checkpoint while waiting found Node1/V9 confirmed, Wi-Fi connected, setup window inactive after expiry and a zero-pending checkpoint followed by one in-flight sample. It is reporting; this is not a full acceptance result. The operator tab-closure step remains pending.


## Operator-confirmed isolated continuation

The operator confirmed all setup tabs closed. V9 reconnected automatically on its scheduled probe and cleared its queue. The next isolated run completed18 cycles with zero allocation failures and zero reserve misses, but the15-minute setup window expired before the remaining steps. It exited failed/incomplete, retaining the observed expiration. The test default is now10cycles per setup window; acceptance uses two batches totaling20cycles and carries one protected record set across the intervening restart.

A subsequent V9 batch still caught a Wi-Fi RX allocation failure. V10 releases the entire cloud client while a local stream owns the transport budget (reserved TLS record slabs remain available for reconnection), instead of keeping all live TLS heap beside the file transfer. Its first batch still caught one Wi-Fi RX allocation failure, so it was not accepted.

V11 retains that transport change and further bounds dynamic RX/TX queues to four buffers each, with frame aggregation disabled and a one-frame block-ack window. This trades peak Wi-Fi throughput for a smaller heap budget on a low-rate sensor logger; normal b/g/n compatibility and all certificate/image checks remain enabled. The test checks these radio-budget fields explicitly. Results below are written only after actual observation.


## December20 continuation: IPv4 readiness and standard-radio recovery

The first V11 batch recorded no allocation failures or TLS reserve misses, but local HTTP timed out. A separate adapter snapshot then showed association to setup without the required192.168.4.x route: the adapter still had192.168.29.220/24 and gateway192.168.29.1. Therefore association/SSID alone is not a valid HTTP-test precondition. The harness now checks actual IPv4 subnet, renews DHCP on only the named Wi-Fi interface if stale, rechecks SSID after route readiness, and verifies the original subnet after restoration. The temporary profile disables automatic switching. Eight helper tests pass, including stale-subnet rejection and interface-scoped DHCP renewal.

A same-hotspot laptop probe that allowed DHCP to settle resolved the backend and fetched its manifest three times with HTTP200 (1,516/578/516ms); the earlier immediate post-association DNS failures were not reliable evidence of a hotspot internet outage.

The reduced-buffer radio configuration did not recover the node's uploads, so the exact earlier V5 standard-radio image was restored rather than treating lack of OOM messages as success. Its boot retained calibration, confirmed normally and resumed telemetry; its accumulated queue began draining. Production source/build configuration was restored to that candidate: the experimental init wrapper, protocol/aggregation restrictions and listener-backlog changes are not part of the restored source. The standard Arduino export no longer requires that experimental linker flag. The file-buffer bounds, measured stack sizing, TLS record reserves and streaming logs remain.

The required follow-up was two bounded batches totaling20cycles, with record IDs carried across their restart, followed by zero-queue/cloud verification. The completed V12 results are below. No other node or stable fleet manifest has been updated.

## December20 isolated V5 result and focused stack correction

The standard-radio V5 image cleared its accumulated queue and passed a sixty-second fresh-cloud/queue stability observation. Atlas independently confirmed its version, calibration revision, sensor/storage readiness and synchronized time. A subsequent startup took a bounded saved-network retry before joining the hotspot. The first DHCP-aware test stopped at its ninety-second zero-pending baseline precondition; page/settings/status requests had complete HTTP200 responses and zero allocation failures. It was not a pass.

After closing setup, verifying queue drainage and reopening setup without rebooting, V5 completed all ten cycles and the deliberate partial-response client abort. The final full export then caught one2308-byte allocation failure, with zero TLS reserve misses. The exact V5 ELF resolved its caller chain to `wifi_malloc -> esf_buf_alloc_dynamic -> esf_buf_alloc -> wDev_IndicateFrame -> wDev_ProcessRxSucData`. Original Airtel_2G restoration also failed because that network was unavailable; the temporary test profile was removed, and the laptop was subsequently connected to Sensor Testing. Neither failure is hidden by a successful retry.

A separate post-failure journal scan found256valid/zero invalid records; uploads resumed and the queue returned to zero. V12 is a focused Node1-only follow-up using the same standard radio and server configuration as V5, with8192-byte main/upload/heartbeat stacks. V5's measured minimum unused stacks were7356/5816/6360bytes from12288/10240/10240allocations. The smaller allocations return8192bytes total to the shared heap and retain projected margins of3260/3768/4312bytes. These are measured-path estimates, not a proof for untested paths; acceptance still rejects observed stack margins below2048bytes and any allocation failure. No driver-buffer or aggregation override is reintroduced.

V12 compiled successfully with the pinned PlatformIO toolchain; its image is1239392bytes, SHA256 `eb5d81af93e49327e4cef5b5bc57246e78b5939144ea19d68bb3a4b6aaa179ba`. Installation and hardware acceptance must be observed before any rollout. Firmware remains on the isolated branch.

Observed evidence: [recovered queue and cloud stability](calibration/node1-standard-radio-drain-2026-12-20.json), [baseline timeout](calibration/node1-dhcp-baseline-timeout-2026-12-20.json), [ten-cycle V5 failure](calibration/node1-dhcp-v5-ten-cycles-failed-2026-12-20.json), and [post-failure journal](calibration/node1-dhcp-v5-journal-2026-12-20.json). Failed outcomes and network-restoration failures remain recorded.

### Interrupted staging recovery

The first V12 USB staging attempt wrote all application chunks but failed to enter download mode for whole-image verification (`Wrong boot mode detected (0x13)`). No selection write occurred. The installer's recovery reset succeeded and USB status confirmed V5 running again with its calibration/settings retained. The failure is not treated as a successful installation.

The installer now accepts `--verify-staged` for this specific fully written-image case. Supply the same exact image/hash and confirmed-image/hash arguments with a **new** private output directory. It skips application writes but still verifies Node1 MAC/layout, the current confirmed image, the entire staged image, the preserved confirmed slot, and unchanged boot/NVS/partition metadata during verification before selecting the new slot. Any mismatch stops activation. Never use it to bypass a failed checksum or assume that chunk verification alone proves the whole image. It does not erase settings or logs. If automatic download entry repeatedly fails, keep power connected and ask the operator for the BOOT-button step.

### V12 first integrated run

Staged verification and activation succeeded without operator BOOT input. V12 boot-confirmed with its saved calibration and resumed telemetry. The first integrated ten-cycle run passed in371seconds: complete page/settings/recent/full-log responses, manifest TLS probes, telemetryHTTP200, partial-response client abort and recovery, exact protected record hashes, and journal256valid/zero invalid. It observed zero allocation failures and zero TLS reserve misses. Minimum observed unused stack bytes were3260main,3732upload and4312heartbeat, above the2048-byte acceptance limit. The original Sensor Testing profile and its IPv4 subnet were restored, the temporary profile removed and the UART reader stopped. This first run alone is not repeat acceptance.

Evidence: [exact build](calibration/node1-v12-build-2026-12-20.json), [verified installation](calibration/node1-v12-install-2026-12-20.json), [first integrated run](calibration/node1-v12-batch1-2026-12-20.json). Its baseline JSON and NDJSON are carried unchanged into the restart repeat so that the second batch must retain the same thirty protected record IDs and bytes.

### V12 restart repeat and final outcome

After an explicit USB-triggered restart, the startup setup AP reopened, saved Wi-Fi reconnected, calibration remained `n1-20261125-v1`, and the queue cleared. The second ten-cycle integrated run passed in333seconds using the unchanged protected baseline, without `--fresh-baseline`. It repeated manifest TLS, telemetry, aborted-client recovery, complete exports and journal checks. The journal again had256valid/zero invalid records. Allocation failures and TLS reserve misses remained zero, with observed minimum stack margins3260/3768/4312bytes. Network/profile/subnet restoration and temporary-profile removal passed again.

Final observation saw a zero-pending checkpoint followed by sixty seconds with fresh cloud status (under15seconds old) and at most two pending records. This is an observation over that interval, not a guarantee that transient retry queues can never grow. Setup was then closed through the maintenance command without changing saved settings; it will still reopen normally on the next boot. The final Atlas checkpoint at18:07:30IST showed V12 in `running` mode, zero pending,256local records, synchronized time, ready sensor/storage and the expected calibration. A read-only Atlas query matched all thirty protected event IDs exactly once.

The requested Node1 portal/TLS/harness bench acceptance is complete for this candidate. This does not certify endurance, actual brownout, power interruption during flash writes, full OTA binary download/rollback for this candidate, sensor accuracy over temperature/orientation, or Nodes2–4. The stable manifest remains unchanged. Keep firmware on `codex/node1-tls-memory-fix`: merging firmware to main triggers the fleet release workflow and requires a deliberate fleet rollout step.

Evidence: [restart repeat](calibration/node1-v12-batch2-2026-12-20.json), [final queue observation](calibration/node1-v12-final-cloud-2026-12-20.json), [normal-mode USB checkpoint](calibration/node1-v12-final-normal-2026-12-20.json), [final Atlas state](calibration/node1-v12-final-atlas-2026-12-20.json), and [thirty Atlas matches](calibration/node1-v12-atlas-record-check-2026-12-20.json). Archived exports and independently recomputed hashes are in the [protected-record proof](retention/node1-v12-protected-record-proof-2026-12-20.json), [baseline](retention/node1-v12-baseline-2026-12-20.ndjson), [first after-export](retention/node1-v12-batch1-after-2026-12-20.ndjson), and [repeat after-export](retention/node1-v12-batch2-after-2026-12-20.ndjson). AP passwords, private profiles and flash/NVS backups remain excluded.

To reproduce the restart repeat, copy the successful first batch's `baseline.json` to a new private baseline directory as `metadata.json` and `baseline.ndjson` as `log.ndjson`. Restart only Node1, verify its identity/version, expected calibration and saved-network readiness, then run the command above with that directory as `--baseline`, omit `--fresh-baseline`, and use a new output directory. Replacing the baseline would discard the cross-restart retention assertion.
