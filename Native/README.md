# OpenDisc Studio Native 0.4.9

SwiftUI + AppKit frontend for Apple Silicon, built and tested using the macOS 27.2 SDK. The retained Python S engine remains the authoring reference. Swift modules are introduced with differential tests. GPL-3.0; no MCP, physical burning UI or automatic main video/audio encoding.

## Build and run

For interactive editing, open the `.app` from Finder. This session's latest standalone artifact is `Native/dist/0.4.9-menu-sync/OpenDisc Studio Native.app`; no new DMG was requested. A bare SwiftPM process was observed with prohibited activation and could leave keyboard input in Terminal. Version 0.4.1 configures regular activation during launch; macOS may still decline a background activation request. Click the app's window/Dock icon to bring it forward. Existing running processes must be relaunched to use new code.


From the repository root, install the declared Python dependencies and Playwright Chromium. For standalone packaging also install `Native/requirements-build.txt`.

```sh
.venv/bin/python -m pip install -r requirements.txt -r script_menu/requirements.txt -r Native/requirements-build.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/browsers" .venv/bin/python -m playwright install chromium
cd Native
swift test
swift run OpenDiscNative
```

The frontend locates the checkout and its `.venv` from the executable path. Explicit `OPENDISC_BACKEND` / `OPENDISC_PYTHON` override discovery; saved settings can select a separate reference checkout. The package declares macOS 14 as its minimum; actual testing in this session is macOS 27.2.1 arm64 only.

`bash Native/build-macos.sh --standalone` produces an app containing a frozen Python CLI runtime, S source/modules, FFmpeg/FFprobe, tsMuxeR, fonts and Chromium. `bash Native/build-dmg.sh` creates the disk image with an Applications link. Use `OPENDISC_DIST=/absolute/new/output` to build into a new directory. Existing apps/DMGs are never overwritten. `--developer` builds a frontend requiring the separate checkout. Bundle signing is ad-hoc; Developer ID distribution signing and notarization are not performed.

The standalone app includes `Licenses/native-runtime-inventory.json`, original notices and `Corresponding-Source.zip` under Contents/Resources. No Qt GUI is bundled; the complete reference GUI remains in the repository/source archive. Packaging copies all signed dependencies before sealing the app; runtime bytecode writes inside the signed bundle are disabled.

## Workspaces

- **Project:** New Empty, AVC elementary import, or explicit container stream copy. MP4/MOV/MKV/M2TS/TS/M4V must have one AVC video and compatible audio/subtitle streams. AAC/HEVC and timing ambiguities are rejected with advice. No unsupported track is silently dropped. Imported streams live beside the project in a Media folder. Originals remain unchanged.
- **Title inspector:** rename/reorder/delete titles, set first-play/end navigation, attach/reorder/remove audio and subtitle tracks, edit language, add/edit/remove chapters. Changes create private revision files. Undo/redo traverses those files; Save Copy writes a new `.bdproj`. Structural edits to compiled script menus are blocked; edit the original project and rebuild its script menu. Chapter duration bounds are checked when duration metadata exists; authoring preflight remains required.
- **Script Menu:** AppKit source editor with highlighting, find and text undo. Canonical Build + Test expands Jinja and local CSS/assets through Chromium, compiles and simulates HDMV. WebKit inline draft is explicitly limited. Canvas supports layer selection, source-raster states, title-safe guides, drag/size bounds and D-pad navigation. Apply to HTML appends/replaces a marked CSS geometry block in the source buffer; Save + Rebuild validates it. No generated PNG or compiled project is edited in place. Page actions navigate previews; title/stream actions are displayed, not full player emulation. CSS in a paginated template can affect every expansion of that template. External source changes block a save to prevent overwriting another editor's work.
- **Source playback:** AVFoundation/AVKit playable-file check, native transport/seek and actionable failure. Raw AVC and incompatible codecs require a separate compatible preview file. No preview conversion is performed. This is not Blu-ray navigation playback.
- **Audio CD:** album/track metadata, sample-frame trim, silent/recorded pregap, order, sector padding and streaming waveform. Swift exports BIN/CUE, WAV/CUE or both, with source hashes and staged publication; independent Python M4 readback is queued afterwards. PCM data and CUE match M4 in the tested cases. First pregap, minimum duration, capacity, metadata and source format gates remain enforced. CD-Text/subchannels and physical compatibility depend on the burner/player.
- **Mastering:** Python UDF/BDMV/ISO builder and independent UDF readback retained. Capacity/storage checks and safe staging remain authoritative. Queue captures the selected input/configuration. Native and Python jobs run serially, expose streamed logs, can be removed/cancelled, and continue after failures. TERM allows existing Python cleanup; unresponsive process groups are force-stopped after a grace period, so cleanup is best effort for a forced stop.

