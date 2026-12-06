"""Build step: download the Habibi-TTS Arabic models (Modern Standard + Iraqi) and the vocoder, so the container runs offline."""
import shutil
from importlib.resources import files
from huggingface_hub import hf_hub_download
for d, step in (("MSA", 200000), ("IRQ", 100000)):
    hf_hub_download("SWivid/Habibi-TTS", f"Specialized/{d}/model_{step}.safetensors")
    hf_hub_download("SWivid/Habibi-TTS", f"Specialized/{d}/vocab.txt")
from f5_tts.infer.utils_infer import load_vocoder
load_vocoder(vocoder_name="vocos", is_local=False, device="cpu")          # caches charactr/vocos-mel-24khz
print("prefetch ok")
