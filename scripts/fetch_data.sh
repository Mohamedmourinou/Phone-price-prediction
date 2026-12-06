#!/usr/bin/env bash
# Downloads the PhoneDB specifications dump (25 000 devices, 420 MB of JSON) into data/raw/.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw
curl -fL --retry 3 -o data/raw/phonedb.json \
  https://huggingface.co/datasets/Nadirova/Phone_SpecsDataset_25K/resolve/main/PhoneSpecsDataset25K.json
ls -lh data/raw