Close/quit protects unsaved menu, album and disc edits. Project revisions live in the temporary OpenDisc-Revisions directory; this is not reboot-proof recovery. Save a project copy for durable storage. Menu-source and CD-layout undo are text/system undo and explicit edits respectively; album-wide undo/history is not implemented.

## Resolve timeline markers

1. In the Resolve Media Pool, right-click the timeline and choose **Timelines → Export → Timeline Markers to EDL**.
2. In OpenDisc, select the video title and open **Chapters → Import Resolve Markers…**. Select the EDL, confirm the **Resolve timeline FPS**, and enter the timecode of the first frame in the exported video. For a render of the whole timeline, this is its start timecode. For a trimmed render, use the first rendered frame.
3. **Preview** shows each marker's chapter name, source timecode and title-relative offset. Auto uses the EDL header or semicolon notation for counting mode. For a drop-frame EDL with colon notation and no header, select **Drop-frame** explicitly. Import the checked rows as one undoable edit. Existing names and IDs are preserved. A named marker at an unnamed chapter supplies its missing label.
4. In **Script Menu**, create a new template and use **Build + Test…**. Built-in templates add **Chapter Selection** when the project has chapters. Existing template folders can adopt the `chapters.html` file and corresponding entries in `disc.yaml` and `main.html` from a new template. Custom main pages can iterate over `titles` and `title.chapters` or paginate with `each: chapters`. Each paginated item exposes `id`, `name`, `time`, `title_id` and `title_name`. Link it with `chapter:<title_id>:<id>`. The optional HDMV Pop-up pilot keeps its existing video restrictions.

Every chapter belongs to one video title. A title can have multiple chapters, alternative audio tracks and subtitle tracks. Chapter buttons seek within the associated title, using that title's streams. The template's legacy `songs` variable lists titles for compatibility with concert menus.

## Validation

See [audit and evidence](../docs/NATIVE_AUDIT.md) for exact test counts, GUI observations, bundle smoke tests, benchmark method and remaining milestones. `Native/test-bundle.py` relocates the app and tests with a system-only PATH. `tools/run_regressions.py` runs every Python module independently and preserves raw logs, failures, skips and timeouts. `StudioNativeCLI` exposes differential-test commands for CD, menu navigation/source patches, PCM and HDMV/PGS RLE.

N8 remains partial: the Swift RLE codec is verified but the complete HDMV pipeline and UDF engine remain Python; BD-J/Xlet/BDJO and UHD are not implemented. Pop-up HDMV remains experimental until physical-player tests. No BDA/Red Book certification is claimed.

## Subtitle appearance (0.3.3)
Select a title, choose **Subtitles**, select an attached SRT, then **Format & PGS Preview…**. Bundled Noto Sans/Liberation Sans, font size, #RRGGBB text color, black outline/shadow, center/left alignment, bottom margin and millisecond timing offset are stored per track in `extra.subtitle_style`. Apply creates an undoable project revision; Save Copy persists it. Source SRT/video are unchanged. SUP tracks retain their existing look.

