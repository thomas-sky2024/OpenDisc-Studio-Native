# Open Project discoverability — 0.3.4

The Project workspace now has a text-labelled Open Project… button beside New Empty…, available with or without an existing project. It opens the .bdproj chooser. File → Open Blu-ray Project… (Command-O), the toolbar and this new button share Studio.openProjectDialog → openDocument → openProject, retaining the existing unsaved-project guard and busy-state restrictions. Cancelling the chooser does not change the current project.

Validation: actual arm64 macOS Apple SDK build and 22 existing Swift tests passed during packaging. This is a small UI routing/discoverability change; no new implementation-mirroring tests were added. Interactive native UI acceptance has not been repeated because the prior computer-use session hung/expired. No automatic project/media changes or physical disc operations.

Release: standalone app and DMG are built into Native/dist/0.3.4-open-project without replacing previous releases.
