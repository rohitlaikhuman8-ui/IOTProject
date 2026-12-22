# Four-node firmware qualification and release

All four commissioned nodes passed the sequential V18 bench campaign on December
22. Finalized production release `cd5f751a54bdde909f4856eef75fed8d35e8c76b`
was published by [successful Actions run 50993640006](https://github.com/rohitlaikhuman8-ui/IOTProject/actions/runs/50993640006).
The production manifest and complete binary were read back and verified. All four
nodes now run that production release, are online, and are sending fresh
production-version measurements with synchronized clocks and zero final queues.

| Board | Permanent Node ID | Saved calibration | Current bench results |
| --- | --- | --- | --- |
| Node 1 | `esp32-d01de2f4e9d4` | `n1-20261125-v1` | [PASS](acceptance/node1-proxy-v18-2026-12-22/success.json) |
| Node 2 | `esp32-7839a3f4e9d4` | `n2-20261126-v2` | [PASS](acceptance/node2-proxy-v18-2026-12-22/success.json) |
| Node 3 | `esp32-986aa3f4e9d4` | `n3-20261126-v1` | [PASS](acceptance/node3-proxy-v18-2026-12-22/success.json) |
| Node 4 | `esp32-3013a5f4e9d4` | `n4-20261126-v1` | [PASS](acceptance/node4-proxy-v18-2026-12-22/success.json) |

Each node independently passed actual HTTPS manifest/binary OTA through Vercel,
confirmed healthy boot, intentional health-timeout rollback, four post-OTA
stress cycles with three concurrent portal clients, cache invalidation, client
abort recovery, and a 256-valid/zero-invalid journal. Every node retained its
original thirty protected local records byte-for-byte. Its queue reached zero,
then maintained sixty seconds of fresh cloud reporting with at most two pending
records. All four were online in the [final bench dashboard checkpoint](acceptance/node4-proxy-v18-2026-12-22/fleet-complete-checkpoint.json).

Nodes 1–2 have independent Atlas queries proving thirty protected IDs once each.
Nodes 3–4 used complete authenticated Atlas-backed daily exports while the
independent connector was unavailable; all twenty exported fields were unchanged
and matched the available original local fields. Transient OTA stalls and one
recovered Node 3 portal-client reset remain in the evidence. No acceptance
threshold was weakened. See the [full chronology and limitations](MULTITAB-JOURNAL-AND-OTA.md).

The accepted production source SHA256 is
`a22b8ae7a97539d7e12db35b899716281a13652d1c7c4e34f46fc3c8cfe6e337`.
The healthy bench version is `2273e52bb225dc6144d1ab79c047f550a78f05c7`;
it is a test identifier, not the finalized production release commit.
The production source has a 12 KiB upload-task stack, bounded ten-record portal
cache, transport admission control and journal diagnostics. The production
build excludes the RAM-only fixture selector and forced-health-failure hooks.

The [production manifest](acceptance/production-rollout-2026-12-22/manifest.json)
points to a 1,244,608-byte image with SHA256
`6f9fd34cb00e8922a738ae717f98ffefbd12a580238e76154f66ac92b41a6c87`.
[Artifact verification](acceptance/production-rollout-2026-12-22/artifact-verification.json)
checked exact length/hash, embedded release version and absence of generated
bench/canary command strings. [Actions evidence](acceptance/production-rollout-2026-12-22/actions.json)
records successful build, binary publication and shared-manifest switch.
The main update used GitHub's normal fast-forward API with an exact expected-head
check after CLI network timeouts; no force update was used.

## Production rollout verification

The [final dashboard receipt checkpoint](acceptance/production-rollout-2026-12-22/fleet-final.json)
shows all four on `cd5f751`, with storage/sensors/time ready, 256 local records,
zero pending records and fresh measurements tagged with the production version.
[Receipt history](acceptance/production-rollout-2026-12-22/fleet-history.ndjson)
preserves the transition from the bench version. Node 1 received a normal serial
`ota-check` request and completed automatic retries; Nodes 2–4 updated through
their normal polling. No production USB flashing or settings changes were used.

| Node | Production verification |
| --- | --- |
| 1 | [USB confirmed slot, memory gates, exact saved calibration and sixty-second recovery](acceptance/production-rollout-2026-12-22/node1-usb.json) |
| 2 | [USB confirmed slot, memory gates, exact saved calibration and sixty-second recovery](acceptance/production-rollout-2026-12-22/node2-usb.json) |
| 3 | [Cloud production-version/measurement proof and stable boot observation](acceptance/production-rollout-2026-12-22/node3-cloud-stability.json) |
| 4 | [USB confirmed slot, memory gates, exact saved calibration and sixty-second recovery](acceptance/production-rollout-2026-12-22/node4-usb.json) |

Node 3 remained on the same production boot for 265.747 seconds of cloud
observations, reaching 294.686 seconds uptime with fresh measurements and its
saved calibration revision. This exceeds the health-timeout observation window;
it is cloud verification, not a new USB assertion of its slot or memory counters.
Its full USB/memory/calibration/rollback/retention bench checks passed earlier.
The protected-thirty exact local retention checks apply to the bench campaign;
older acknowledged records continued normal bounded rotation during the later
production rollout. They were not silently substituted as a new retention test.

Startup `setup` mode after OTA is expected: the configured startup portal opens
for its normal window while saved Wi-Fi and cloud reporting continue. It does
not mean the node is offline, and settings do not need re-entry. Firmware stays
at this release across documentation-only main commits.

The temporary pinned acceptance reference has been blanked in production and
preview settings. Production dashboard deployment
`dpl_EJy73ZbeX8PepDdgKWt7nf2JBmEg` applies that configuration. The
[live cleanup check](acceptance/node4-proxy-v18-2026-12-22/test-channel-closed.json)
verified that the canonical test endpoint returns 404 and the previous stable
manifest remains available. Older immutable test deployments are historical
evidence; devices use the canonical production URL.

The existing GitHub Actions workflow builds on finalized `main` pushes that
change `firmware/**` or its release workflow. It embeds the main commit SHA,
publishes the binary, then switches `firmware-latest/manifest.json`. Documentation
only commits do not flash nodes. Nodes poll automatically at 15 minutes plus up
to 30 seconds after a successful check; failed checks retry at two minutes plus
up to 30 seconds. Keep every board powered and connected during rollout.

For a release, verify the Actions result, manifest version/size/SHA256, and actual
device versions/calibration/fresh cloud reporting. Where USB is available,
`status` reads identity and `ota-check` requests the normal production check;
neither requires reopening the setup portal or rewriting settings. Discover the
current COM port and require an exact Node ID match first. Never use bench
rollback fixtures as the shared fleet manifest.

Settings, Wi-Fi credentials and calibration remain persistent across these
updates. ADXL345 wiring remains SDA→GPIO21, SCL→GPIO22, VCC→3V3, GND→GND. USB
port numbers are temporary observations, not board identities. Setup, password
changes, node addition/removal and recovery are covered in the
[operating manual](OPERATING_MANUAL.md), [operations guide](OPERATIONS.md), and
[troubleshooting guide](TROUBLESHOOTING.md).

This qualification supports a monitored pilot. Precisely timed flash-write
interruption, measured brownout and endurance certification remain unverified
with the available USB-only equipment. Do not treat ordinary unplugging or the
intentional health-timeout test as those missing physical tests.
