# Concurrent setup clients, journal diagnostics and individual OTA acceptance

Work continues on `codex/node1-tls-memory-fix`; the shared stable manifest and
`main` remain unchanged. [Earlier sequential results](FLEET-V12-ROLLOUT-2026-12-20.md)
cover controlled single-client acceptance, not concurrent-client reliability or
complete HTTPS binary OTA acceptance.

## Problem and changes

The old page polls status and thirty flash records every three seconds even in
hidden tabs. Earlier concurrent load produced Wi-Fi receive-buffer allocation
failures and one journal scan with 255 valid/one invalid record. Later successful
scans do not explain that failure. Closing tabs isolated tests; it was not a fix.

V14 pauses hidden-page polling and cancels active fetches. Visible pages request
ten records and wait five seconds after completion. Busy responses cause bounded
retry delays. Settings load once; browser history restoration resumes polling.

The recent endpoint still defaults to thirty records; `limit=1..30` selects a
smaller response and invalid limits return 400. Full `/log` downloads remain
available. Both log endpoints have a shared two-second admission cooldown,
including after aborted responses. Busy requests return 503 with `Retry-After: 2`.

Flash-heavy responses and journal scans acquire the transport budget, release
reusable cloud TLS state and exclude handshakes while reading. Certificate
verification remains enabled. Filesystem locking remains per record so workers
are not blocked behind an entire scan. Diagnostics retain up to four failure
paths, expected/actual/read lengths, reasons and heap measurements. Transport
contention is an incomplete diagnostic; read/parse failures remain failures.

## Procedure

1. Verify actual USB Node ID, calibration, sensor, storage, Wi-Fi, confirmed boot
   and successful cloud reporting. Stop on a mismatch or missing sensor.
2. Capture all 256 acknowledged records and thirty protected IDs/hashes for that
   node. Require restoration of the laptop's original Wi-Fi profile and subnet.
3. Write only the inactive application slot and verify the complete candidate,
   preserved confirmed image and unchanged boot/NVS/partition metadata. Observe
   healthy boot confirmation before acceptance.
4. Run concurrent clients, cloud/manifest TLS, recent/full exports, client abort
   and journal checks. Close unrelated setup tabs when the local prompt appears.
   Three scripted clients reproduce load without browser control.
5. Require complete HTTP bodies, progress from every client, zero allocation or
   TLS-reserve failures, existing stack margins, 256 valid/zero invalid records
   and exact protected hashes. Restart and repeat against the same baseline.
6. After these gates pass, perform scoped actual HTTPS OTA rejection, download,
   confirmation and health-timeout rollback checks on one node at a time. USB
   staging and manifest fetches alone do not count as complete OTA acceptance.
7. Recheck settings/calibration, local hashes, backlog clearance and protected
   event IDs in Atlas. Archive sanitized evidence before the next node.

Use new output directories for every attempt. With the existing Python/PIO
environment available, commands from the project directory are:

```powershell
node scripts/test-portal-poller.cjs
python scripts/test-node1-harness-support.py
python scripts/build-node1-tls-canary.py --node esp32-3013a5f4e9d4 --version fleet-portal-journal-v14 --storage-diagnostics --output .build/NEW_BUILD
python scripts/test-node1-tls-portal.py --node esp32-3013a5f4e9d4 --port COM8 --version fleet-portal-journal-v14 --credentials PRIVATE_AP_JSON --baseline work/BASELINE --output work/NEW_ATTEMPT --cycles 10 --manual-isolation --concurrent-clients 3
```

## Initial V14 checkpoint

The embedded scheduler regression test and twelve existing harness helper tests
pass. V14 compiles: 1,243,488 bytes, SHA256
`ff9b947cc85d7ef7779b84b1f86c56cabe5cede429fab2c75cf60ea485929986`.
Node 4's live preflight and 256-record/thirty-ID baseline capture passed with
laptop network restoration. Hardware concurrency acceptance and remaining
per-node OTA checks are pending; this is not a production acceptance claim.

## Troubleshooting and safety

- Local AP tests temporarily disconnect laptop Internet. Wait for automatic
  network restoration. Click the local Continue prompt after closing every
  `192.168.4.1` tab; a chat reply does not click that window.
- On HTTP 503, wait for the advertised retry delay. Reload old setup pages after
  installing V14 to obtain the new polling code; server admission also covers
  clients using old pages. Do not treat 503 as an empty log.
- Stop on allocation failures, invalid journal entries, missing protected IDs,
  unexpected boots, identity/calibration mismatch or failed network cleanup.
  Keep each attempt's evidence, including failures.
- Keep power/wiring unchanged during tests. Disconnect power before fixing
  sensor wiring. USB unplugging cannot establish a measured brownout or a
  precisely timed flash-write interruption; suitable equipment is still needed.
- AP passwords, WLAN XML, tokens and flash/NVS backups stay in ignored `work/`.
  Publish only sanitized evidence. Never update the shared manifest to run an
  individual-node test.

## Operator pause checkpoint

Paused at the operator's request after the first V14 attempt. Node 4 is running
confirmed `fleet-portal-journal-v14`, with its saved calibration and successful
cloud uploads observed after boot. Nodes 1–3 have not been changed in this session.

The concurrent acceptance process crashed with native Tkinter error
`Tcl_AsyncDelete: async handler deleted by the wrong thread` after the local
confirmation and initial export. No complete acceptance evidence was written;
this attempt is incomplete, not a hardware pass. Recovery restored Airtel_2G and
its original IPv4 subnet, removed the temporary WLAN profile and deleted its
private XML. Private recovery evidence is in
`work/node4-multitab-v14-batch1/crash-recovery.json`.

No test process is left running. The next step is to isolate the local Tk dialog
in its own process, preserve startup/recovery context before connecting to the
AP, and retry Node 4's concurrent/journal suite. Only after it passes should
actual per-node HTTPS OTA checks proceed. New OTA bench-selector generation is
a draft in the builder and has not been compiled, installed or tested. The shared
stable manifest and main branch remain unchanged. Source/docs changes are local
and uncommitted at this pause.

## Resume checkpoint

The local confirmation window now runs in a separate process. The serial/HTTP
test process never imports Tkinter, and a cancelled, crashed or unhealthy prompt
returns through normal cleanup. Three regression tests cover isolated process
startup/identity, native failure reporting, and terminating the prompt when the
serial reader fails; all fifteen helper tests pass. Recovery context (original
profile/interface/subnet and temporary profile name, without passwords) is now
written before AP association, so even an abrupt process failure is recoverable.

The first resumed USB preflight stopped on an identity mismatch before issuing
any maintenance command. Read-only discovery found Node 1 on COM7, Node 2 on COM8
and Node 3 on COM5; Node 4 is not currently detected over USB. Port numbers are
not permanent identities. Node 4's test awaits its data-cable connection; no
other node was flashed or reconfigured during discovery.

The read-only [Atlas checkpoint](acceptance/fleet-resume-2026-12-21.json) at about
13:35 IST confirms all four nodes are reporting, with healthy sensor/storage/time
flags, 256 local records each and zero or one pending record. Node 4 still runs
V14. Cloud presence does not provide its USB connection for the acceptance suite.

