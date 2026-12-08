# Third-party components

This distribution includes Python and the packages pinned in `requirements.txt`. License and attribution texts are in `LICENSES/`. PyInstaller builds the executable; its bootloader exception applies to the bundled application. No personal credentials are required or included.

## OCR

- RapidOCR: https://github.com/RapidAI/RapidOCR (Apache-2.0).
- PaddleOCR: https://github.com/PaddlePaddle/PaddleOCR (Apache-2.0).
- Recognition model: `ch_PP-OCRv5_rec_mobile.onnx`, distributed by RapidAI, unmodified.
- Model source: https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/ch_PP-OCRv5_rec_mobile.onnx
- SHA256: `5825fc7ebf84ae7a412be049820b4d86d77620f204a041697b0494669b1742c5`.
- Detection/classification models and configuration are supplied by `rapidocr-onnxruntime`.
- Inference uses ONNX Runtime: https://github.com/microsoft/onnxruntime (MIT).

## Video and tray integration

OpenCV is distributed as the pinned `opencv-python` wheel. Its Windows video DLL contains FFmpeg under the terms described in `LICENSES/opencv-python/`, including LGPL notices and upstream source URLs. No separate GPL FFmpeg executable is included. OpenCV and FFmpeg source/build information: https://github.com/opencv/opencv-python and https://github.com/opencv/opencv_3rdparty/tree/ffmpeg/4.x .

Tray integration uses unmodified pystray (LGPL-3.0): https://github.com/moses-palmer/pystray/tree/v0.19.5 . Users can modify/replace LGPL components and rebuild this application from the published source using `requirements-build.txt` and `build.py`; edit dependency versions or install replacement builds before invoking PyInstaller. The components are not statically linked into project source. Reverse engineering to debug modifications to those components is permitted under their applicable licenses. LGPL-3.0 and GPL-3.0 texts are included in `LICENSES/`.

## Game information

Public name/skill-name indexes are derived from the mobile edition official public general catalog: https://www.sanguosha.cn/hero.html . Complete current descriptions are retrieved only on demand from that service and cached on the user's own device. BWiki links: https://wiki.biligame.com/msgs/ . Short built-in card explanations are paraphrases, with source links and missing-information markers. Game content and trademarks belong to their respective rights holders.
