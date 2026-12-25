# BizPilot AI presentation

| File | Purpose |
|---|---|
| `presentation/BizPilot_AI_Presentation.pptx` | Editable deck, 20 slides with speaker notes |
| `presentation/BizPilot_AI_Presentation.pdf` | PDF copy (no animations) |
| `documentation/` | Speaker notes, feature inventory, diagram sources |
| `assets/` | Application screenshots (fictional demo data), diagram images, icons |

## Before presenting
- Slide 1: fill in the organization and date.
- Slides 17 and 18 build **on click** (6 steps each). All other animations play automatically.

## Regenerate
```
pip install -r presentation/requirements.txt
python presentation/generate_presentation.py
powershell -ExecutionPolicy Bypass -File presentation/export_and_check.ps1   # needs Microsoft PowerPoint
```
Editing the .pptx by hand and then regenerating overwrites your edits.

New screenshots need the project: run `bash e2e/server.sh`, then `node BizPilot_Presentation/presentation/capture_screenshots.js`.
The advisor screenshot calls Gemini. Icons come from `make_icons.js`.

## Animation notes
Fade, wipe and zoom entrances with fade and push slide transitions. Morph is not used.
Animations were written into the file directly and read back by Microsoft PowerPoint; they were not watched in slide-show mode.
