# OpenCareEyes Multilingual

Extract the ZIP and run `OpenCareEyes_Multilingual.exe`. The first launch defaults
to English and offers a language choice before setup. To switch later, open
**Settings → General → Interface language**, then quit from the tray menu and
reopen the application.

Interface languages: English (US), Simplified Chinese, Brazilian Portuguese,
Spanish, French, German and Japanese. Language selection works offline. Windows
system dialogs may follow the Windows display language.

The two editions share application preferences and the single running instance.
Quit the running edition from the tray before launching the other edition.
The standard edition opens in Simplified Chinese.

## Desktop actions

New profiles start with **蓝色大肥鱼**. Hover over either companion to see the time until your next break. Move away to hide the countdown. The name stays the same in
all seven languages. Open **All actions** on Home or right-click the companion
to try all 30 actions. Double-click to jump, tap the tail to make it wag, or
drag quickly from side to side and release for a short dizzy reaction.
Reduced motion keeps the companion still and disables the shake gesture.

Character art and original animations by YunYueSama,
[https://github.com/YunYueSama/codex-deepseek-pet](https://github.com/YunYueSama/codex-deepseek-pet).
OpenCareEyes adapts the frame layout and timing, and adds gestures and effects.
See `THIRD_PARTY_NOTICES.md` and the complete license in `licenses/blue-fish-LICENSE.txt`.

## Building and maintaining this edition

Install the project with its build and development dependencies, then run:

    python -m pytest tests/test_i18n.py
    python scripts/build_multilingual.py

The build adds a separate ZIP in `dist`. The standard build still uses
`build.bat`. A tagged GitHub build attaches the multilingual ZIP to the same
release as the standard Windows packages.

Chinese text in `tr(...)` is the source and fallback. Edit the corresponding
entries in `assets/i18n/*.json`. Placeholders such as `{0}` may move within a
sentence, but keep their numbering and formats. When a translation is missing,
the multilingual edition tries English first, then Chinese. Review wording in
the UI when possible, especially timer states and break actions.
