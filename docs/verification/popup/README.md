# Two-film menu and simplified popup

User target: `/Users/tt/Downloads/state organs/the-truth.bdproj`. Source captured atomically from the currently edited visual draft revision75, without closing or modifying the running designer. Artifact root: `/Users/tt/Downloads/Bluray-burn/Popup-Menu-20261129`.

The15 main HTML pages are byte-identical to the captured visual export. Popup adds a six-button transparent bottom bar and compact panels: Resume, Film choice/Play all, Chapters, Audio, Subtitles, Information. Each film has9 popup pages with19 chapters,2 audio tracks and1 subtitle plus Off. All18 browser previews and a video-frame composite were inspected for fit/legibility. All artwork is inside interactive button bounds; the rest stays transparent.

Silent Harvest's existing AVC1080i29.97 required a guarded rate extension. Plain single-PlayItem playlist support now includes0x44 alongside0x61/0x62. The same rate lookup is used by both popup attachment paths. Existing extension/multi-angle/secondary/3D guards stay in place. Independent binary tests verify unchanged chapter marks, duration and stream attributes, and ICS ratecode4. Main A/V are not encoded or retimed.

Relevant checks already passed:18 binary popup cases,13 script-menu cases,5 strict-budget/error regression cases,51 Swift tests. Native0.4.6 build18 packages the shared8m state bound; exploration never merges playback states and incomplete results remain rejected. A previous actual run at500k was rejected as truncated, with no errors or warnings. Actual full simulation/readback and relocated archive verification are recorded in the final artifact reports.

Bundle path: `Native/dist/0.4.6-popup-final/OpenDisc Studio Native.app`. No DMG, disc burning, main-media encoding or physical-player certification. The source ZIP includes fonts, images, editable Code source, main Visual snapshot and a compiled project with menu assets. Large A/V media remain external references on this Mac. Opening/editing the combined popup source uses the canonical Script Menu Code workflow.
