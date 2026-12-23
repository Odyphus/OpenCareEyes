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
