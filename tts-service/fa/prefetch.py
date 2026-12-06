"""Build step: download the pinned models and warm the Hugging Face cache, so the container runs offline."""
import sys
from huggingface_hub import snapshot_download
snapshot_download("mehdi-hf/pocket-tts-farsi-v2", revision="134cad15209415c2973f713a5c4c400b95f9bb02", local_dir="/opt/models/pocket-tts-farsi-v2")
snapshot_download("mehdi-hf/Homo-GE2PE-Persian-HF", revision="e314087bc761e323d127ee7899cb34f7c7d697cd", local_dir="/opt/models/ge2pe")
from pocket_tts import TTSModel
TTSModel.load_model(config="/opt/models/pocket-tts-farsi-v2/model.yaml")     # caches the hf:// files it references
print("prefetch ok")
