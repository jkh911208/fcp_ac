# PROGRESS

Running state of the project. Read this first after a break — it is meant to be enough on its own.
Plan of record: [FCP_CAPTION_SPEC.md](FCP_CAPTION_SPEC.md). Working rules: [CLAUDE.md](CLAUDE.md).

**Last updated:** 2026-12-08 · **M0–M3 and M5 are done. M4 is deferred by the user.**
The extension runs in Final Cut Pro's sidebar and the whole round trip has been verified by hand:
drag a project in, get Korean captions on the timeline, as captions or titles or both, styled.
Signed, notarized and published from this Mac; GitHub only hosts the file.

**Scope change (2026-09-09, user's decision), now shipped:** the panel offers **captions and
titles**, not just captions. Spec §4.2 puts styled title templates out of v1 — reversed, because
Final Cut Pro's caption inspector offers no font control at all while its Subtitle *title*
template offers every one. Both are wanted and they coexist on one timeline, so "both" is a real
option and not a compromise. **Final Cut Pro does render the `text-style` written into a caption**
— 40pt Helvetica in yellow came through — it simply gives no way to change it afterwards; what
titles add is editability inside FCP. The title effect `uid` came from a real export
(`Fixtures/title_subtitle.fcpxml`), never from memory.
**Repo:** <https://github.com/jkh911208/fcp_ac> · **Site:** <https://jkh911208.github.io/fcp_ac/>

> Bootstrap note: this first commit was made directly on `main` in the main working tree, because
> the repo and its remote did not exist yet. From M1 on, the rule in `CLAUDE.md` applies —
> every change is cut as a worktree off `origin/main` and lands through a PR.

## Where it stands

M0 (the transcription spike) is complete and verified end to end on this machine:
Korean audio → WhisperKit → caption units → `.srt`.

Smoke run, 18.6s of synthesized Korean speech (`say -v Yuna`, no copyright encumbrance):

| | |
|---|---|
| First run (model download included) | 600s — ~600MB of `openai_whisper-large-v3-v20240930_turbo` |
| Second run (model cached) | **5.8s**, most of it CoreML model load |
| Output | 31 words → 7 captions, transcript accurate, splits landed on sentence boundaries |

## Done

### M1 — FCPXML layer (this branch)

The schema was learned from a real Final Cut Pro 12.3 export, now committed as
`Fixtures/caption_one_clip.fcpxml` (see `Fixtures/README.md` for how it was made and what was
redacted). **The spec's guess was wrong on the one attribute that matters**: the caption role is
`iTT?captionFormat=ITT.ko`, not `iTT?captions.ko`.

- `FCPTime` — exact rational seconds, parsed and printed the way FCP writes them (unreduced,
  `180180/60000s`, `0s`). Frame alignment with a **named rounding policy**: a caption's start
  rounds down and its end rounds up, so quantization can only show a caption early and hold it
  long, never clip a word.
- `FCPXMLReader` — version, sequence (project/event/format/frameDuration/duration/tcStart), clips
  (asset id, media URL, offset/start/duration, lane, the asset's own frame duration) and any
  captions already attached. Tolerant of unknown elements, strict about what it needs, and it says
  which attribute was missing. Handles a bare dropped clip with no project around it.
- `FCPXMLWriter` — **edits the document FCP gave us** rather than composing a new one, so the
  version, resources, media bookmarks and everything we don't understand survive untouched.
  Captions are appended (never destructive), clamped to the clip, given collision-free
  `text-style-def` ids, and the language drives the role.
- **Output is validated against Apple's own DTD** — `FCPXMLv1_14.dtd`, shipped inside Final Cut
  Pro — as part of the test suite. That check is skipped (visibly) where FCP isn't installed,
  never silently passed.
- 53 tests, all green.

Two bugs this caught, both now frozen as tests: `FCPTime` arithmetic overflowed `Int` on FCP's
~1-hour caption `start` values (fixed by working over the least common denominator), and
Foundation writes `standalone="yes"`, which makes Apple's DTD reject every pretty-printed
document.

### M1 — audio extraction and the full pipeline (this branch)

- `AudioExtractor` — AVFoundation only (`AVAssetReader` → 16 kHz mono WAV), which is what makes
  video files work at all: WhisperKit loads audio through `AVAudioFile`, and that cannot open a
  `.mov`. Extracts only the range the clip actually uses, so trimmed-away footage isn't captioned.
- `CaptionPipeline` — FCPXML in, captioned FCPXML out, with staged Korean progress text. This is
  the piece the extension panel will drive; the CLI drives it today.
- `fcpcaption-cli` now takes either: a `.fcpxml`/`.fcpxmld` (→ `*.captioned.fcpxml` to re-import)
  or a media file (→ `.srt`).

**Verified on the user's own 24.5s Korean clip:** 41 words → 5 captions in 5.9s with the model
cached, and the output validates against Apple's DTD. Two bugs that only appeared when running it
for real, both now tests:
- our captions landed on lane 1 **on top of a caption the editor had already typed there**. The
  writer now picks the first free lane, so the editor's work is never overlapped.
- frame quantization (start rounds down, end rounds up) made two adjacent captions overlap by a
  frame even though they didn't overlap in seconds — invalid on one caption lane.

### M2 and M3 — both routes work end to end (2026-09-09)

Every step below was run in real Final Cut Pro, on a real project.

**Caption file — the everyday route.** Save an `.itt`, then **File ▸ Import ▸ Captions…**: the
captions land on the project already open, tagged Korean, no dialog and nothing duplicated. SRT
does the same but arrives tagged **English**, because SubRip has nowhere to record a language.

**FCPXML — the route that carries styling.** Drag the project onto the panel, transcribe, **Final
Cut Pro로 보내기**, choose the library, **Replace** — and the project the editor was working in is
updated in place. Captions, titles, or both, with every text attribute Final Cut Pro renders.

Two dialogs on that path cannot be removed, and both are Apple's design:
- the **Open Library** dialog is documented as always appearing for an Apple Event import;
- **Replace** is the choice FCP offers when the incoming items match existing ones — which is
  exactly what we want it to notice.

What made the difference between "a copy appears" and "your project is updated" was wrapping the
project back into its own event and library, read from `FCPXHost`. That, in turn, needed the
**automation permission**: without it every host property returns nil, with no error and nothing in
any log. Two fixes were attempted against that silence before a file-based trace named the cause in
one line. `os_log` from this extension does not reach `log show` at all.

**Programmatic write-back does not exist** at any point: the host API is read-only and Final Cut
Pro's scripting dictionary has one `get` command. A caption file cannot be delivered by `open`
either — FCP refuses it, declaring no caption UTIs.

**Bugs this found, none of which a test would have caught first:**
- captions appended after `audio-channel-source` broke the DTD's child order, and FCP rejected the
  whole import;
- a trailing `<br/>`, copied from the reference export, added an empty third line and turned every
  caption red;
- a clip's `start` is a **timecode**, so a DJI file shot at 17:12 asked AVFoundation for the
  61,920-second mark of an 1,101-second recording;
- titles are measured on **two different grids at once** — position on the clip's rate, length on
  the sequence's — which took two rounds to see because the fixture was only read halfway;
- reopening the panel does not restart the extension, so anything asked once in `viewDidLoad` was
  never asked again.

### Transcription is not repeatable, and that is the right trade (2026-09-09)

Running the same 18-minute clip twice through the same model produced transcripts only **53.9%**
alike — a bigger gap than between large-v3 and turbo (60.2%). **Every quality comparison made
before this was reading noise, including one that nearly changed the default model.**

The cause, isolated on a 3-minute clip with each setting run twice:

| Setting | Time | Same output twice? | Captions |
|---|---|---|---|
| 16 workers, 5 retries (WhisperKit default) | 22.3s / 23.0s | no — 91.8% alike | 47 / 41 |
| 1 worker, 5 retries | 18.9s / 21.2s | no — 82.2% alike | 32 / 46 |
| 16 workers, **0 retries** | 14.8s / 14.0s | **yes — byte-identical** | 32 / 32 |

It is the **temperature fallback**, not concurrency: above zero temperature the decoder samples,
and each window prompts the next, so one sampled token propagates. Fewer workers made it worse.
WhisperKit samples with `Float.random(in: 0..<1)` and exposes no seed, so there is no way to have
both without forking the dependency.

**Turning the retries off is not the answer.** In that clip the two settings agreed exactly for
117 seconds, and then the no-retry run went almost silent for the remaining minute — a third of
the clip lost, which is also why it looked faster. The retries recover a window whose decode has
collapsed; without them the collapse is permanent.

So the default keeps them, and both parameters are exposed in Settings with the trade-off written
out. A caption that shifts between runs is a nuisance; a minute of missing dialogue is a broken
subtitle track.

### Local model speed, measured on 18m20s (2026-09-09)

Nothing else running, model already downloaded and compiled:

| | large-v3 | large-v3-turbo |
|---|---|---|
| Time | 456s (0.40× real time) | **118s (0.11×)** |
| Download | 3.0 GB | 1.5 GB |
| First run also | ~10 min Neural Engine compile, 6.3 GB RAM | shorter |

**Turbo is 3.9× faster, and that number is solid.** Which of them transcribes Korean better is
**not** something these measurements can answer — the run-to-run variance swamps the difference.
large-v3 stays the default on the strength of the model card (turbo is large-v3 with its decoder
pruned from 32 layers to 4, for "minor quality degradation"), not on the strength of anything
measured here. Settling it properly would need a reference transcript and several runs per model.

### M1 — the panel, and what the SDK settled (this branch)

The user installed the **Workflow Extensions SDK v1.0.3** (2026-09-09). Reading it answered the
project's biggest open question, and it is not the answer the spec hoped for:

> **The host API is read-only.** `FCPXHost` exposes the timeline playhead, the active sequence's
> name/start/duration/frameDuration/timecodeFormat, and library/event/project names and UIDs.
> There is **no API to send FCPXML — or anything — back into Final Cut Pro.** Spec §10's top rung
> (captions injected straight into the open project) is unreachable with the public SDK. Delivery
> has to be an FCPXML the user imports, or one dragged from the panel into the timeline.

Also learned, all from the SDK itself rather than documentation: the extension must **not** link
`ProExtensionHost` (headers only, no binary); it needs Hardened Runtime exceptions and an Apple
Events scripting-target entitlement; and **SDK v1.0.3 may not work under the Swift 6 runtime**,
so the extension target stays on Swift 5 while the packages remain Swift 6. All of it, with the
click path, is in `docs/XCODE_SETUP.md`.

- `FCPCaptionUI` — the panel as a package target, so it compiles, renders and tests without the
  extension existing. `PanelModel` is an explicit state machine (waiting / reading / ready /
  working / finished / failed), which is what keeps a real-looking value from flashing before the
  data arrives. 9 tests.
- `PanelPreview` — renders every state to PNG in both appearances. This is how a design change
  gets looked at before it ships, per `CLAUDE.md`.

### M0 and setup

- **Repo, rules, CI.** `CLAUDE.md` (ported from the sibling `shiftly` repo and adapted to
  Swift/Xcode/FCP), `.claude/settings.local.json`, `.gitignore`, MIT `LICENSE`, bilingual READMEs,
  GitHub Actions: `ci.yml` (build + test `FCPCaptionCore`) and `pages.yml` (deploy `site/`).
- **`FCPCaptionCore` package** — Swift 6 language mode, macOS 15, no UI/FCP dependency.
  - `CaptionBuilder` — the §8 Korean rules. 23 tests, all passing, run in ~1ms.
  - `SRTWriter`, `TranscriptWord`/`TranscriptSegment`/`Caption`, `TranscriptionEngine` protocol.
  - `WhisperKitEngine` — model download into `~/Library/Application Support/FCPCaption/models`,
    progress, cancellation. **Two local models, matching what the cloud engine lists:**
    `large-v3-turbo` (1.5 GB, the default — WhisperKit's own macOS recommendation) and `large-v3`
    (3.0 GB). Both use WhisperKit's `_turbo` folder, which is a macOS compute optimisation of the
    same weights rather than a different model. Identifiers verified against the repository, and
    both folder URLs answer 200.
- **`fcpcaption-cli`** — the M0 spike tool, and the fastest way to re-check quality later.
- **Landing page** — live at <https://jkh911208.github.io/fcp_ac/>, deployed from `site/` by
  `pages.yml`. Bilingual (KO default), reads the latest release from the GitHub API and links its
  `.dmg` asset; with no releases published it renders the honest "no build published yet" state.
- **Verified after push:** CI green on `macos-15`, Pages deployed, and a fresh `git clone` of the
  repo builds and passes all 23 tests — which is what caught a `.gitignore` `Models/` rule that had
  silently excluded `Sources/FCPCaptionCore/Models/` from the first commit.

## Not done / open questions

- **The Xcode side of M1.** No Xcode project, no app target, no extension target — that work is
  GUI-bound and waits on the user (below). The FCPXML layer underneath it is done.
- **Fixture (b) — what FCP actually hands the extension on drop — is still missing**, because
  getting it needs the extension to exist. The reader is written to tolerate that shape (clip with
  no project around it) but that tolerance is checked against a synthetic document, not a real one.
  Re-verify the moment the panel receives its first real drop.
- **Whether a two-line caption may be one text run** is unverified. FCP splits its own line breaks
  into separate runs; we write `line1\nline2` in a single run, which the DTD accepts. If FCP
  imports it wrong, mirror the fixture's run-per-line shape.
- **Chunking is not implemented.** `AudioExtractor` writes one file and WhisperKit windows it
  internally, which is fine on device. The spec's 5-minute chunks with 2s overlap are still needed
  for the OpenRouter engine (upload size) — build them when M4 makes the requirement concrete.
  A 60-minute clip has not been tried; 16 kHz mono float for an hour is ~230 MB in memory.
- **Timing accuracy is still unmeasured.** The spec's ±0.3s bar (§15.2) has not been checked
  against anything; that needs the playhead and a human ear, and it is in `docs/MANUAL_TEST.md`.
  Transcription quality itself is now measured on 18 minutes — see the model comparison above.
- **A 60-minute clip has not been tried.** Extrapolating, large-v3 would take ~22 minutes and hold
  about 230 MB of audio in memory.
- ~~The caption language of an imported `.srt` is unverified.~~ **It arrives as English.** Final
  Cut Pro's own caption inspector says `Format SRT | Language English`, because SubRip has nowhere
  to record a language. Fixed by writing **iTT** instead: `Fixtures/caption_korean.itt` is a real
  FCP export, and `ITTWriter` reproduces it — `xml:lang` on the root, SMPTE timecodes counted in
  nominal frames, the 1000/1001 pulldown multiplier. The CLI now writes an `.itt` next to the
  FCPXML, which is the file that reaches the already-open project with no dialog.
- ~~**M2 is the project's real risk** and is untouched.~~ **Answered** — both routes work; see
  "M2 and M3" above. The `.itt` route reaches the already-open project with no dialog at all.

### M5 — the release (2026-09-09)

`Tools/package_release.sh` builds Release, signs the appex before the app that contains it,
verifies the signature, refuses to continue if library validation crept back onto the extension
(the SDK does not work with it), builds and signs the dmg, notarizes, staples, and re-checks the
result the way Gatekeeper will. With a version argument it also publishes to GitHub Releases —
that step is file hosting only. The build has to happen on this Mac because Apple's Workflow
Extensions SDK cannot be installed on a hosted runner, so the tag-triggered CI build the user
asked about is not possible; `.github/workflows/ci.yml` runs the package tests and nothing more.

Signing identity, team id and notary profile all come from the environment, so no secret is ever
written into the repo. What exists on this Mac: `Developer ID Application: Gyuhyong Jeon
(S597P43HS4)` and a `notarytool store-credentials` profile named `fcpcaption`.

Two bugs, both found by actually running it rather than reading it.

**The script could never have run on this Mac.** Under `set -u`, macOS's bash 3.2 treats an empty
array's `"${arr[@]}"` as an *unbound variable*, so the optional-keychain argument aborted every
local release at the signing step. Guarded with `${arr[@]+"${arr[@]}"}` and checked in bash 3.2
itself, both empty and non-empty. This is "a guard that could not run is a FAILURE" wearing a
different hat: the empty case was the normal case, and it had never been exercised.

**v0.1.0 stapled the dmg but not the app inside it** (found by installing the published dmg and
running `stapler validate` on `/Applications/FCPCaption.app`, which said it had no ticket). A
ticket belongs to one artifact, and the app is the part that survives installation — so Gatekeeper
had to ask Apple over the network at first launch. Online that is invisible, which is why it
passed every check made at the time; offline or behind a firewall it blocks the first launch of a
brand-new app. **v0.1.1** notarizes and staples the app first, builds the dmg from the stapled app,
and refuses to continue if the copy into the image lost the ticket. `cp -R` is now `ditto` for the
same reason. The lesson is the one this file keeps relearning: check the artifact a user ends up
with, not the one the script last touched.

### The drop that sometimes did not arrive (2026-09-09)

Reported as "opening the extension for the first time, dragging a project sometimes does nothing;
closing and reopening fixes it." The cause was `HostContext.refresh()` being called **synchronously
from inside `draggingEntered`**. Every property read there is a synchronous call into Final Cut
Pro — which is itself blocked waiting for that callback to return — so the main thread stalled for
about two seconds, and a mouse release inside that window meant `performDragOperation` was never
called at all. The drop was simply gone.

The evidence is in the log and `host-trace.txt` together, and it inverts the obvious guess:

| host lookup | elapsed | drop |
|---|---|---|
| `activeSequence` resolved | ~2 s | **lost**, 3 times out of 3 |
| `activeSequence` nil | immediate | delivered, 3 times out of 3 |

**It only failed when it worked.** A lookup that resolves a sequence, its event and its library
does far more cross-process work than one that finds nothing. And that is why reopening the panel
"fixed" it: the panel takes focus, Final Cut Pro then reports no active sequence, the lookup
returns at once — the drop lands *because the project context was given up*.

Fixed by taking the host lookup off the drag path entirely: `performDragOperation` reads the
pasteboard (local, fast) and hands it on one runloop turn later, and the refresh happens after the
drop is accepted, while Final Cut Pro is still frontmost. `read()` now records its own elapsed time
in the trace, so a return of this is visible rather than inferred.

Not coverable by a unit test — it is AppKit drag callbacks, outside the package. It is a checklist
item in `docs/MANUAL_TEST.md` §2a instead, written so it fails loudly: drop with a *fast* release,
five times, and check the log shows `using pasteboard data` after every `drag entered`.

**Also:** re-signing with Developer ID gave the app a new identity, so the automation permission
granted to the earlier ad-hoc build no longer applies. It has to be granted again in System
Settings ▸ Privacy & Security ▸ Automation. Worth expecting after any signing-identity change.

### Settings moved into the panel (2026-09-09, user's decision)

They were behind a gear button that opened a full-screen settings view. In a 300pt sidebar that is
a small target hiding most of what the panel does, and the panel had a screenful of empty space
under the button anyway. Everything is now one scrolling column: state on top, every setting below
it, dimmed and non-interactive during a run. The `이 Mac에서 · large-v3` footer went with it — the
model radio group says the same thing, in place.

Rendered before/after first, per `CLAUDE.md`. `swift run PanelPreview <dir> [light|dark]` writes a
PNG per state and is how any further change here should be reviewed.

### Bug reports carry their own evidence (2026-09-09)

**문제 신고** in the panel — and **이 오류 신고하기** on a failure, with the error already in hand —
collects a zip and opens a prefilled GitHub issue. What goes in: Mac model, CPU, core split, RAM,
macOS version *and build* (the ANE cache is keyed to the build), FCPCaption's version, what the
ProExtension host says it is, this process's own `OSLogStore` entries, and `host-trace.txt`.

Everything is read in-process — `sysctlbyname`, not a spawned `sysctl`, because a sandboxed
extension cannot spawn anything — and the zip comes from `NSFileCoordinator(.forUploading)`, which
is how a sandboxed app makes an archive without a `zip` binary.

**Nothing is uploaded.** The user saves a file they can open and read, Finder reveals it, and an
issue opens for them to edit before posting. A token shipped inside the app to upload on their
behalf is a token anyone can extract from the app, and this project promises no server and no
telemetry — so the person who decides what leaves the machine is the person whose machine it is.
A test pins the report's rows by name, so adding a serial number or a user name fails the build
rather than shipping quietly in everyone's reports.

### What a real 121-clip project exposed (2026-09-09)

A run failed with "클립 구간이 원본 미디어 범위를 벗어났습니다" and the diagnostics zip — the feature's
first real use — carried enough to start, but not to finish: it took the user's exported FCPXML to
find the cause. Three separate bugs came out of it, in rising order of seriousness.

**One clip's failure threw away the whole run.** `try await caption(clip:)` propagated, so a single
odd shot in 121 discarded four minutes of transcription. Clips are now attempted independently and
what fails is reported by name. A run of exactly one clip still rethrows the original error rather
than a summary of it, so callers keep the case they used to match on.

**Retimed clips were transcribed from the wrong second.** Five clips carried a `<timeMap>`; their
`start` is in the retimed *output's* time base, not the media's. One started past the end of its
media and failed loudly. The other four did not — they were quietly captioned from the wrong part
of the file, with nothing to show for it. They are skipped now, with the reason shown. Mapping them
properly is not a ratio: `timept interp="smooth2"` is a curve, and a freeze frame in this export
reads (0,0) (2.73,2.73) (172800,2.73) (172800,2.75) — a "speed" of 0.0000159. Guessing produces
captions that drift with nothing to reveal that they are wrong, which is worse than not producing
them. Real retime support needs a fixture recorded for it.

**Connected clips were never read at all.** `spineClips` walked only the direct children of
`<spine>`, and a connected clip — a separate mic recording synced under the picture — is a child of
the clip it hangs from. In this project that was 49 clips, 47 of them audible and 45 tagged
`dialogue`: 2.8 minutes of speech that no caption would ever have covered, with no error and no
count to notice. The reader now descends into them; the project went from 72 clips seen to 121, and
from 52 captionable to 99.

Also skipped now: clips muted at -96 dB (13 of them here). Captioning audio the finished video does
not contain is not a service.

The diagnostics zip logs the whole clip table — element, ref, offset, start, assetStart, mediaStart,
duration, media file, whether a bookmark is present, and the skip reason — plus the media's real
duration next to the range asked for. The same failure now needs no XML export.

`Fixtures/retimed_and_connected.fcpxml` freezes all of it, cut from that real export and validated
against Apple's DTD.

### Telling people a new version exists (2026-09-09, user's decision)

The panel asks GitHub's public releases endpoint whether anything newer is published, and if so
shows one row with a link. It cannot install: the extension is sandboxed and cannot replace
`/Applications/FCPCaption.app`, and the host app the user would have to launch to do it is the app
they never launch. An updater that pretended otherwise would fail where nobody could act on it.

Sparkle was the alternative and was turned down: a second SPM dependency (which needs approval),
EdDSA keys and an appcast to generate in the release script, and the same sandbox problem at the
end of it.

**This changes a promise the README made** — "no network calls at all except model downloads" —
so the README, the Korean README and the site now say there are two, name them, and say what each
carries. It is a setting, default on, and nothing about the user is in the request: no account, no
identifier, no body. Version comparison is numeric, so 0.1.10 sorts after 0.1.9, and a version it
cannot parse is never called newer — a missed notification beats offering an "update" that is
older.

### Captions with no background (2026-10-13, user's request)

The background colour could already be removed — its colour well takes opacity — but the opacity
slider sits at the bottom of the system colour panel, where nobody finds it. **배경 없음** is now a
checkbox next to 배경색. It is not a new setting: it sets the background's alpha to 0, which both
formats already carry (`backgroundColor="0 0 0 0"` in FCPXML, `tts:backgroundColor="#00000000"` in
iTT), and unticking it brings the chosen colour back opaque. The well stays in place, dimmed, so the
rows below don't jump. Tested in `CaptionStyleBackgroundTests`, including Apple's DTD.

**Titles were the surprise (tested in FCP, 2026-10-13).** Delivered as titles, the box stayed:
the Subtitle template draws its own rounded box, 85% opaque, and ignores `text-style`'s background
entirely. It goes only when the template's **Background Opacity** parameter is 0. The user cleared
it by hand in FCP and exported the result (`Fixtures/title_no_background.fcpxml`); the writer now
copies that exact `<param>` into every title when 배경 없음 is ticked, and writes nothing when it is
not, so the template keeps its own default.

**Released as 0.1.4 before that check (2026-10-21, user's decision)**, so it can be installed on
another Mac. **Still to verify in Final Cut Pro** (`docs/MANUAL_TEST.md` §2f): that titles written this way come
in with no box, and that **captions** with a transparent `backgroundColor` do too — the caption
route has not been tried yet. Outline width 3 did not show on the titles either; not yet looked into.

### Releases become a .pkg installer (2026-10-21, user's decision)

Updating 0.1.3 → 0.1.4 on a second Mac by dragging out of the dmg (*Replace*) made the extension
**vanish from Final Cut Pro**, through FCP restarts. An app copied from a downloaded dmg is
quarantined, and macOS does not load a quarantined app's extensions until the app is launched —
and nobody launches FCPCaption.app. Ejecting the dmg and launching the app once brought it back.

`Tools/package_release.sh` now builds a signed, notarized **`FCPCaption.pkg`** instead: no
quarantine on the payload, no Replace/Keep Both question, an update is *Continue ▸ Install*. It
turns relocation off (otherwise Installer may update a stray copy in Downloads or DerivedData) and
checks the built package — not the flags — for that, for the `/Applications` install location, and
for the stapled ticket on the app inside. Needs the **Developer ID Installer** certificate, created
2026-10-21. README, README.ko, the site and `docs/RELEASE.md` say two steps now. The site prefers
the `.pkg` asset and falls back to a `.dmg` for old releases.

Released as **0.1.5**, the first `.pkg`. A signed (not notarized) package was first built end to end on this Mac. **Not yet verified:** that the
extension appears on another Mac without launching the app, and survives an update —
`docs/MANUAL_TEST.md` §2g. That needs a published, notarized release.

### Multicam clips (2026-11-04, user's report)

**Every multicam clip failed** with "클립의 원본 미디어 경로를 찾지 못했습니다". An `mc-clip`'s `ref`
names a `<media>` resource holding a `<multicam>`, not an `<asset>`, so the reader found no file at
all. The reader now follows the clip's `mc-source` switched to audio (`srcEnable` `all` or
`audio`) into that angle, finds the angle's `asset-clip` playing where the clip starts, and takes
its file, bookmark and timecode from there. A clip cut to one angle's picture and another angle's
sound is transcribed from the sound angle.

The time arithmetic was read off a real export the user made (`Fixtures/multicam.fcpxml`, cut
from a 124-multicam-clip project), not assumed: angle elements are positioned from **zero** while
an `mc-clip`'s `start` is in multicam timecode starting at `tcStart`. The proof is the multicam's
browser clip, whose `start` is exactly `tcStart` and whose `duration` is exactly the longest
angle's end. Run against the full source project, 120 of its 121 timeline multicam clips now find
their file; the other is muted at -96 dB and is skipped as before. The 146 titles FCP had put on
multicam clips sit on the multicam's 59.94 grid for `offset` and the 60p sequence's for
`duration`, which is what the writer already does once the clip's frame duration is the
multicam's. Tested in `MulticamTests`, including Apple's DTD.

Skipped, with a Korean reason: a clip with no angle switched to audio (`.noAudio`), and one whose
audio angle is a gap, or something other than a plain clip, where the clip starts
(`.multicamAngleUnreadable`) — never observed in the real project. A clip running past the end of
its audio angle is transcribed only as far as the angle goes (`audibleDuration`).

Released as **0.1.6**. **Verified in Final Cut Pro on 2026-11-04** (user's report, `docs/MANUAL_TEST.md` §2h): dragging
the multicam project onto the panel captions its clips. The File ▸ Export XML document carried no
security-scoped bookmark for the camera files, but the document FCP hands over on a drop is
readable by the sandboxed extension. The individual §2h edge cases (an audio angle that starts
later, the whole multicam from the browser) were not reported separately. Compound clips
(`ref-clip` into a `<media><sequence>`) are still not read and most likely fail the same way.

### Detached audio (2026-11-25, user's report)

In a real project **no caption appeared from 7:53 to 13:44**, where only detached audio
plays. Detaching audio in Final Cut Pro turns a clip into ref-less wrappers: the picture becomes a
`<clip>` holding a bare `<video ref=…>`, the sound a connected `<clip lane="-1">` holding a `<gap>`
with `<audio ref=…>` elements anchored to it. The reader looked for a file only in the clip's own
`ref`, found none, and the pipeline skipped all sixteen wrappers (350 s of dialogue) as
"클립의 원본 미디어 경로를 찾지 못했습니다".

The reader now follows a ref-less `<clip>` into its own story elements (`gap`, `video`, `audio`)
and the `<audio>` anchored to them, picks the one playing where the clip starts, and takes its
asset's file, bookmark, format and timecode. Each layer's time is mapped (`t - offset + start`),
not assumed — in the real export every `offset` equals its `start`, so the wrapper's time is the
asset's. A wrapper with no `<audio>` at all — the picture half — is now `.noAudio` instead of a
path error. Audio that does not cover the clip's start, or that has no `start` to map with, is
`.wrappedAudioUnreadable`, with a Korean reason; neither was seen in the real project.

The writer used to identify a clip by `ref` + `offset` alone, which cannot find a ref-less clip at
all and can confuse two wrappers that share a parent-relative offset. It now also compares lane,
`start` and `duration`, and refuses (`clipNotFound`) rather than guessing when that still leaves
more than one.

**First test in Final Cut Pro (2026-11-26): still no captions there.** The logs showed the reader
fix working — all sixteen wrappers were transcribed from the right second of the file — and the
re-exported project showed where they went: titles had been written to 21 connected clips (the
detached audio, and ordinary synced clips on lane 1 too), and **every one was gone after import**,
while the 106 on spine clips survived. Final Cut Pro keeps anchored items only on clips in a
storyline and drops those anchored to a connected clip without a word. Across every real export in
hand — over 900 anchored items — not one sits inside another anchored item.

This means **connected clips have never been captioned in Final Cut Pro**, detached or not. The
reader has found them since 2026-09-09 and the writer put their captions inside them, a valid
document by the DTD that FCP silently drops. Now a connected clip's captions are attached to the
clip it hangs from, in that clip's time (a connected clip's `offset` is where its `start` falls in
its parent), with a title's `offset` on the parent's own format grid. They are kept inside the
parent's span: in the real project 15 s of 801 s of connected clips overhang their parent, and a
caption that would have to anchor outside it is dropped and counted as skipped rather than placed
somewhere unverified.

Open: when a parent is audible itself *and* a connected clip under it is (camera audio plus a synced
mic, both unmuted), both are captioned onto the parent. Captions of one language already avoid each
other; **titles do not**, so the same sentence can appear twice. Not seen in this project, where
every parent of a detached clip is muted.

Fixture `Fixtures/detached_audio.fcpxml` (FCPXML 1.15, validates against `FCPXMLv1_15.dtd`), tests
in `DetachedAudioTests`. Run against the full source export: all 16 wrappers find the camera file,
and writing a title for each of the 66 captionable clips writes 66, none inside a connected clip,
in a document that validates.

Released as **0.1.7**. **Verified in Final Cut Pro on 2026-11-26** (user's report, `docs/MANUAL_TEST.md` §2i): with
captions on the parent, the detached-audio stretch is captioned. The import warned once, "Invalid
edit with no respective media" at `spine/clip[1]` — the project's first `<clip>`, a zero-length
(`duration="0s"`) clip holding only a gap, already in the user's edit. FCP had dropped it on the
earlier import as well, and the app writes nothing to it. Whether the captions line up with the
speech was not reported separately.

**Titles under a picture-in-picture did not show (2026-11-26, same test).** Where the detached
picture was connected above its parent as a picture-in-picture on lane 1, the titles — also written
to lane 1 of that parent — appeared in the timeline and never in the viewer. Captions keep lanes of
their own (the reference export has a caption and a title both on lane 1), but a title shares its
lanes with every connected clip on the same parent. Titles now go above the highest positive lane
any non-caption anchored item uses on the parent; with nothing connected above, that is still lane
1. Fixture extended with that parent, real FCP output like the rest. On the full source export, a
title for each of the 66 captionable clips shares a lane with no overlapping item, and the document
validates. **Verified in Final Cut Pro on 2026-11-26** (user's report): the titles under the
picture-in-picture now show in the viewer. This also affected titles on any spine clip with b-roll
connected above it, before any of today's changes; that case was not checked separately.

## Next

- **Whisper appends `감사합니다` that nobody said.** Measured 2026-12-08 while testing BuzzASR
  ([docs/SPIKE_BUZZASR.md](docs/SPIKE_BUZZASR.md)): the shipped large-v3 ended 29 of 382 FLEURS
  Korean sentences with it, once with `MBC 뉴스 김성현입니다.` On the timeline that is a caption
  over silence. How often it lands in real long footage is unmeasured; that is the next step,
  before choosing a fix.
- **Alternative models, measured:** BuzzASR/korean (large-v3 fine-tune) converts to WhisperKit
  cleanly but is not better once number style and the phantom phrase are taken out, and it drops
  punctuation, which `CaptionBuilder` splits on. Not shipped. Qwen3-ASR: see the
  `qwen3-asr-spike` branch. Cohere Transcribe 2 (Apache-2.0, released 2026-12-07, native word
  timestamps, best Korean FLEURS CER on its own card) is unmeasured and has no CoreML build yet;
  `Tools/asr-eval` can score it against large-v3 once it runs on this Mac.
- **M4 (OpenRouter engine, Keychain, Settings)** if the user ever wants it — see below.
- **Transcription results are lost if the panel closes** or the extension is reinstalled. Nothing
  is persisted between a run and the save. On a 20-minute clip that is 20 minutes thrown away.
  This is the first thing worth fixing.
- **A 60-minute clip has never been tried**, on any route.
- Whether YouTube reads captions embedded in an uploaded video is undocumented and untested; the
  reliable answer remains uploading the `.srt` as a subtitle track.

**M4 (OpenRouter engine, Keychain, Settings) is deferred** — the user's call, 2026-09-09. The
`TranscriptionEngine` protocol and the injectable base URL stay as the spec sanctions them, but
nothing else is built for it. Order is now M3 (local end to end in the panel) → M5 (release).
Costs were checked while the question was open, and they are not the reason to hurry: an 18-minute
clip is about **1 cent** on `openai/whisper-large-v3` and a third of that on turbo. The real case
for the cloud engine is that it needs no 3 GB download, no ten-minute Neural Engine compile and no
6 GB of RAM on first run.

## Blocked on the user

| What | Needed for | Why it can't be done here |
|---|---|---|
| ~~FCPXML fixture (a)~~ | — | **Done** — provided 2026-09-09, committed as `Fixtures/caption_one_clip.fcpxml` |
| FCPXML fixture (b) — what FCP hands the extension on drop | M1 | Same; and it needs the extension running |
| Korean test clips: 1 / 15 / 60 minutes | M0 sign-off, M3 | Real speech, real accents, real noise |
| ~~Xcode target/entitlement/signing setup~~ | — | **Done** — `docs/XCODE_SETUP.md` is the record |
| ~~Apple Developer Program membership~~ | — | **Done** — Developer ID cert + `fcpcaption` notary profile exist on this Mac |
| OpenRouter API key | M4 only | The user's own key, stored in Keychain |
