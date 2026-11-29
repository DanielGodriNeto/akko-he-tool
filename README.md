# akko-he-tool

A headless configurator for the Akko TAC75 HE keyboard on Windows. It sets actuation point, Rapid Trigger, and Snap Tap / SOCD on the same key, without the official app. Profiles are stored as JSON.

**Status:** early. Read-only probing of the HID protocol. No write commands yet.

## Planned CLI

- `dump`: read the current keyboard configuration and print it as JSON.
- `apply <profile.json>`: write a profile to the keyboard, then read it back and compare.
- `set`: change one key or group of keys (for example actuation, Rapid Trigger, Snap Tap).
- `profile`: list, save, and load profiles.

Every write starts with a backup of the current configuration.

## Warnings

- **Snap Tap / SOCD may be banned** in competitive games and games with anti-cheat. Use it only where it is allowed.
- **This tool never changes firmware.** It does not flash, patch, or send debug commands. It only reads and writes key and magnetism settings.

## Credits and method

The protocol is studied from public documentation and from observing the keyboard's HID traffic. The reference project, monsgeek-akko-linux, is licensed under GPL-3.0. This project does not copy its code. Code here is written from the protocol specification and observed behavior.

## License

MIT. See [LICENSE](LICENSE).