The optional V15 OTA bench build now compiles (1,244,656 bytes; SHA256
`d1c8cd15a53bb14f9c927ad07db4d453faa64649c8809581679ddb9cd3f26c78`).
It has not been installed or hardware-tested. Its serial fixture selector is
one-shot RAM state, restricted to the separate fixture branch and checked against
the selected Node ID; it does not overwrite saved OTA configuration. No fixture
has been published and no actual OTA acceptance has run in this continuation.

After a long pause, capture a fresh acknowledged baseline for the new test window
because normal bounded-log rotation can expire old records. Keep the earlier
baseline and incomplete attempt unchanged; a new baseline does not demonstrate
retention across the earlier installation or the pause. Within each accepted
test/restart pair, use the same protected IDs and exact hashes throughout.

## Node 4 concurrency investigation after USB reconnection

Node 4 was positively identified on COM5 after the operator reused Node 3's
working cable. Sensor address 0x53, saved calibration, confirmed V14, Wi-Fi and
cloud reporting were healthy. The separate-process prompt worked without the
earlier native Tcl crash.

Four [incomplete V14 attempts](acceptance/node4-concurrent-v14-2026-12-21/incomplete-attempts.json)
remain archived with full evidence in that directory. The script initially
retried busy responses faster than the page; it now uses the page's minimum
five-second delay. It also records and bounds transient TCP retries, and can
renew the setup window after fresh USB identity checks. One attempt expired
the old 15-minute portal window; all attempts restored the laptop's network.

Importantly, the fresh-window run still showed client starvation: two concurrent
clients received no complete recent-log response. Its foreground ten cycles,
protected hashes and journal 256-valid/zero-invalid scan passed with zero
observed allocation/reserve failures, but the overall concurrency result failed.
This is retained as a real availability issue, not waived by increasing retries.

### V16 cache candidate

Routine requests for one to ten records use a fixed 10,252-byte RAM buffer and
ten record boundaries. The first read validates committed files; later reads
avoid flash work and bypass the heavy-read cooldown. Successful commits and
index removal invalidate the cache. Cached responses still acquire the transport
budget; certificate verification and journal failure gates are unchanged.
Thirty-record and full downloads continue streaming. Status exposes cache hit
and build counts so acceptance can verify both reuse and invalidation.

The seed candidate is `fleet-portal-cache-v16`, 1,246,496 bytes, SHA256
`57aec85269cdaa4c0b352c08db0dd179b76cdbb515a283b6c85f0ad34e630257`.
Its source hash is `6ccf5619700c4b22724ffc18c357a701254bd1cc4e9fdff4315c8501e767af06`.
It includes the isolated RAM-only OTA fixture selector and a controlled TLS-close
test hook; neither changes saved settings or the shared manifest. The latter
exercises download abortion after actual inactive-slot writes, not physical
write-interruption or brownout behavior. Hardware acceptance is pending.

### V16 Node 4 results

Node 4's inactive-slot installation preserved the confirmed V14 image and
boot/NVS/partition metadata. V16 confirmed healthy boot with unchanged calibration
and cloud uploads. The first prompt attempt timed out; no acceptance is claimed
for it. The next run passed all firmware gates, but the full attempt failed
laptop cleanup because the original WLAN was temporarily absent from Windows'
available-network cache. Its evidence remains unchanged. Separate recovery
verified Airtel_2G and the original subnet. The restore helper now lets the
asynchronous scan settle before connecting; sixteen helper tests pass.

After an identity-checked USB restart, the second ten-cycle run passed completely:
all three concurrent clients received at least two complete ten-record responses,
with no transport resets or fatal errors; cache hit/invalidation probes passed;
the journal had 256 valid/zero invalid entries; allocation and TLS reserve failure
counters stayed zero, including a fresh post-scan status. Each background client
also received 503 busy responses and retried; this is not a claim that every
request succeeds immediately. Original WLAN/profile/subnet restoration and
temporary-profile removal passed.

The [retention proof](acceptance/node4-cache-v16-2026-12-21/retention-proof.json)
shows all thirty pre-install protected records remained byte-identical after
both firmware-gate runs and the intervening restart. That directory contains
installation, boot, incomplete/cleanup-recovery and complete-pass evidence plus
raw NDJSON. The first run remains incomplete overall; twenty firmware cycles
and the later complete run must not be described as two clean overall passes.

## Scoped OTA work

`prepare-ota-fixtures.py` verifies two credential-free image builds and creates
per-node wrong-target, wrong-length, interrupted, wrong-hash, success and rollback
manifests in a separate `codex/ota-acceptance-assets` branch. It never publishes
or changes the fleet manifest itself. `test-scoped-https-ota.py` requires live USB
identity/calibration/current-image checks before scheduling a single RAM-only
fixture, then requires actual rejection or boot/confirmation evidence, cloud
recovery, a valid journal and a fresh post-scan memory check. These OTA cases are
not yet accepted; their results will be recorded individually.

Healthy target test version: `c4e91948d86c3025731e07f77914d0b57771898f`,
1,246,512 bytes, SHA256
`89514cb5b808b143898fe05874ac8cc47c182dbef1ca9523ff5404c3389ec211`.
Rollback test version: `9124b2da52cbc0ffce52afe56f49ef2b28f8bcdd`,
1,246,320 bytes, SHA256
`11b8acf21778eaebf3fcc25330d1ecdab968c8db3761b7b01ed55624b7ac8a58`.
These forty-character identifiers derive from the source snapshot/test role;
they are not Git commit IDs. Only the rollback image withholds confirmation;
the normal three-minute timeout and retained confirmed slot perform recovery.

### Node 4 OTA results so far

