# ProPresenter handoff

The MVP writes TXT, PPTX, PDF and experimental native `.pro` files for manual import.
The church uses 7.0 and 21 and may use 22. Test these builds separately. The
reported PPTX import normalizes type size. The native writer bypasses that
conversion by storing the saved layout in a standalone document.

The pilot operator reported a successful native import. The exact build and
display settings are unconfirmed. For the separate WorshipTools Presenter app,
see [Mac import troubleshooting](TROUBLESHOOTING.md#worshiptools-presenter-on-mac).

## Native file checks · December 15, 2026

The binary writer uses the MIT-licensed, unofficial
[ProPresenter7-Proto definitions](https://github.com/greyshirtguy/ProPresenter7-Proto).
The app bundles a compiled descriptor set from `Proto7.16.2`, pinned to
[d8df94b](https://github.com/greyshirtguy/ProPresenter7-Proto/tree/d8df94bde80d56bd4a00be0a8b11fd25874f2011/Proto7.16.2).
Rebuild with protoc 3.21.12 from that folder using
`protoc --include_imports --descriptor_set_out=presentation-7.16.2.pb presentation.proto`.
The SHA-256 is `32c7049c79711a3be94b4b905be0799a5988432cb8a73044918774786238f114`.
Keep the upstream license with the descriptor. The runtime needs no network or compiler.

| Schema | Upstream commit and directory | Clear and solid test decks |
|---|---|---|
| Early 7.x, exact release unknown | [b9a89df](https://github.com/greyshirtguy/ProPresenter7-Proto/tree/b9a89df/proto) · proto | Decoded |
| 7.16.2 | d8df94b · Proto7.16.2 | Decoded |
| 21.4 | [6931e91](https://github.com/greyshirtguy/ProPresenter7-Proto/tree/6931e91/autogen-proto) · autogen-proto | Decoded |
| 22.1 | [8fde993](https://github.com/greyshirtguy/ProPresenter7-Proto/tree/8fde993/autogen-proto) · autogen-proto | Decoded |

Run `ReChorder-lab/scripts/check_native_export.py` with the lab interpreter,
each compiled descriptor path and optional `--output ReChorder-tests/artifacts/native`.
Both original test decks had 15 cues in seven groups, including three chorus
visits. Removing unknown fields changed neither message under any tested
schema. The probe checked group links, dimensions, active cues, font attributes,
background flags and fixed sizing. macOS textutil recovered every text box.
A separate Cocoa HTML conversion showed Arial at size 72 on the first slide.
The [parser project's test files](https://github.com/ChrisMBarr/propresenter-parser/tree/647db4a62e86d32175e55e573666e92d2ef027cd/sample-files)
provided examples of Windows 7.13.2 and macOS 20.0.1 document structures.

This checks a shared subset. It cannot establish application compatibility,
including exact 7.0 or how new documents will open in older versions.
Keep the original export for each version test. The writer never opens or
round-trips user-authored ProPresenter files.

## V1 direct export

The planned workflow sends a saved arrangement to a destination chosen by the
operator. The delivery mechanism is open. Validate a documented import operation
or native file workflow against the actual supported releases. The prior
prototype inspected libraries and connection state but never delivered a deck.
[Renewed Vision API reference](https://openapi.propresenter.com/)

## Real-installation acceptance procedure

Repeat separately for **7.0, 21 and 22 when available**, on each intended OS. Record exact version/build, OS, text import settings, and installed fonts.

1. Create a disposable test library and back it up. Keep all production libraries untouched.
2. Import a locally authored TXT fixture into ReChorder. Correct metadata, save, arrange `verse1, chorus1, verse2, chorus1, bridge, chorus1`, and generate with two lines per slide. Include title/copyright for another run.
3. Export TXT using blank-line delimiters. Use the installed version's text-import options for UTF-8 and a new slide at each blank line. If the importer cannot express that behavior, record failure and use the available fallback; do not mark verified.
4. Compare slide count, all lyric text, order, Unicode, stanza/manual breaks, repeated sections, and copyright with the generated model and preview.
5. Import PPTX using the workflow available in that installation. Record whether the result is rendered images or editable text and whether PowerPoint is required. Compare aspect ratio, backgrounds, font substitutions, margins, slide order/count, and attribution.
6. Export/reopen a presentation where supported and compare it with the imported content. Restart both applications and verify persisted history. Record each outcome with the tested build.
7. For v1, deliver a new arrangement directly to the test library. Verify the destination, reopen the result, and check that cancellation, errors, and retries preserve existing presentations.

For the native test, import the clear and solid decks. Check for 15 readable
slides, seven named groups in the selected arrangement and an editable 72 pt
Arial lyric box with automatic scaling off. The 960 × 540 canvas should show
a box at (76.8, 43.2) sized 806.4 × 453.6. Check the clear version over a
background and the solid version with visible section labels. Save, reopen and
repeat on the other build. The pilot import succeeded. These version-specific layout checks remain open.