Update PGS Preview serializes a sample display set then decodes its palette, fragmented ODS/RLE and placement into a transparent 1920×1080 image. Dark/light backgrounds and an optional AVFoundation video still help inspect contrast. Choose a preview video whose first frame matches the title; use Update after selecting another cue. This is a still preview, not synchronized playback or physical-player certification. The same validated style and title FPS are used by MetaBuilder for full SRT-to-PGS export. Out-of-order/overlapping cues, negative shifted timestamps and out-of-safe-area bitmap sizes are rejected. Long lines need manual line breaks in the source SRT; full cue text/time editing, automatic wrapping, glyph-coverage audit, background boxes and arbitrary external SUP playback are not implemented.

## Opening an existing project (0.3.4)
The Project workspace now shows **Open Project…** beside **New Empty…**, including the empty state. It opens `.bdproj` through the same document path as the menu/toolbar, retaining the existing unsaved-change guard. **File → Open Blu-ray Project…** and **Command-O** remain available.

## Script Menu workspace scrolling (0.3.5)
The preview and layer inspector scroll independently; Test/Verify/Reveal/Open Compiled stay below the scrolling pane. The canvas retains a 16:9 height inside its scroll document. Disable **Show Source** for a wider preview; source selection, code and unsaved edits are retained. The file list and code editor have separate vertical scrollbars and a draggable divider to adjust their heights. The editor wraps long lines to the viewport and allows its document to grow vertically. Inline draft has a bounded viewport and remains a limited draft, not a compiler result. This changes the macOS workspace layout, not the generated disc menu.

## Two menu authoring paths (0.4.0)
**New Code…** retains the existing HTML/CSS/YAML templates and compiler. **AI Authoring Guide** reveals the offline contract; agents inspect stable project IDs with `tools/script_menu.py inspect`. BD-J runtime export remains rejected.

**New Visual…** opens a three-step wizard: choose Cinema/Cards/Minimal/Sidebar/Gallery and one of five styles → review project-derived pages, film order and build-time playback policy → design/connect. Drag Button/Text from the palette onto the 1920×1080 draft, move them on an 8 px grid, select a page/element and edit properties. Backgrounds support solid colors, static gradients and local images with opacity. Buttons have independent Normal/Selected/Activated colors, fill opacity, border and corner radius. Targets are selected from real page/film/chapter IDs; audio/subtitles are restricted to the page's film context. Add Page creates a forward link and a return-to-Main button. Design Destination opens an existing target page; Create Linked Page links a new child with a return button. Undo/Redo includes continuous drags as one edit. Validation rejects unsafe geometry, overlapping buttons, dangling targets and unreachable/no-return pages.

**Export Source…** writes a new folder containing `visual-design.json`, HTML/CSS/YAML and copied local assets/fonts; it loads that folder in Script Menu. **Build + Test…** still performs canonical raster/HDMV compilation/simulation. Native draft typography/color is approximate; actual build previews/readback remain authoritative. **Edit Visual…** reopens an untouched visual source. If code was edited, reopening is refused to prevent losing changes; keep using Code or create a new visual source. Arbitrary HTML-to-visual import is not implemented. Generated outputs are never edited in place.

Playback mode/order are chosen before build; Disc Settings is an information page, not runtime mode switching. In chain mode Play All starts at the first film and choosing another film continues from there; single mode uses Play First Film. True independent Play All/Play Single actions and BD-J/Xlet/BDJO remain future work. No popup wizard, timeline/motion background, media-thumbnail extraction, per-element resizing handles, live synchronized disc playback or remote-selection styling beyond the supported button states is claimed. Width/height are editable in the inspector.

