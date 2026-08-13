# XHS Mobile Automation

## Project boundary

- This is a new standalone project. Never import code, runtime paths, BAT files, configuration, logs, or task data from the migration package.
- The migration package and the earlier XHS prototype are read-only references only.
- Third-party projects are integrated through published dependencies or explicit adapters, never by silently copying repositories.

## Architecture

- Source code lives under `src/xhs_mobile/`.
- `device` defines Android capabilities; `infrastructure` implements them.
- `perception` converts raw Android state into neutral documents.
- `pages` recognizes Xiaohongshu pages.
- `workflows` owns state transitions; page objects must not contain business scheduling.
- `safety` is checked before every irreversible action.
- Runtime artifacts go to `%LOCALAPPDATA%\XhsMobileAutomation`, never the repository.

## Safety

- Tests are offline by default.
- Do not publish note, collect, follow, switch accounts without explicit approval for that exact action.
- Do not implement automatic CAPTCHA handling.
- Uncertain submission results must not be retried automatically.
- Screenshot and UI XML retention is off by default and must be explicitly enabled.

## Verification

- Run `python -m pytest`.
- Run `python -m ruff check .`.

