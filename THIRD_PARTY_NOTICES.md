# Third-party notices

Budgie is released under the [MIT License](LICENSE). The company logos shown in front of transactions are not covered by it. They are bundled in `frontend/src/lib/brands/icons.ts` and `frontend/src/lib/brands/arcticons.ts`; a running instance serves the attribution at `/brand-icons.txt`.

## Simple Icons

Most logos come from [Simple Icons](https://simpleicons.org), released under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

## Font Awesome Free

The Amazon, Microsoft, Xbox and OpenAI icons are brand icons of [Font Awesome Free](https://fontawesome.com) by Fonticons, Inc., licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ([Font Awesome Free License](https://fontawesome.com/license/free)). Changes: the icons were converted to path data and are displayed in colours chosen by Budgie.

## Arcticons

Further logos are line icons of [Arcticons](https://arcticons.com) by Donnnno and contributors, licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Changes: the icons were converted to path data, and their stroke width and colours were changed.

**`frontend/src/lib/brands/arcticons.ts` is licensed under CC BY-SA 4.0, not under the MIT License.** If you share it, changed or not, keep the attribution and use the same licence.

## Text recognition in the api image

The `api` image contains these components for reading receipt photos, installed unchanged from PyPI with their licence files:

- [RapidOCR](https://github.com/RapidAI/RapidOCR) (Apache-2.0) with the PP-OCRv6 and PP-OCR classification models of [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) (Apache-2.0, weights © Baidu and the PaddleOCR rights holders)
- [ONNX Runtime](https://github.com/microsoft/onnxruntime) (MIT)
- [OpenCV](https://github.com/opencv/opencv-python) headless (Apache-2.0; its wheel includes FFmpeg libraries under the LGPL-2.1 and other libraries, listed in its `LICENSE-3RD-PARTY.txt`)
- [Pillow](https://python-pillow.github.io) (MIT-CMU)
- [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) (Apache-2.0 or BSD-3-Clause) with PDFium (BSD-style licence)

## Trademarks

All brand names and logos are trademarks of their respective owners. Budgie uses them only to identify the payee of a transaction. This implies no affiliation with or endorsement by these companies, and the licences above grant no trademark rights.

If you own a brand and want its logo removed, or you use Budgie and think a logo should not be shown, please [open an issue](https://github.com/Jeansy91/budgie/issues).
