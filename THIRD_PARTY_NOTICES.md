# Third-party notices

## Skills

1. **Socratic Tutor Skill (`skills/socratic-tutor/`)**
   - Source: `janestreet/agent_skills` (https://github.com/janestreet/agent_skills)
   - Copyright (c) 2026 Jane Street Group, LLC
   - License: MIT (full license included in `skills/socratic-tutor/LICENSE.md`)
   - Integration: Adapted with Smudge MCP guidance so the tutor pulls real weak error patterns and withholds answer keys during Socratic questioning.

2. **Teach Skill (`skills/teach/`)**
   - Source: `mattpocock/skills` (https://github.com/mattpocock/skills)
   - Copyright (c) 2026 Matt Pocock
   - License: MIT (full license included in `skills/teach/LICENSE`)
   - Integration: Bundled with its workspace format templates (`MISSION-FORMAT.md`, `RESOURCES-FORMAT.md`, `LEARNING-RECORD-FORMAT.md`) for multi-session concept remediation outside timed drills.

## In the page

React, wouter, marked, highlight.js, KaTeX and pele, with their licences in `web/public/licences/packages.txt`. Schibsted Grotesk under the SIL Open Font License, in `web/public/licences/SchibstedGrotesk-OFL.txt`. Both ship inside the package.

## Installed with it

`pypdfium2` (Apache-2.0 or BSD-3-Clause), which carries PDFium (BSD-3-Clause).

## In the browser version

Pyodide (MPL-2.0), which carries CPython and its standard library (PSF licence), with the C libraries they are built on, and tzdata (Apache-2.0). Every licence is in `tools/browser/licences.txt`, which the build puts beside the others as `licences/browser.txt`. They are not in the installed app.

## Not included

Official tests belong to LSAC, ETS and ACT. Smudge contains none of them: your computer downloads the free ones from the publisher when you ask.
