# Installer Overwrite Fixture

The Inno Setup script seeds three Phase 5 conditions:

- `INST-002`: a `data` directory is created under `{app}`.
- `INST-003`: `settings.json` is copied to `{app}` without `onlyifdoesntexist`.
- `INST-004`: the uninstaller deletes `{app}\data`.

The script is never compiled or executed.
