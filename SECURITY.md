# Security checks

`python3 security/audit.py` verifies the pinned CDN resources and queries OSV
for the npm versions and FFmpeg source commit in the inventory. The scheduled
GitHub workflow runs weekly and also runs when the inventory or core changes.
Asset integrity and OSV advisories are reported as separate jobs. A matching
advisory fails the OSV job even when all asset hashes match.
An OSV result applies to the package or commit queried. Check the affected
configuration against the browser build. No match can also indicate limited
database coverage. This inventory covers the main runtime dependencies, with
linked native dependencies documented in the upstream core NOTICE.

Public Office tool pages are intended for top-level use. On GitHub Pages they
remain hidden when embedded in a frame. For hosts supporting custom response
headers, send `Content-Security-Policy: frame-ancestors 'none'` on the top-level
tool pages and `frame-ancestors 'self'` on `file-tools/video-sandbox.html`. Keep
the sandbox page's no-network CSP. The response header also protects when
script execution is unavailable.

The video core and fonts are downloaded and verified where applicable before
input bytes are sent to the sandbox. The sandbox uses an opaque origin and
creates a blob Worker under a `connect-src 'none'` policy. The verified WASM
bytes are passed directly to WebAssembly. The sandbox and worker source are
available in this repository.

The media pipeline restricts probing and conversion to MOV/MP4, Matroska/WebM,
AVI and DHAV, and to the virtual file protocol. It declines detected encrypted
ISO BMFF headers, removes dynamic HDR10+ frame metadata before encoding, and
restarts stalled workers. Previous OSV scans listed advisories against the FFmpeg 9.0.2 source
commit; see the dated reviews below. In particular, an upstream advisory may cover network or hardware
interfaces that are unavailable in this WebAssembly build. Application controls
reduce reachability or impact and should be evaluated separately from upstream
patch status.

## FFmpeg advisory review (2026-11-16)

[Audit 43845183628](https://github.com/perryamos941-tech/office-tools/actions/runs/43845183628)
verified all four CDN asset digests. OSV reported these eleven findings for the
FFmpeg 9.0.2 source commit. The OSV job remains red while the source findings
are reported. The review below is scoped to the website's WASM build and
processing paths.

| OSV findings | Website-specific status |
| --- | --- |
| CVE-2026-107675, CVE-2026-107696 | SFTP and RTSP networking paths are unavailable in the offline WASM build. The site allows only the virtual file protocol. |
| CVE-2026-125202, CVE-2026-125219, CVE-2026-125237, CVE-2026-125239, CVE-2026-125248, CVE-2026-125249 | The affected VAAPI, VDPAU, DXVA and Vulkan acceleration or encoding paths are unavailable in this WASM build. The core reports an empty hardware acceleration list and the site uses software H.264 encoding. |
| CVE-2026-107677 | The DASH demuxer is excluded by the application's input allowlist for both probing and transcoding. |
| CVE-2026-107676 | Open for this build. The worker filters dynamic HDR10+ frame side data before encoding. This does not establish that every parsing or serialization path is covered. An [upstream fix](https://code.ffmpeg.org/FFmpeg/FFmpeg/commit/2c2f6e96e31795ae95a8f8323a493ffbc493111f) is referenced by [NVD](https://nvd.nist.gov/vuln/detail/CVE-2026-107676). |
| CVE-2026-107678 | Open for this build. The worker rejects detected encrypted ISO BMFF headers before passing input to FFmpeg. A watchdog terminates stalled workers, limiting the impact if a parsing error is encountered. See [NVD](https://nvd.nist.gov/vuln/detail/CVE-2026-107678). |

At the time of the November 16 review the registry's latest Project516 single-thread core was
0.18.0. Reassess both open findings when a verifiable replacement build is
available. Test DAV and MP4 input, fixed and rolling timestamps, and H.264/AAC
output before adopting a replacement.

## Follow-up (2026-11-23)

[Scheduled audit 45160476818](https://github.com/perryamos941-tech/office-tools/actions/runs/45160476818) passed asset integrity and reported twelve FFmpeg source advisories. The additional finding is CVE-2026-125064 in the G.726 decoder. The worker now inspects stream headers with FFprobe stream discovery disabled before any decoder-based probing or conversion, rejects G.726 streams, repeats the 128 MiB input cap in the isolated worker, and limits individual FFmpeg allocations to 128 MiB.

The [OSV description](https://osv.dev/vulnerability/CVE-2026-125064) describes a 268435392-byte crafted G.726 chunk. These application controls reduce reachability while the upstream core version remains unchanged. All twelve upstream findings remain visible in the audit.

## Follow-up (2026-11-30, v4.25)

[Scheduled audit 46413403377](https://github.com/perryamos941-tech/office-tools/actions/runs/46413403377) passed CDN integrity but reported additional FFmpeg 9.0.2 source advisories. [Project516 v0.19.0](https://github.com/Project516/ffmpeg.wasm/releases/tag/v0.19.0), released November 23, builds FFmpeg 9.1 at commit `74e4393595cf2b5857f0da925c4e0dd74ea306e5` according to its tagged Dockerfile. The [upgrade preflight](https://github.com/perryamos941-tech/office-tools/actions/runs/46414892492) independently checked the npm tarball against registry SHA-512 metadata, compared both UMD assets with CDN bytes using SHA-384, and found no matching OSV advisories for the new npm version or FFmpeg commit. npm metadata did not provide gitHead; the upstream tag and Dockerfile establish the declared source version, not independent reproducible-build attestation.

The website pins the new assets and hashes, updates both CSP allowlists and third-party notices, and retains the existing sandbox, protocol, input-size and codec restrictions. The normal audit still fails on any matching advisory; no finding is suppressed. No OSV match is not a guarantee of vulnerability-free code. Browser-level DAV, MP4, and timestamp regression tests remain necessary.
