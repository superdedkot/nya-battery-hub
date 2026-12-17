# BatteryHub integration

Nya Akum integrates the unmodified headless battery collector from:
https://github.com/ferloom/Wireless-Device-Battery-Monitor

Pinned revision: `64b34d0edbbde8bab4440e606ced49ee2c56f811`.
Upstream license: GPL-3.0-or-later; see LICENSE after building the collector.
Upstream source and copyright notices are retained in third_party and in
src/native/batteryhub-source.tar in the distributable package.

The Python adapter and Astra UI are local integration work, not the authorship
of the BatteryHub device protocols. This combined distribution is intended to
comply with GPL-3.0-or-later; publication requires a separate completeness review.

Build: python tools/build_collector.py. Requires Rust 1.99+ and Windows MSVC
build tools. Check out the pinned revision into third_party/Wireless-Device-Battery-Monitor
before running the build script. It builds Cargo.lock with --locked and copies only the
JSON collector (no tray, installer, updater or GUI process) into src/native/.
The complete unmodified upstream source archive is included beside the executable.