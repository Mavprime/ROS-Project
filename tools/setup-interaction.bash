#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/interaction
cd build/interaction
touch COLCON_IGNORE
python3 -c 'import cv2, numpy, requests'
python3 -m pip install --target packages --no-deps vosk==0.3.45 srt cffi pycparser mediapipe==0.10.21 protobuf==4.25.5 absl-py flatbuffers attrs tqdm sounddevice
if [ ! -d vosk-model-small-en-us-0.15 ]; then
    curl -fLsS --retry 2 https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip -o en.zip
    python3 -m zipfile -e en.zip .
fi