Five independent styles are available: macOS Light, macOS Dark, Soft Frost, Warm and Cinema. Changing style preserves element geometry, text and actions; changing layout regenerates the scaffold and can be undone. Frost is static translucency rendered into HDMV graphics, with no live macOS glass/blur effect. Bundled Noto Sans and Liberation Sans, editable size, bold and italic are used. See [Vietnamese menu guide](../docs/MENU_AUTHORING.md) and [verification record](../docs/verification/visual-designer/README.md). This source update has no new installer; packaging is deferred at the user’s request. Live mouse/trackpad acceptance is pending.

## Node workspace and selection repair (0.4.0 source update)

The wizard’s last step opens **Connections**, with page/button output ports, film/chapter/stream input nodes, editable activation wires and derived playback/ownership relationships. **Layout** edits the same document. Nodes can be dragged, zoomed/scrolled, automatically arranged and restored with Undo; positions are saved only as source metadata. Film-end edges follow the existing global policy/order. Managed sequence outputs are locked, and cross-film audio/subtitle connections are rejected. Full graph/reachability validation remains in the source writer/compiler. These are activation edges; per-button remote-direction wiring is not implemented in the graph.

Canvas pointer handling now uses exact element rectangles rather than parent-sized positioned SwiftUI hit regions. A visible Layers list provides alternate selection. Page name changes update an untouched default heading while preserving custom headings and stable IDs; Heading on screen can be edited directly. Element font/color controls appear first in the inspector. Both bundled font files/licenses are copied into generated source, and legacy visual JSON without typography/node positions remains accepted. See [Vietnamese node guide](../docs/NODE_MENU_DESIGNER.md).

## Keyboard activation follow-up (0.4.1)

The app sets regular activation in launch callbacks and before ordering the workspace window. Bundled GUI fonts take priority over external backend font paths. A standalone app with the current frontend/source and verified frozen backend is available; DMG creation remains deferred. Keyboard acceptance must be checked in an active/key window; off-screen text-binding tests alone cannot prove that OS keyboard focus belongs to this app. See [verification](../docs/verification/keyboard-app/README.md).

## Larger menu simulation (0.4.2)

Build + Test, Test/Verify navigation and mastering now share the simulator’s bounded 100,000-state default rather than separate 10,000-state overrides. Chapter/audio/subtitle/register distinctions are preserved. A traversal at exactly its budget is complete only if every discovered state has been expanded without encountering another unseen state; a new unique state beyond the budget marks verification incomplete. Reports include max_states, and unfinished/error/warning results remain rejected where previously required.

The user’s nine-page menu with 19 chapters, two audio tracks and one subtitle completed at 79,059 states, matching a separate larger-budget reference run; original sources were unchanged. See [verification](../docs/verification/simulation-limit/README.md). This is software navigation validation, not physical-player certification. App 0.4.2 contains the updated frozen backend; older standalone apps retain their old simulator policy until replaced. No DMG is created for this update.


### Visual draft saving and recovery (0.4.3)

Designer autosaves edits after a short pause, including unfinished designs that cannot compile yet. **Save Design** or **⌘S** saves immediately; **Save & Close** flushes the active field and saves before closing. Quitting also waits for the save; failures keep the app open. The header shows draft status. This local draft is separate from exported HTML/CSS/YAML: **Export Source…** still creates a new folder, validates the design and loads that source for **Build + Test…**. A newer draft blocks building its older source until exported.

**Open Visual…** offers a folder chooser and recent visual sources. The full current source path and **Reveal Source** appear in Script Menu. If a newer draft exists, opening the design offers **Resume Draft** or explicit **Discard Draft & Use Saved Source**. **Recover Design…** also finds drafts for project copies with the same film IDs; select the intended source/date. An unavailable or modified source never silently becomes a new template. Recovery restores the draft before refreshing project targets; changed project IDs still need correction before export.

Drafts live under `~/Library/Application Support/OpenDisc Studio Native/Visual Drafts`, keyed by project/source. Each save appends an atomic revision; the last 20 JSON revisions are retained. Background images are copied into a checksum-named asset cache so moving the original does not break recovery. Source folders and original artwork are not modified. Drafts stay on this Mac; use Export Source to transfer a design. Autosave cannot recover edits lost before this version, and a sudden failure before the pending save completes can still lose the latest keystrokes.


