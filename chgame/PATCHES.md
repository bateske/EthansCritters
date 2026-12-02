# Changes to the vendored CHGame code

Every change this project makes under `chgame/` is listed here, one commit
and one patch file (`patches/NNNN-*.patch`, from `git format-patch`) each,
so they can be offered upstream as a series. All are meant to be additive:
the three SD games (CHWords, CHWordWheel, CHCrossword) must keep
byte-identical images, which is checked in a full CHGame checkout before
anything is sent.

P1-P3 were checked on 2026-10-03: CHWords, CHWordWheel and CHCrossword
built with arduino-cli (`CHGame:ch32v:rev0:opt=oslto,rtlib=nano,periph=game,usb=uploadonly`,
CHGfx and CHGame from `chgame/`) give byte-identical `.bin` files with
CHSd from `out/upstream` and with the patched CHSd (50,404, 50,376 and
50,416 B); `chgame check --quick --no-device` of the three passes with the
patched simulator, and all 236 images its scripts leave are pixel-identical
to the pristine simulator's; CHSd's `tests/run_tests.py` passes.

The patch files are numbered in the order they apply (P2 was committed
before P1). Apply them in that order with `git am`, from the root of a
CHGame checkout: `chgame/` mirrors its layout, so the paths match.

| # | Where | Change | Commit (this repository) / patch |
|---|---|---|---|
| P1 | CHSd `src/FatStream.cpp` (new), `src/Fat.h` | `fat::stream(run, nRuns, k, n, buf0, buf1, fn, ctx)`: blocks `[k, k+n)` of a file through `sd::stream()`, one command per run the range touches (lifted from CHStlView's `card::stream()`), the range checked before anything is read. Host tests: `tests/test_fat.cpp` streams every file of every image (whole files, every run boundary, random ranges, past the end, a card failing part way). | `9c2d420`, `patches/0002-CHSd-P1-fat-stream-a-file-s-block-range-through-its-.patch` |
| P2 | CHSd `src/SdSpi.h`, `src/SdSpi.cpp` | `sd::setStreamTimeout(us)` (default 1 s, as before) through a wait of `stream()`'s own (`swait`), so `wait()`/`read()`/`init()` are untouched; `sd::recover()` after a failed stream (CMD12 always ends a stream, so no stale block can follow: wait out busy, CMD12 again, CMD13 status; false = still busy, power lost or no card, then `init()`); `sd::isSdhc()` and `sd::readReg(9 or 10, dst16)` (CSD/CID) for benchmark reports. All new functions, dropped by the linker from images that do not call them, except that `stream()` now waits through `swait` (the same 1 s by default): its one user, CHStlView, gets a different image; the games do not call it. | `b41d029`, `patches/0001-CHSd-P2-sd-setStreamTimeout-sd-recover-isSdhc-readRe.patch` |
| P3 | CHSd `host/sd_host.cpp`; `tools/chsim/host/chgfx_host.cpp`, `sim.h` | The simulator's card: a BUG on any `sd::` call while a flush holds SPI1 (`sim_flushActive()`, new, reads the flush state without moving time); timing from `CHSD_SIM_CMD_US` (600), `_BLK_US` (170), `_READ_US` (900), `_JITTER_US` (0, fixed seed), `_COLD_US` (0) per `_COLD_KB` (1024) region from its first touch, `_FAIL_EVERY` (0, the Nth stream fails part way), `_INIT_US` (0); `setStreamTimeout`, `recover`, `isSdhc`, `readReg`; as on the board, `stream()` hands a block to fn once the next block's token is in, so a failed stream loses the block before the failure too, and a card pulled and put back fails `stream()`/`recover()`/`readReg()` until `init()` (`read()` unchanged). The defaults time everything as before. | `de595db`, `patches/0003-CHSd-P3-the-simulator-s-card-checks-the-bus-rule-and.patch` |
| P4 | CHGfx `src/CHGfx_blit4k.cpp` (new), `src/CHGfx.h`, `extras/tests/blit4k/test_blit4k.cpp` (new), README, keywords | `gfx_blit4k(src, x, y, wWords, h, flags, remap, level)`: a keyed blit of raw 4 bpp words (wWords 1..16 a row, 15 the key) at any x (funnel shift, SWAR key mask, read-modify-write of whole framebuffer words), clipped on every edge; `GFX_B4_FLIPH` (the padded width), `GFX_B4_REMAP` (15 stays the key), `GFX_B4_SOLID` + `GFX_B4_INK(c)` (0..14), `GFX_B4_DITHER` (4x4 Bayer anchored to the screen, level 0..16). Setup in flash, the row loops in SRAM: 538 B of RAM and ~470 B of flash once called, no calls out of the SRAM part (frame pointer kept, so no `__riscv_save`). Host test: ~33,000 random cases against a pixel-at-a-time reference; in its own folder because `chsim.py test` links every `extras/tests/*.cpp` together (CHGfx's own 19,962 checks still pass). Checked 2026-10-03: CHWords, CHWordWheel, CHCrossword byte-identical with and without it (50,404, 50,376, 50,416 B). | `04736fe`, `patches/0004-CHGfx-P4-gfx_blit4k-a-keyed-word-blit-at-any-x-with-.patch` |
| P5 | CHGfx `src/CHGfx_blit4k.cpp`, `extras/tests/blit4k/test_blit4k.cpp`, `src/CHGfx.h` and README (comments) | `gfx_blit4k`'s remap and ink made fast: they fold into one colour map M (the remap, then the ink over all but 15; M[15] always 15, so the key stays the key and the table's entry 15 is still never read), spread over a 256-byte table of pixel pairs (`T[lo \| hi << 4] = M[lo] \| M[hi] << 4`, swapped for a mirrored blit) that each remapped or inked call builds (64 word stores, ~10 us) on the stack of a function of its own, so plain, mirrored and dithered calls neither build it nor go deeper: a load per two pixels instead of a nibble at a time (~22 instructions a source word, was ~80). All paths: the copy loop picked once a row (no flag tests per word), the mirror a rotate and two delta swaps (no spills), the merge keeping the previous word in a register (~26 instructions a word stored, was ~28). Output bit-identical: the host test (P4's ~33,000 cases plus every pixel pair with both flips at every x phase, entries above 15 and of 15, a table changed between calls, REMAP without a table: 33,617 checks) and CHGfx's 19,962 pass; Ethan's Critters' 271 simulator images are pixel-identical. SRAM part 538 -> 632 B, still no calls out of it (checked in the LTO image); remapped and inked calls take 256 B more stack. Expected on the board (32x32; disassembly and a cycle model fitted to P4's B5 numbers): remapped ~235 us (455), mirrored ~195 (237), plain ~134 / ~153 at x % 8 = 0 / 3 (149 / 170). Checked 2026-10-03: applies on `out/upstream` after 0001-0004 and gives `chgame/`'s files; CHWords, CHWordWheel, CHCrossword byte-identical with the pristine, P4 and P5 CHGfx (50,404, 50,376, 50,416 B). | `f7f5dbc`, `patches/0005-CHGfx-P5-gfx_blit4k-remaps-and-inks-through-a-table-.patch` |
| P6 | CHGame `src/chgame/Input.cpp`, `src/chgame/Audio.cpp`; CHGfx `src/CHGfx.cpp`; CHSd `src/SdSpi.cpp`; `tools/device.py`, `tools/chgame.py` | **CHGame Rev1 (and Rev 1.5), backported from upstream** (`c917cda`, "Rev1 and Rev 1.5 boards, an attempt at a stable pinout", board package 0.4.0), code only, all under `ARDUINO_CHGAME_REV1` (the board package's `-DARDUINO_{build.board}`) or `CHGFX_BL_PIN` (the Rev1 variant's): the buttons (UP PB0, DOWN PB1, LEFT PC3, RIGHT PC0, A PB11; B, SELECT, START as Rev0), the buzzer on TIM2 CH2 / PA1 (forced low when silent: PA1 high is DC through the coil) and the LED on PB10, the card's CS on PB3 (`SD_CS_PORT`/`SD_CS_BIT`), and the switched backlight on PB9: `gfx_begin()` holds it off, flushes the (black) framebuffer, sends DISPON, then lights it. The panel's other pins come from the Rev1 variant (LCD_DC PB4, SD_CS PB3), which `CHGfx.h`'s `#ifndef` defaults let win (checked: the preprocessed library sources of a rev1 build). Not taken: upstream's `chgame_beforeExit()` hook (for the CHPower add-on, which this game does not use; it would add bytes to rev0), the header comments, Draw.cpp's rounder corners, and CHSd's idle byte before each command (`b88266a`, a card fix for strict SanDisk cards, not a pin change; it changes rev0's image: a mistake, see Upstream's own fixes below; taken since as P7). The tools: `--board rev0\|rev1` / `$CHGAME_BOARD` (default rev0), builds in `build/<board>/<release\|debug>` (upstream's layout: its `chgame export --no-build` reads it), rev1 uploads through `arduino-cli` with the rev1 FQBN so the board package passes `-device rev1`. Checked 2026-11-24: the rev0 release image byte-identical to v1.0's (50,180 B) with the board package 0.4.0-local and these sources; rev1 release 50,264 B (+84 B, both save pages), RAM 17,800 B as rev0. A backport, not for upstream: it is upstream's own code. | `6b4ee65`, `patches/0006-chgame-P6-CHGame-Rev1-and-Rev-1.5-backported-from-up.patch` |
| P7 | CHSd `src/SdSpi.cpp` | **One idle byte before each command**, the SD spec's N_RC (at least 8 clocks between a response and the next command; Physical Layer Simplified Specification, SPI mode timing, 7.5). Card setup sent its commands back to back, 10-12 in an `init()` (`read()`, `stream()`, `recover()` and `readReg()` already waited first); a strict card (a SanDisk 32 GB, "SK32G") took the next command misaligned and stopped answering until it lost power, so the game showed no card where the SD menu read it (v1.0 and v1.1). Contributed by Willems Davy (joyrider3774) as this repository's PR #4, tested on a board with that card; the same change as upstream's `b88266a` (CHGame PR #21, merged 2026-10-09, board package 0.4.0). Release image +8 B a board (rev0 50,188, rev1 50,272), rev0 debug +4 B; RAM unchanged; the simulator does not compile `SdSpi.cpp`. A backport: upstream has it. | `9b50f21` (merged as `9b5e839`), `patches/0007-CHSd-send-8-idle-clocks-before-each-command-so-more-.patch` |
| P8 | CHSd `src/SdSpi.cpp`, `tests/test_spi.cpp` (new), `tests/spi/Arduino.h` (new), `tests/run_tests.py` | **CMD59: the card's CRC checking off**, right after CMD0 (upstream's `93905a8`, board package 0.3.0, verbatim). CHSd sends fixed CRC bytes; CHSDtoUSB turns checking on, the card stays powered across a reset (as `tools/card_sync.py` leaves it when it uploads the game), and CMD0 need not turn it off, so such a card refuses setup: no card. **Upstream's card-model test** (`93905a8`, `4d6c454`, `c917cda`): the real `SdSpi.cpp`, built 32-bit, against a strict card (CRC checking kept on through a reset, N_RC enforced), 7 cases on each board's chip select; `run_tests.py` as upstream's, P1's `FatStream.cpp` kept in the FAT test. `ec test` runs it as well (`spi`, `spi_rev1` in the game's `tools/game.py`). The model on the game's CHSd: 25 failures before P7, 18 after it (the CRC cases), none after P8, on both boards. Release image +12 B (rev0 50,200, rev1 50,280), rev0 debug 50,884 B (+12; rev1's lean debug build was already over and is now 64 B over); RAM unchanged. Checked 2026-12-02: 0001-0008 apply with `git am` to `e876774c`, and the result equals all 118 of `chgame/`'s vendored files. A backport: upstream has it. | `f230c51`, `patches/0008-chgame-P8-CHSd-s-CMD59-and-its-SPI-card-model-test-b.patch` |

## Upstream's own fixes

The SD games' byte-identical images are a rule for this project's own
changes (P1-P5, meant for upstream). They are no reason to keep upstream's
fixes out: a fix upstream makes to a vendored file is taken as a backport
(P6-P8), even when it changes this game's image. P6 left out `b88266a` to
keep rev0's image equal to v1.0's, and v1.1 shipped without it while this
repository's PR #4 for the same fix was open; neither version has P7 or P8.
A newer board package does not bring such fixes either: the game builds
the libraries in `chgame/`, never the board package's copies
(`tools/device.py` passes them with `--library`).

So before a release, list upstream's commits to the vendored paths since
the vendored commit, in the CHGame checkout:

    git log --oneline e876774c..origin/main -- platform/board/arduino/CHGame/libraries/CHGame platform/board/arduino/CHGame/libraries/CHGfx platform/board/arduino/CHGame/libraries/CHSd tools

and note each fix here as taken or set aside, and why. As of 2026-12-02
(upstream `921c348`), besides P6-P8: CHGfx 1.3.1's 12 bpp-only start
(`93905a8`, 168-460 B of image and 176 B of RAM back in upstream's
sketches) is not tried yet and may be worth it here; CHGfx 1.3.2's
`gfx_setSpiDiv()` (`407286b`) is not called; the libraries linked from
archives (`e68b668`) left every upstream game's image unchanged; CHGame's
Mask and Draw additions (`10d83e0`, `f063b3c`) are new functions this game
does not use; upstream's tools changes are not gone through.

## Status and evidence (P1-P5, the whole series)

**Upstream:** not offered yet. The steps (branch at `e876774c`, `git am`
0001-0005, version bumps CHSd 1.1.0 and CHGfx 1.4.0, the tests, the size
check of every game) are in `docs/streaming-report.md`, section 10
(Upstreaming). M8d (the sprites drawn while the world streams) changed
nothing under `chgame/`, so the series is final as listed.

**Re-checked on 2026-10-03 after M8, on the final `chgame/`** (for the
report):

- **The series applies.** 0001-0005 apply in order with `git am` to a
  pristine export of `out/upstream` (`e876774c`). The result equals
  `chgame/`'s 101 files under `platform/board/arduino/CHGame/libraries/`
  and `tools/` byte for byte. The other 15 vendored files are unchanged
  from upstream, so every difference from upstream is in a patch.
- **The SD games are byte-identical.** CHWords, CHWordWheel and
  CHCrossword built with arduino-cli (the FQBN above, all three libraries
  given with `--library`) give the same `.bin` with upstream's CHGame,
  CHGfx and CHSd and with `chgame/`'s: 50,404, 50,376 and 50,416 B, MD5
  starting `0c0e97216cde`, `d6cb81fe301f` and `888562450cc9`. The build
  cache shows each build used the intended library folders.
- **The simulator check passes in both trees.**
  `chgame check --quick --no-device` on the three games gives ALL GOOD
  with the pristine tools and with the patched ones. The 236 images their
  scripts leave (83, 93, 60) are pixel-identical.
- **The host tests pass:**
  - CHSd's `tests/run_tests.py`, full, with the FAT32 images: ALL OK.
    It prints a count per test and no total: 36,969 checks in all, 19,080
    on the pretend card, 2 with no card and 17,887 on the 14 disk images
    (pristine upstream: 23,588);
  - CHGfx's tests (`chgame --sketch CHGfx test`): 19,962 checks, 0
    failures;
  - the `blit4k` test: `ec test`, or standalone in a CHGame checkout with
    the command in `docs/streaming-report.md` section 10, step 5 (33,617
    checks).
- **Dry run of the upstreaming steps** (review, 2026-10-04): a clone of
  `out/upstream` at `e876774c`, `git am` of 0001-0005 (clean), then from
  its root CHSd's `run_tests.py` (ALL OK, the counts above), `chgame.py
  --sketch CHGfx test` (19,962, 0 failures), the `blit4k` command (33,617,
  0 failures) and `chgame.py --sketch CHWords check --quick --no-device`
  (ALL GOOD). The clone's 116 vendored files equal `chgame/`'s.

**On the board** (ECBench, `bench/results/`):
- P1: every ECBench read (B2, B3, B4, B8) goes through `fat::stream()`,
  on a file in one run: B4's 34,000 blocks with 0 bad and 0 failed. (Ethan's
  Critters itself still splits runs in its own `card::stream()`, the
  loop P1 was lifted from.)
- P2: 20 of 20 forced timeouts recovered by `sd::recover()` without
  `init()` and re-read correctly; `recover()` takes 66 us and `init()`
  4,118 us.
- P4: `gfx_blit4k` 32x32 takes 149 us even x, 170 odd, 237 mirrored,
  180 dithered, 455 remapped. `gfx_blit` takes 226 / 442.
- P5: not measured yet. ECBench B5 has its cases (`blit4k32_rmflip`,
  `_solid`, `blit4k24_odd`, `_remap`).

## Not needed after all

- `tools/device.py` reading the board from an environment variable: the
  staged board package `0.3.0-local` (installed from `tools/release/stage.py`
  in a CHGame checkout) has the `rev0` board the tools ask for.