Fixtures are hosted only on the separate
[`codex/ota-acceptance-assets` branch](https://github.com/rohitlaikhuman8-ui/IOTProject/tree/codex/ota-acceptance-assets/docs/ota/v16).
Laptop readback independently verified the complete healthy binary against the
manifest size/hash before device testing. Main and the shared manifest are unchanged.

| Case | Observed result |
| --- | --- |
| Wrong target | Rejected the manifest naming a different Node ID; firmware unchanged; journal 256 valid/zero invalid. |
| Wrong length | Rejected 1,246,512 actual bytes versus the deliberately different manifest size; confirmed V16/calibration retained, cloud recovered and journal passed. |
| Interrupted transfer | Closed verified TLS after 65,536 real download bytes; rejected with 1,180,976 bytes remaining, no reboot, confirmed V16 retained; cloud recovered and journal passed. |
| Wrong hash | Downloaded all 1,246,512 bytes, rejected with zero bytes remaining/hash mismatch; confirmed V16 unchanged, cloud recovered to zero pending and journal passed. |
| Complete HTTPS update | Passed: verified all 1,246,512 bytes, booted the healthy target, observed pending then confirmed states, retained calibration, recovered cloud uploads and passed the journal/post-scan checks. |
| Health-timeout rollback | Passed: target remained pending despite healthy cloud/sensor reporting, then the normal timeout restored the prior confirmed image; calibration, journal and post-scan cloud/memory gates passed. |

Raw [wrong-target](acceptance/node4-ota-v16-2026-12-21/wrong-target.json),
[wrong-length](acceptance/node4-ota-v16-2026-12-21/wrong-length.json) and
[interruption](acceptance/node4-ota-v16-2026-12-21/interrupted.json) evidence includes
transient cloud errors/recovery and strict memory/journal gates. The wrong-target
run checked fresh cloud before its journal scan and memory afterward; subsequent
runs additionally require a fresh cloud checkpoint after the scan.

A fresh thirty-record [OTA reference with Atlas acknowledgement proof](acceptance/node4-cache-v16-2026-12-21/ota-reference-atlas-before.json)
was selected from the validated post-restart export. Every selected event already
appeared exactly once in Atlas. This separate reference accounts for normal
bounded-log rotation during the longer OTA window; it does not replace or alter
the earlier pre-install/restart retention evidence. Final local and Atlas
comparisons against this reference remain pending.

The subsequent identity-checked restart still booted confirmed V16 after both
partial and complete rejected inactive-slot writes. Saved calibration/sensor/
storage remained healthy. Wi-Fi rejoining was delayed on this restart, with eight
pending records observed before automatic reconnection and queue clearance.
Sustained recovery is checked separately; do not describe every boot as immediate
network availability or treat this bench result as an endurance certification.

Scoped serial-only OTA commands (use a new output directory for each case and
the actual USB port; these tests do not require browser interaction):

```powershell
python scripts/test-scoped-https-ota.py --node esp32-3013a5f4e9d4 --port COM5 --version fleet-portal-cache-v16 --case success --target-version c4e91948d86c3025731e07f77914d0b57771898f --output work/NEW_NODE4_SUCCESS
python scripts/test-scoped-https-ota.py --node esp32-3013a5f4e9d4 --port COM5 --version c4e91948d86c3025731e07f77914d0b57771898f --case rollback --target-version 9124b2da52cbc0ffce52afe56f49ef2b28f8bcdd --output work/NEW_NODE4_ROLLBACK
```

Keep USB power, sensor wiring and the saved 2.4 GHz hotspot available throughout.
The rollback fixture itself withholds confirmation; no manual hotspot blocking
is required. A normal observed boot/manifest fetch is insufficient: require the
full verified-transfer log, target pending/confirmed states for success, and
target pending state followed by the prior confirmed firmware for rollback.

The [complete HTTPS success evidence](acceptance/node4-ota-v16-2026-12-21/success.json)
contains the verified-transfer and new-boot logs, saved coefficients, observed
pending/confirmed states, journal and post-scan memory/cloud checks. This is an
actual network-delivered update, separate from earlier USB staging.

The rejected-download restart observation rejoined Wi-Fi about 91.7 seconds
after observation start. Its 150-second window ended before a full sixty-second
queue-clear interval could finish; the incomplete result is retained. A separate
continuation without another reset passed the complete sixty-second gate.
See the [initial window](acceptance/node4-ota-v16-2026-12-21/rejection-restart-drain-window-incomplete.json)
and [recovery pass](acceptance/node4-ota-v16-2026-12-21/rejection-recovery-pass.json).

### Node 4 final checkpoint

The [rollback evidence](acceptance/node4-ota-v16-2026-12-21/rollback.json) proves
network delivery of the unconfirmed test image and automatic return to
`c4e91948d86c3025731e07f77914d0b57771898f`. The final full export contained 256
valid records and all thirty OTA-reference records [byte-identical](acceptance/node4-ota-v16-2026-12-21/local-retention-proof.json).
Those same IDs [still appeared once each in Atlas](acceptance/node4-ota-v16-2026-12-21/atlas-protected-after.json).
Original laptop Wi-Fi restoration passed after the export. A separate final
[sixty-second queue/cloud gate](acceptance/node4-ota-v16-2026-12-21/final-drain.json)
passed in normal mode with zero observed allocation/reserve failures. The
[fleet snapshot](acceptance/node4-ota-v16-2026-12-21/fleet-after-node4.json) confirms
all four reporting with healthy sensor/storage/time flags; the other three
retained their original versions and boots during Node 4's OTA tests.

Node 4's actual positive OTA/rollback tests used verified GitHub-hosted binaries
from fixture commit `5eb6693`. Subsequent acceptance additionally covers the
existing Vercel production binary proxy. Fixture branch commit
`517f44f3d72b504ce81a1554879f6215b66bcad5` adds a branch-only workflow that
hash-verifies and publishes two isolated prerelease assets, without switching
`firmware-latest`; scoped manifests then use the production proxy. The runner
can pin cache-busting/provenance with `--fixture-revision` and requires that
route with `--require-production-proxy`. It records the fetched manifest bytes'
hash and fields before scheduling the device. No test hook is exposed over the
production dashboard. Main/shared fleet manifest remain unchanged.

Node 1 passed live USB preflight on COM7, a fresh complete acknowledged baseline,
inactive-slot V16 installation and healthy boot confirmation. Its first four-cycle
concurrent/cache/journal suite passed with original laptop-network restoration;
actual production-proxy OTA success/rollback and a post-OTA suite remain pending.
Nodes 2–3 have not been changed. Shared target/hash/length rejection code has
been exercised on Node 4; each remaining node must independently prove confirmed
installation, concurrent/cache/journal behavior, actual OTA success, health-timeout
rollback, exact record retention, saved calibration and final cloud recovery.

The isolated prerelease workflow completed successfully
([run 50769966531](https://github.com/rohitlaikhuman8-ui/IOTProject/actions/runs/50769966531)).
Independent laptop [production-proxy readback](acceptance/node4-ota-v16-2026-12-21/shared-production-proxy-readback.json)
verified exact length/SHA256 for both images. This is a service-path check, not
Node 4 positive OTA via that proxy. Node 1's next actual OTA run explicitly
requires the production proxy and records its manifest payload/provenance.

## Node 1 production-proxy stack gate and V17 repair

The first scoped manifest connection timed out at GitHub IP 185.199.109.133;
the node retained confirmed V16 and resumed normal uploads. The host observer
initially kept waiting after the one-shot request had failed. It was stopped
without changing device power; its manual abort note is retained. The runner now
retries explicit positive-case transport failures at most three times, only
after fresh status proves unchanged confirmed firmware and cloud recovery.
Integrity/flash errors are not retried as transient transport failures. Three
helper regression tests pass. A five-second progress checkpoint and an optional
`cancel-test` file preserve recoverability and allow normal observer cleanup.

Three retries timed out at the same address. One identity-checked restart restored
manifest access; the exact network cause remains unproven. The subsequent actual
Vercel binary download triggered the existing 2,048-byte stack gate. The device
completed its own verified update and confirmed `c4e91948d86c3025731e07f77914d0b57771898f`,
but that attempt is **not accepted**. The first failed frame was not retained by
the runner; frames are now saved before assertions, and errors name the field/value.

A zero-size fixture was rejected before any application writes and passed its
checks. A second diagnostic exercised the bounded inactive-slot write path,
interrupted after 4,406 received bytes and safely aborted without activating an
image. This reproduced **`uploadStackFreeBytes=1896`**, with zero observed
allocation/reserve failures. The confirmed application remained active. Raw
evidence is under [Node 1 V16 diagnostics](acceptance/node1-cache-ota-v16-2026-12-21/partial-stack-probe-1896-failed.json),
including the earlier network, aborted-observer and unaccepted-update records.

V17 adds 4,096 bytes only to the upload task: 8,192→12,288 bytes. The heartbeat
and main-loop stack budgets, 2 KiB acceptance threshold, TLS certificate
verification, cache behavior, settings and storage schema are unchanged. This is
runtime task memory, so the static RAM build report remains 94,796 bytes.
No DNS/trust bypass or fixed public-IP override was introduced.

Seed V17: 1,246,512 bytes, SHA256
`192a2ac7ddd081bb7a1cf198921b161e203f1803e98f524ab56989c633f21365`.
Source SHA256: `a22b8ae7a97539d7e12db35b899716281a13652d1c7c4e34f46fc3c8cfe6e337`.
A fresh acknowledged 256-record/thirty-ID baseline was captured because the
investigation consumed the earlier bounded-log window. Earlier successful V16
installation/cache proof and failed OTA attempts remain unchanged. USB staging
preserved the confirmed current image, calibration/NVS and partition metadata;
V17 has confirmed healthy boot on Node 1. Full proxy OTA margin and rollback
acceptance are still pending. Nodes 2–4 have not received V17.

V17 healthy test version: `3bea7b3c81017503f5544294fa9a28a787234efb`,
1,246,528 bytes, SHA256
`e1fb1b93538ef79ab66bffd650e1059cf935bc5992264abff0a0c35bf5832d58`.
Rollback test version: `c3c87cb85d236621f21d3ad82715fe9cd6d48712`,
1,246,336 bytes, SHA256
`6bba85f031ddd5d63b57a06b32ddfa8fbfc05d5179ea73bd77b8745e83256365`.
These remain source-derived test identifiers, not Git commit IDs. Use
`--fixture-set v17` for these manifests; the old V16 artifacts/evidence are retained.

## December 22 checkpoint: manifest transport and USB identity

The [V17 positive OTA evidence](acceptance/node1-proxy-v17-2026-12-21/success.json)
passes actual Vercel binary delivery, exact length/hash verification, confirmed
boot, retained calibration, fresh cloud reporting and a 256-valid/zero-invalid
journal. One stalled download aborted safely; the bounded retry completed.
The observed minimum upload-task stack margin was 6,040 bytes with zero observed
allocation failures. The [rollback attempt](acceptance/node1-proxy-v17-2026-12-21/rollback.json)
never installed its target: all three GitHub manifest transport attempts failed.
This remains an incomplete rollback check, not a rollback failure or pass.

The prepared V18 bench plumbing accepts a one-shot Vercel manifest URL in RAM.
Production firmware source remains SHA256
`a22b8ae7a97539d7e12db35b899716281a13652d1c7c4e34f46fc3c8cfe6e337`.
The server route is off unless `OTA_ACCEPTANCE_REF` is a full lowercase Git SHA.
It fetches only the pinned repository commit's `docs/ota/v18/<registered-node>/`
success/rollback fixture, checks node binding, manifest size/schema and the exact
production binary URL, and returns the pinned revision in a response header.
It cannot select an arbitrary upstream URL. Normal fleet manifests and saved
node settings are unchanged. Enabling the flag requires a new deployment;
remove the flag and redeploy after the individual acceptance campaign.

Local firmware-origin tests and the Next.js production build passed, alongside
three OTA helper tests, sixteen harness helper tests and the embedded portal
poller tests. Both V18 test roles compiled using the existing ArduinoJson 7.3.1
cache after the remote package download timed out. To reuse a local cache, pass
`--reuse-libraries-from .build/fleet-portal-cache-v18` to
`scripts/build-node1-tls-canary.py`; its platformio.ini must match exactly.
The failed initial build directory is retained under `.build/`.

Fresh USB identity on December 22: COM5=Node 2, COM8=Node 3, COM9=Node 4.
All three report the sensor at 0x53, ready storage, confirmed firmware and Wi-Fi.
Node 1 does not enumerate, including after the requested cable reseat. No reset,
flash, configuration change or maintenance command was issued to these nodes.
Port names are observations, never permanent assignments. Verify identity again
before any later installation. Node 1's previous day's export has expired as a
retention baseline; capture a fresh protected set before resuming its tests.

Next: restore Node 1 USB detection; publish immutable V18 fixtures; verify the
pinned-manifest service on preview and production; then prove success/rollback,
post-OTA concurrent/cache/journal behavior, exact protected-record retention and
cloud recovery on Node 1 before updating each remaining node individually.
No physical brownout or precisely timed flash-write interruption is certified.

### V18 service and Node 1 testing resumed

The cable reconnection restored Node 1 on COM9; this replaces the earlier missing
USB observation. Node 4 is no longer on that USB port and remains independently
powered/reporting. Node 2 remains COM5 and Node 3 COM8. The first baseline attempt
correctly stopped on an existing startup setup session, restored the laptop
network and made no application writes. After identity verification, only that
startup AP was closed; the fresh retry captured 256 records/thirty protected IDs
and restored the original network. It is archived as
[baseline metadata](acceptance/node1-proxy-v18-2026-12-22/baseline.json) and
[exact raw export](acceptance/node1-proxy-v18-2026-12-22/baseline.ndjson).

V18 assets were published at immutable commit
`4cf51a1711875b876856e50324f4be6c830b3156` by
[successful workflow 50976490945](https://github.com/rohitlaikhuman8-ui/IOTProject/actions/runs/50976490945).
An initial Git push timed out; retry succeeded. Reviewed app commit `b9a5786`
was built as preview `dpl_6eTi9VZ4cevnVftrfdBmabRbFdZf`, verified for valid
node-bound manifests and invalid-case HTTP 400, then rebuilt in the production
environment as `dpl_4WQSWd6FpmufbJp5MVPRsjoiqLXT`.
[Service deployment provenance](acceptance/node1-proxy-v18-2026-12-22/service-deployment.json)
records both deployments. `OTA_ACCEPTANCE_REF` is temporarily enabled for this
campaign; its removal/redeployment remains required at campaign completion.
The shared fleet manifest was not updated and `main` was not changed.

Node 1's [USB staging proof](acceptance/node1-proxy-v18-2026-12-22/usb-stage.json)
verified its existing confirmed image, the entire inactive candidate and unchanged
boot/NVS/partition metadata before selecting NEW. [Seed boot](acceptance/node1-proxy-v18-2026-12-22/seed-boot.json)
subsequently confirmed healthy. Seed bytes/hash: 1,246,608 /
`374489f3e31e4bbcf376f5dad0b384abcca5c945c3b2cac14abec36e66419c26`.
Healthy V18: `2273e52bb225dc6144d1ab79c047f550a78f05c7`, 1,246,624 bytes,
SHA256 `7aa752de4f7b3f7045b7ef59bbe422c0ed9fef32a2ed5f6af498a92ec9af7f30`.
Rollback V18: `f37afce1460b578fd2c9c058d10df6f9b3a18cee`, 1,246,432 bytes,
SHA256 `84171d58cf797550a2415f2923169c3df1ff510918d5937a49b3639871e5a7a8`.

[Actual V18 OTA success](acceptance/node1-proxy-v18-2026-12-22/success.json) passed
with Vercel for both manifest and binary. The first manifest connection timed out;
the bounded retry completed after verified current firmware/cloud recovery. The
new image confirmed, backlog cleared and journal scan returned 256 valid/zero
invalid. Minimum main/upload/heartbeat stack margins were 4092/6040/4312 bytes;
zero allocation failures or TLS record misses were observed. A separate laptop
readback verified both binary hashes/lengths, but its first rollback readback
connection timed out. The [separate rollback retry](acceptance/node1-proxy-v18-2026-12-22/rollback-service-readback.json)
passed; the [original incomplete service check](acceptance/node1-proxy-v18-2026-12-22/service-readback-incomplete.json)
is retained. The on-device health-timeout rollback and post-OTA stress/retention
checks are still in progress at this checkpoint.

### Node 1 V18 rollback and post-OTA stress passed

[Health-timeout rollback](acceptance/node1-proxy-v18-2026-12-22/rollback.json)
passed: actual verified Vercel download, test target pending verification,
automatic return to confirmed healthy V18, saved calibration, fresh cloud and
256-valid/zero-invalid journal. Minimum main/upload/heartbeat margins were
4092/6008/4312 bytes. This is deliberate application health-timeout rollback,
not a physical power-cut-during-update or brownout test.

The operator acknowledged the local tab-isolation prompt. The subsequent
[four-cycle post-OTA stress suite](acceptance/node1-proxy-v18-2026-12-22/portal-evidence.json)
passed cache invalidation, limits, partial HTTP abort, TLS manifest probes and
three independent visible-page clients. They completed 4/3/2 valid responses
with zero transport retries or errors; expected busy replies used backoff.
The journal returned 256 valid/zero invalid and no observed allocation failures.
All thirty original pre-install tracked records remained byte-identical in both
[before-stress](acceptance/node1-proxy-v18-2026-12-22/portal-before-stress.ndjson) and
[after-stress](acceptance/node1-proxy-v18-2026-12-22/portal-after-stress.ndjson) exports.
Normal acknowledged-record rotation reduced the other common records from 197
to 187; the protected set was unchanged and was not replaced mid-test.
The original laptop network was restored and temporary profile removed.

The protected Atlas queries [before](acceptance/node1-proxy-v18-2026-12-22/atlas-protected-before.json)
and [after](acceptance/node1-proxy-v18-2026-12-22/atlas-protected-after.json)
each returned thirty distinct IDs once, with projected stored fields unchanged
and no query limits applied. Final sustained queue recovery is in progress;
Nodes 2-4 have not yet received V18.

[Node 1 final recovery](acceptance/node1-proxy-v18-2026-12-22/final-drain.json)
passed a zero-queue checkpoint followed by sixty seconds of fresh cloud status
with at most two pending records. The test AP was closed. Node 1 is running
confirmed healthy V18, with all current scoped bench gates passed; Nodes 2-4
remain sequential work. Physical brownout/write-interruption/endurance limits
still apply. No fleet production release has been published.

## Node 2 V18 update in progress

Node 1's current bench gates passed before Node 2 was modified. Node 2 was
freshly verified as `esp32-7839a3f4e9d4` on COM5 with calibration
`n2-20261126-v2` and sensor 0x53. Its [baseline](acceptance/node2-proxy-v18-2026-12-22/baseline.json)
and [raw export](acceptance/node2-proxy-v18-2026-12-22/baseline.ndjson) establish
256 saved records and thirty original protected IDs. A pre-OTA Atlas query
returned all thirty once. [USB staging](acceptance/node2-proxy-v18-2026-12-22/usb-stage.json)
preserved its confirmed V13 image and boot/NVS/partition metadata, then
[healthy seed boot](acceptance/node2-proxy-v18-2026-12-22/seed-boot.json) was verified.

[Actual V18 OTA success](acceptance/node2-proxy-v18-2026-12-22/success.json) passed
with manifest and binary through Vercel, confirmed new image, retained calibration,
fresh cloud recovery and 256-valid/zero-invalid journal. Two initial scheduling
requests were refused while the normal manifest check was busy; the third
one-shot request was accepted. No application was activated by the refused
requests. Intermittent cloud connection failures recovered within the test.
Minimum main/upload/heartbeat stack margins were 4092/6248/4344 bytes, with zero
observed allocation failures/TLS record misses. Rollback and post-OTA
concurrent/cache/retention/final recovery remain pending for this node.

### V18 scoped OTA commands

Use these only after a selected node is staged/confirmed on the V18 bench seed,
with fresh saved calibration and the protected baseline captured. Replace the
Node ID/COM port from a fresh USB identity check; each output directory must be
new. Do not repoint saved OTA settings or the shared fleet manifest at fixtures.
Keep power connected through installation, the three-minute rollback wait and
recovery. Vercel must be deployed with the pinned acceptance flag above.

```powershell
$env:PYTHONPATH = (Resolve-Path .build/py).Path
python scripts/test-scoped-https-ota.py --node esp32-7839a3f4e9d4 --port COM5 --version fleet-portal-cache-v18 --case success --target-version 2273e52bb225dc6144d1ab79c047f550a78f05c7 --fixture-set v18 --manifest-transport vercel --fixture-revision 4cf51a1711875b876856e50324f4be6c830b3156 --require-production-proxy --output work/NEW_NODE2_V18_SUCCESS --seconds 900
python scripts/test-scoped-https-ota.py --node esp32-7839a3f4e9d4 --port COM5 --version 2273e52bb225dc6144d1ab79c047f550a78f05c7 --case rollback --target-version f37afce1460b578fd2c9c058d10df6f9b3a18cee --fixture-set v18 --manifest-transport vercel --fixture-revision 4cf51a1711875b876856e50324f4be6c830b3156 --require-production-proxy --output work/NEW_NODE2_V18_ROLLBACK --seconds 900
```

Run the second command only after the first has independently passed. A timeout,
missing proof, failed journal or failed cleanup remains incomplete; preserve its
evidence and verify current device health before deciding on another attempt.
`cancel-test` in the active OTA output directory stops host observation normally;
it does not cancel an already activated device update or its rollback logic.
Use the existing portal harness with four cycles, three concurrent clients,
`--require-log-cache --renew-portal-window --manual-isolation` afterward; close
setup tabs and click the local Continue prompt. Finish by comparing the original
thirty IDs/hashes, querying Atlas for exactly one copy each and requiring sixty
seconds of fresh cloud reporting after a zero-queue checkpoint.

Node 2's [health-timeout rollback](acceptance/node2-proxy-v18-2026-12-22/rollback.json)
passed. The first transfer stalled with 230,624 bytes remaining and was safely
aborted without activation. The next manifest connection timed out; the third
bounded attempt downloaded and verified the complete target. The unconfirmed
image then returned automatically to the previous confirmed healthy image,
which resumed cloud reporting and cleared its queue. The journal had 256 valid,
zero invalid records. Minimum main/upload/heartbeat stack margins were
4076/5992/4312 bytes, with zero observed allocation failures/TLS record misses.
Post-OTA portal/concurrent-client checks are now running.

Node 2's [post-OTA four-cycle suite](acceptance/node2-proxy-v18-2026-12-22/portal-evidence.json)
passed after the operator's local tab-isolation acknowledgment. All three
clients obtained two valid responses, with expected busy/backoff replies and no
transport retries/errors. Cache invalidation, bounded limits, client abort and
TLS probes passed. The journal returned 256 valid/zero invalid records.
The [before](acceptance/node2-proxy-v18-2026-12-22/portal-before-stress.ndjson)
and [after](acceptance/node2-proxy-v18-2026-12-22/portal-after-stress.ndjson)
exports retained all thirty original protected records byte-for-byte. Other
common records numbered 171 then 165 as normal acknowledged-record rotation
continued. [Atlas before](acceptance/node2-proxy-v18-2026-12-22/atlas-protected-before.json)
and [after](acceptance/node2-proxy-v18-2026-12-22/atlas-protected-after.json)
returned every protected ID exactly once, projected stored fields unchanged,
with no query limits applied. Original laptop Wi-Fi was restored and temporary
profile removed. Sustained final cloud/queue recovery is the remaining Node 2
gate at this checkpoint.

[Node 2 final recovery](acceptance/node2-proxy-v18-2026-12-22/final-drain.json)
passed: zero queue observed, then sixty seconds of fresh cloud reporting with
at most two pending records. Its test AP was closed. Node 2's current scoped
bench gates are complete and it remains on confirmed healthy V18. Node 3 is
next; Node 4 has not received the 12 KiB stack update yet.

## Node 3 V18 update and database-proof fallback

Node 3 was verified on COM8 as `esp32-986aa3f4e9d4`, sensor 0x53,
calibration `n3-20261126-v1`. Its [baseline](acceptance/node3-proxy-v18-2026-12-22/baseline.json),
[raw export](acceptance/node3-proxy-v18-2026-12-22/baseline.ndjson),
[USB staging](acceptance/node3-proxy-v18-2026-12-22/usb-stage.json) and
[confirmed seed boot](acceptance/node3-proxy-v18-2026-12-22/seed-boot.json)
are retained. [Actual positive OTA](acceptance/node3-proxy-v18-2026-12-22/success.json)
passed through Vercel, preserving calibration and confirming the new image.
The first transfer stalled with 951,712 bytes remaining and safely aborted;
normal uploads cleared the backlog before the second attempt completed.
The journal returned 256 valid/zero invalid records; minimum main/upload/heartbeat
stack margins were 4092/5992/4312 bytes, with zero observed allocation failures
or TLS record misses. Rollback and post-OTA checks are still in progress.

The Atlas connector did not return a usable query result, and reconnecting it
failed with a transport error sending to the connector service endpoint. This
is not evidence of a device/database outage: fresh USB cloud requests succeeded.
A read-only local MongoDB-driver fallback could not run because no local database
URI is configured; its [incomplete result](acceptance/node3-proxy-v18-2026-12-22/local-atlas-client-unavailable.json)
is retained. No production database credentials were downloaded or disclosed.

The existing authenticated `/api/exports/day` API provides an alternative
Atlas-backed check without changing server code. A complete node/day snapshot
was read, all pages counted against the declared total, every event ID checked
for duplicates, and all thirty original protected IDs found exactly once among
403 records. [Initial export proof](acceptance/node3-proxy-v18-2026-12-22/export-protected-before.json)
records the selected rows and stable snapshot. This is an Atlas-backed application
export proof, not an independent connector query. The post-test proof must use
the same original thirty IDs and compare their twenty exported fields unchanged.

Repeat this read-only check, using the existing private export-job credential or
dashboard credential from `dashboard/.env.local` (never commit that file):

```powershell
node scripts/check-protected-export.cjs esp32-986aa3f4e9d4 work/node3-v18-preinstall-20261222 work/NEW_NODE3_EXPORT_PROOF.json
```

The helper uses the existing application authentication contract, bounded request
retries/timeouts, a frozen snapshot and scoped node filter. It performs no writes,
preserves prior evidence, and never prints or stores the authentication headers.

[Node 3 health-timeout rollback](acceptance/node3-proxy-v18-2026-12-22/rollback.json)
passed. The first manifest connection timed out; the second bounded attempt
verified/booted the complete target. It returned automatically to the previous
confirmed healthy image, resumed cloud reporting and passed the journal scan
with 256 valid/zero invalid records. Minimum main/upload/heartbeat margins were
4092/5992/4312 bytes, with zero observed allocation failures/TLS record misses.
The post-OTA portal test is now running. The export helper also validates the
protected rows' sensor values, motion flag, sensitivity, firmware/calibration,
boot ID, uptime, reset reason and capture timestamp against the original local
export; these checks supplement the before/after exported-field comparison.

Node 3's [four-cycle portal suite](acceptance/node3-proxy-v18-2026-12-22/portal-evidence.json)
passed cache/limits/abort/TLS checks and a 256-valid/zero-invalid journal.
The three clients completed 3/2/2 valid responses. Client 0 had one connection
reset and recovered within the existing bounded retry policy; no client exhausted
recovery. Both [before](acceptance/node3-proxy-v18-2026-12-22/portal-before-stress.ndjson)
and [after](acceptance/node3-proxy-v18-2026-12-22/portal-after-stress.ndjson)
exports retain all thirty original records byte-for-byte. Other common records
numbered 169 then 163 during normal acknowledged-record rotation. Original
laptop Wi-Fi was restored and its temporary profile removed.

The [final export-backed check](acceptance/node3-proxy-v18-2026-12-22/export-protected-after.json)
read all 461 node/day snapshot records without duplicate IDs and matched the
protected sensor/motion/settings/version/boot/capture fields to the original
local records. [Before/after comparison](acceptance/node3-proxy-v18-2026-12-22/export-comparison.json)
confirmed all twenty exported fields unchanged for all thirty protected IDs,
each appearing once in both complete snapshots. This preserves the distinction
from an independent Atlas connector query. Final sustained queue recovery is
in progress; Node 4 remains to be updated/tested on V18.

[Node 3 final recovery](acceptance/node3-proxy-v18-2026-12-22/final-drain.json)
passed the unchanged threshold: zero queue observed, then sixty seconds of fresh
cloud reporting with at most two pending records. One earlier 17.354-second
cloud-age observation restarted that window; no reboot or relaxed acceptance
gate was used. The test AP was closed. Nodes 1-3 have passed their current scoped
bench checks; each remains on confirmed healthy V18 with saved calibration.
Node 4 is not currently detected over USB and requires connection before its
12 KiB stack update/positive OTA/rollback/post-OTA checks can proceed.
The temporary acceptance flag still needs removal/redeployment after completion,
and a finalized fleet release has not been pushed to `main`.

## Node 4 V18 update in progress

After the corrected cable connection, Node 4 was verified on COM8 as
`esp32-3013a5f4e9d4`, sensor 0x53, calibration `n4-20261126-v1`, confirmed V16.
The first [baseline attempt](acceptance/node4-proxy-v18-2026-12-22/baseline-attempt-undrained.json)
stopped because its queue did not drain in the capture window. No image was
written, the test AP was closed and the laptop network restored. The device
subsequently cleared its backlog and [sustained recovery](acceptance/node4-proxy-v18-2026-12-22/preinstall-drain.json)
passed without changing its firmware or settings.

The [fresh retry baseline](acceptance/node4-proxy-v18-2026-12-22/baseline.json)
and [raw export](acceptance/node4-proxy-v18-2026-12-22/baseline.ndjson) captured
256 records and thirty original protected IDs with successful cleanup. Only this
complete retry is used for installation/retention. The existing authenticated
Atlas-backed export API [returned all thirty once](acceptance/node4-proxy-v18-2026-12-22/export-protected-before.json)
among a complete 531-record node/day snapshot, with sensor/motion/version/
calibration/boot/capture fields matching the original local export. USB staging
of the 12 KiB stack candidate is in progress; its confirmed V16 recovery image
is verified before writing the inactive application slot.

The Node 3 documentation commit is saved locally as `8436294`; two GitHub pushes
timed out reaching github.com. This is a publishing/network failure, not a device
flash failure. The branch is ahead of its remote until a later push succeeds.

[Node 4 USB staging](acceptance/node4-proxy-v18-2026-12-22/usb-stage.json)
verified the complete inactive image and preserved the prior confirmed V16 image
plus boot/NVS/partition metadata before selecting NEW. Its [seed boot](acceptance/node4-proxy-v18-2026-12-22/seed-boot.json)
confirmed only after Wi-Fi/cloud health returned; the queue reached zero and
memory counters remained zero. Actual Vercel positive OTA is now running.

[Node 4 actual Vercel OTA success](acceptance/node4-proxy-v18-2026-12-22/success.json)
passed on its first scoped attempt: verified full image, confirmed healthy boot,
retained calibration, cleared queue, fresh cloud and 256-valid/zero-invalid
journal. Minimum main/upload/heartbeat stack margins were 4092/5992/4344 bytes,
with zero observed allocation failures or TLS record misses. The
[11:50 dashboard API checkpoint](acceptance/node4-proxy-v18-2026-12-22/fleet-progress-checkpoint.json)
showed all four nodes online with sensors/storage ready; Node 4 was still on its
seed during that snapshot, so it is not the final cohort-state proof. Node 4's
health-timeout rollback and post-OTA concurrent/cache/retention/recovery checks
are now the remaining hardware gates for this campaign.

[Node 4 health-timeout rollback](acceptance/node4-proxy-v18-2026-12-22/rollback.json)
passed on the third bounded attempt. The first two transfers stalled with
951,520 and 640,224 bytes remaining; both were safely aborted without activating
an incomplete image. Normal uploads recovered between attempts. The third
verified the full target, booted pending verification and automatically returned
to the previous confirmed image after the deliberate health timeout. It resumed
cloud reporting and passed a 256-valid/zero-invalid journal scan. Minimum
main/upload/heartbeat stack margins were 4092/5992/4312 bytes, with zero observed
allocation failures/TLS record misses. Post-OTA portal/retention/recovery checks
remain in progress.

A [production-source build check](acceptance/node4-proxy-v18-2026-12-22/production-build-only.json)
also passed without generated test hooks. It compiled the unchanged accepted
source SHA256 `a22b8ae7a97539d7e12db35b899716281a13652d1c7c4e34f46fc3c8cfe6e337`,
using existing pinned dependencies. Binary size was 1,244,736 bytes; static RAM
94,412 bytes, code report 1,238,165/1,310,720 bytes. Its build-only version is
`84362942f823afc56c25111bedffa4b506fea806`, SHA256
`da5e15b00349291eba0219d7ea93bb52ab3b6941772a2f7c639ef8e69b9ed9fe`.
It was not flashed or published. Release CI must substitute the finalized main
commit version; this compile proof is not an on-device production rollout.

## All four V18 bench gates complete — December 22

Node 4's [four-cycle post-OTA suite](acceptance/node4-proxy-v18-2026-12-22/portal-evidence.json)
passed with three clients completing 3/3/2 valid responses, zero transport
retries/errors, a clean 256-record journal and zero observed allocation failures.
Its [before](acceptance/node4-proxy-v18-2026-12-22/portal-before-stress.ndjson)
and [after](acceptance/node4-proxy-v18-2026-12-22/portal-after-stress.ndjson)
exports retained all thirty original protected records byte-for-byte. Other
common records numbered 163 then 156 during normal acknowledged-record rotation.
The original laptop Wi-Fi was restored and the temporary profile removed.

[Node 4 final export proof](acceptance/node4-proxy-v18-2026-12-22/export-protected-after.json)
read all 634 node/day snapshot records without duplicate IDs. Its thirty
protected records each appeared once and matched the original local sensor,
settings/version/calibration/boot/capture fields. The
[comparison](acceptance/node4-proxy-v18-2026-12-22/export-comparison.json) verified
all twenty exported fields unchanged between the complete 531- and 634-record
snapshots. This is an Atlas-backed application export proof, not an independent
connector query. [Final recovery](acceptance/node4-proxy-v18-2026-12-22/final-drain.json)
passed a zero-queue checkpoint followed by sixty seconds of fresh cloud reporting
with at most two pending records. The test AP was closed.

| Node | Saved calibration | Actual OTA / health rollback | Post-OTA clients / journal | Original protected local records | Database proof / final recovery |
| --- | --- | --- | --- | --- | --- |
| 1 `esp32-d01de2f4e9d4` | `n1-20261125-v1` retained | PASS / PASS | PASS, 3 clients, 256 valid/0 invalid | 30/30 byte-identical | Independent Atlas 30 once / PASS |
| 2 `esp32-7839a3f4e9d4` | `n2-20261126-v2` retained | PASS / PASS | PASS, 3 clients, 256 valid/0 invalid | 30/30 byte-identical | Independent Atlas 30 once / PASS |
| 3 `esp32-986aa3f4e9d4` | `n3-20261126-v1` retained | PASS / PASS | PASS, 3 clients, 256 valid/0 invalid; 1 reset recovered | 30/30 byte-identical | Complete Atlas-backed export, 30 once / PASS |
| 4 `esp32-3013a5f4e9d4` | `n4-20261126-v1` retained | PASS / PASS | PASS, 3 clients, 256 valid/0 invalid | 30/30 byte-identical | Complete Atlas-backed export, 30 once / PASS |

All use confirmed healthy bench version `2273e52bb225dc6144d1ab79c047f550a78f05c7`.
The [12:08 IST dashboard checkpoint](acceptance/node4-proxy-v18-2026-12-22/fleet-complete-checkpoint.json)
shows all four online, sensors/storage ready and their saved calibration revisions.
Current USB observations: Node 1 COM9, Node 2 COM5, Node 4 COM8; Node 3 is powered
separately. Always reverify identity after a cable change. Across all four current
runs, observed upload-task stack margin stayed above 2 KiB with zero observed
allocation failures/TLS record misses. The common negative target/length/hash/
interrupted-transfer gates were exercised on Node 4 V16; V18 did not repeat all
four negative cases on each board. The production source change since V16 is
the upload-task stack budget; negative validation logic is unchanged.

The saved Sensor Testing laptop profile could not connect during a publishing
retry and that SSID was absent from the Windows scan. The attempt restored the
original Wi-Fi/IPv4 and did not alter node settings or saved Wi-Fi profiles.
A subsequent Git push succeeded on the original network, publishing `8436294`.
Test-channel deactivation/redeployment and the finalized production release still
remain to be completed. `main` and the shared fleet manifest have not changed.
No physical brownout, precisely timed flash-write interruption or endurance
certification is claimed. These bench checks support a monitored pilot, with
the remaining equipment-dependent checks documented separately.

## Test channel closed before production publication

Both production and preview `OTA_ACCEPTANCE_REF` settings were blanked after all
four bench gates passed. A new production deployment,
`dpl_EJy73ZbeX8PepDdgKWt7nf2JBmEg`, applies the disabled setting. The
[live canonical-route check](acceptance/node4-proxy-v18-2026-12-22/test-channel-closed.json)
passed: test fixture HTTP 404; normal firmware manifest HTTP 200 with unchanged
stable version `1b42219bcad75930aef5550f9c83df82add388cf`. The production app
source matches the reviewed working-branch source; no database credentials or
node configuration were changed. Existing immutable test deployments remain
historical evidence, not the canonical node fixture source.

Remote main was independently read as
`3588ac0985f81cc9c2f0a03faea35c9cf5f532a2` before publication. The current
working branch is its descendant; all four hardware gates, the clean production
compile and backend cleanup are complete. The finalized source can now be
published by a normal fast-forward main push, followed by release Actions and
actual production rollout verification. [Concise release/operator record](FLEET-RELEASE-2026-12-22.md)
separates bench qualification from that next production rollout.

## Finalized production release published; device rollout in progress

After normal Git CLI main pushes timed out, the connected GitHub fast-forward
API moved main from verified `3588ac0985f81cc9c2f0a03faea35c9cf5f532a2` to
`cd5f751a54bdde909f4856eef75fed8d35e8c76b`, with that exact expected old head
and force disabled. A fresh read verified the new main. Actions
[run 50993640006](https://github.com/rohitlaikhuman8-ui/IOTProject/actions/runs/50993640006)
completed successfully and switched the shared stable manifest only after the
clean production binary was built/published.

[Independent laptop artifact readback](acceptance/production-rollout-2026-12-22/artifact-verification.json)
verified the production version, 1,244,608 bytes, SHA256
`6f9fd34cb00e8922a738ae717f98ffefbd12a580238e76154f66ac92b41a6c87`, and absence
of generated bench/canary command strings. The [manifest](acceptance/production-rollout-2026-12-22/manifest.json)
and [Actions result](acceptance/production-rollout-2026-12-22/actions.json) are retained.
All four saved OTA URLs were read from their accepted portal-settings evidence
and point to the canonical Vercel `/v1/firmware` endpoint; no reconfiguration was
needed. Publication is complete; actual clean-production node rollout is still
being observed at this checkpoint.

The USB observer now supports `--target-version`: it allows a version transition,
checks memory/calibration on every status, and only credits a zero-queue/sixty-
second recovery window on the confirmed requested target. It cannot pass while
the preceding bench version is still running. Existing strict `--version` remains
available for fixed-version checks. Example after exact USB identity validation:

```powershell
python scripts/observe-fleet-node.py --node esp32-d01de2f4e9d4 --port COM9 --target-version cd5f751a54bdde909f4856eef75fed8d35e8c76b --command ota-check --drain --seconds 900 --output work/NEW_NODE1_PRODUCTION_ROLLOUT
```

The command uses the saved normal production manifest, never a test fixture,
and does not reopen the portal, rewrite settings, force a reboot or USB-flash.

## Clean production rollout complete — December 22

All four report production release `cd5f751a54bdde909f4856eef75fed8d35e8c76b`.
The [final fleet checkpoint](acceptance/production-rollout-2026-12-22/fleet-final.json)
shows all online, sensors/storage/time ready, 256 local records, zero queues,
retained calibration revisions and fresh production-version measurements.
[Receipt history](acceptance/production-rollout-2026-12-22/fleet-history.ndjson)
preserves the transition. Node 1 was asked for a normal production OTA check;
its incomplete transfer safely aborted with 310,720 bytes remaining, then
normal automatic retries completed/confirmed the exact production image.
Nodes 2-4 adopted the release through their normal polling without a production
USB flash or settings rewrite.

Production USB [Node 1](acceptance/production-rollout-2026-12-22/node1-usb.json),
[Node 2](acceptance/production-rollout-2026-12-22/node2-usb.json) and
[Node 4](acceptance/production-rollout-2026-12-22/node4-usb.json) verified the
confirmed target, unchanged full calibration versus their saved pre-install
baselines, zero observed allocation/TLS-record failures and all task margins
above 2 KiB. Each observed zero queue followed by sixty seconds of fresh cloud
status with at most two pending records. Observed minimum main/upload/heartbeat
margins were 3228/5992/4312, 5148/7976/4344 and 5276/7864/4428 bytes respectively.
Node 1's values span the observed update transition; the others were observed
on their already-installed production image.

[Node 3 production cloud verification](acceptance/production-rollout-2026-12-22/node3-cloud-stability.json)
observed the same production boot for 265.747 seconds, reaching 294.686 seconds
uptime with its calibration revision, sensor/storage/time readiness, fresh
production measurements and final zero queue. This is not a new direct USB
slot/memory assertion; its complete USB/memory/calibration/rollback/retention
bench qualification passed before production publication. No claim is made
that the earlier thirty acknowledged local records remained indefinitely:
normal bounded rotation continued while the production rollout completed.

The observer's optional transition mode now also preserves a five-second
`progress.json`, prints sanitized OTA progress and honors `cancel-test` for a
normal host-observation stop. It never cancels device verification/rollback or
cuts power. Fixed-version observations retain their existing behavior. The
transition/recovery gate was exercised on Node 1; strict production recovery
was exercised on Nodes 2 and 4. Python compilation passed. These are operating
helper/documentation changes, not another firmware release; documentation-only
main updates must not trigger another fleet flash.

The laptop is back on its original Wi-Fi/IPv4, all temporary test profiles were
removed by their harnesses, and the acceptance pin is disabled in production
and preview configuration. The canonical test endpoint was verified closed.
The accepted firmware source remains SHA256
`a22b8ae7a97539d7e12db35b899716281a13652d1c7c4e34f46fc3c8cfe6e337`.
All code, procedures and public evidence are ready for the final documentation
push to main. Precisely timed write-interruption, measured brownout and endurance
remain separate equipment-dependent work; monitored-pilot limits still apply.