## Container timing and fractional AVC rates (0.4.4)

Container import now reads every video packet PTS before extraction, sorts presentation order for B-frames, and checks a constant-rate grid within one container tick of rounding. Comparing `r_frame_rate` and `avg_frame_rate` alone is insufficient: rounded averages can differ on CFR files, while equal summaries can conceal irregular timestamps. Duplicates/gaps, missing timing and probe failures are rejected before output streams are written. No automatic retiming or encoding is performed.

Raw AVC can report a doubled tick rate. The previous0.1-fps tolerance confused48000/1001 with48, producing24 instead of23.976 in title metadata and the muxer. Both paths now distinguish the two nominal rates. Reimport an affected raw title to create corrected metadata; this update does not silently rewrite existing projects that already store24. This does not certify GOP/HRD, overall Blu-ray conformance or physical playback. See [verification](../docs/verification/video-timing/README.md).

## Adding titles to an existing visual menu (0.4.5)

After importing another title, **Edit Visual…** opens the saved layout and appends the new film to the existing playback order. The designer opens **Review pages & playback** and reports the added films. Continue to **Connections** to link a menu button to the new film, then **Export Source…** to a new folder before **Build + Test…**. Existing pages, artwork, text, links and custom playback order are retained. New film pages are not automatically generated in a customized design.

Saved drafts remain discoverable after titles are added to a project revision. Resuming a draft refreshes targets and appends the new titles in the same way. Source checksums still protect Code edits, and removed or replaced film IDs still require repairing their links. Export and build retain strict validation of the complete current film list.

The shared HDMV simulation budget is now 8,000,000 states. A two-film menu with independent chapter/audio/subtitle choices and full popups can exceed 500,000 states. Playback distinctions and the rejection of incomplete exploration remain unchanged; a higher cap does not turn a truncated run into a passing test.

## Mixed-rate HDMV popups (0.4.6)

Script popups also accept plain single-PlayItem AVC1080i29.97 titles. Playlist patching retains the original video/audio/subtitle stream attributes, chapter marks and duration. The IG composition and its CLPI/SubPath timing use29.97 instead of the former24p-only fallback. Existing3D/multi-angle/secondary-stream/extension checks remain in force;1080i25 is not enabled by this change. Main video/audio are never retimed or encoded.

Open a popup source through **Script Menu → Open Source…**, then **Build + Test…**. Popup HTML/CSS/YAML uses the canonical Code workflow; the Visual Designer does not edit popup pages. Popup output is still experimental and software-verified only, with no physical-player certification.

## Project-to-menu stream sync and direct Layout editing (0.4.9)

Replacing, deleting, or changing the language of audio/subtitle tracks in **Project** no longer locks out **Edit Visual…**. `load_design` accepts stale stream/chapter references when reopening an existing visual source while `save_design` keeps strict validation before exporting. Upon opening or resuming, `VisualMenuDocument.reconcileStreams` refreshes default `Audio · LANG` / `Subtitle · LANG` labels and film summary counts, surfaces broken or unlinked stream targets in a banner, and offers a one-click undoable **Sync Track Pages** action to rebuild `tracks-*` buttons. **Script Menu** also compares `target-catalog.json` against the current project summary and `builtForProject` to flag stale sources or compiled previews.

The node-wiring **Connections** canvas (`VisualMenuGraphView`) has been removed from step 3 of the Visual Menu Designer. Step 3 now opens directly into the **Layout** canvas + inspector, where button targets are edited in **On activate** (scoped to the page's film context) with **Design Destination Page**, **Create Linked Page…**, and **Disc Playback…**. Legacy `visual-design.json` files and saved drafts containing `node_positions` remain compatible.
