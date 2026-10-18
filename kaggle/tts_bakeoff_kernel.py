# Rags2Riches V0: TTS bake-off on a Kaggle GPU (see docs/VIDEO_PLAN.md, section 6.2).
# Every engine runs in its own venv (--system-site-packages) as a subprocess, so a broken install
# cannot hurt the others. Afterwards Whisper transcribes every clip to measure the character error rate.
# Output: /kaggle/working/out/{results.json, <engine>/<clip>.wav, whisper.json, log.txt}

import json
import os
import subprocess
import sys
import textwrap
import time

OUT = "/kaggle/working/out"
WORK = "/tmp/bake"
T0 = time.time()
os.makedirs(OUT, exist_ok=True)
os.makedirs(WORK, exist_ok=True)

TEXTS = {
    # numbers are already written the way they should be spoken (the real pipeline normalises first)
    "market": "市場情緒偏向謹慎。恐慌指數大約在二十附近，十年期公債殖利率來到百分之五點一，"
              "而且有百分之四十五的標的站在五十日均線之上，代表市場廣度正在轉弱。",
    "debate_bull": "我認為美光被低估了。它的本益比只有四點二倍，而且記憶體價格還在上漲，"
                   "這個景氣循環的獲利還沒有反映在股價上。",
    "debate_bear": "我不同意。這種低本益比正是景氣循環股的陷阱，獲利一旦見頂，股價往往提前下跌。"
                   "更何況現在利率這麼高，估值不應該拿高峰獲利來算。",
    "numbers": "美光，代號 MU，目標價是兩百三十元，停損價是一百九十八點五元。"
               "人工智慧基金的淨值是十萬零三百二十一元，比標普五百多了百分之零點三。",
    "raw": "今天 VIX 是 19.99，MU 的 PEG 是 0.8，AI 基金對 SPY 的 Beta 為 1.12。",
}
REF = {  # what Whisper should hear, for the clips whose text differs from what is spoken
}

ENGINE_SCRIPTS = {}

ENGINE_SCRIPTS["qwen"] = r'''
import json, sys, time, torch, soundfile as sf
from qwen_tts import Qwen3TTSModel
TEXTS = json.load(open(sys.argv[1])); out = sys.argv[2]; res = []
plan = [("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice", "q17", ["Vivian", "Serena", "Uncle_Fu", "Dylan"]),
        ("Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice", "q06", ["Vivian", "Uncle_Fu"])]
for repo, tag, speakers in plan:
    for dtype in ((torch.float16, torch.float32) if tag == "q17" else (torch.float32,)):
        try:
            t0 = time.time()
            m = Qwen3TTSModel.from_pretrained(repo, device_map="cuda:0", dtype=dtype, attn_implementation="sdpa")
            load = time.time() - t0
            break
        except Exception as e:
            print("load failed", repo, dtype, repr(e)[:300], flush=True); m = None
    if m is None:
        res.append({"engine": tag, "error": "load failed"}); continue
    torch.cuda.reset_peak_memory_stats()
    for sp in speakers:
        for key, text in TEXTS.items():
            if sp not in ("Vivian", "Uncle_Fu") and key != "market":
                continue
            for instruct in ([None, "用自然、沉穩的台灣新聞主播語氣說"] if (sp == "Vivian" and tag == "q17") else [None]):
                name = f"{tag}_{sp}{'_tw' if instruct else ''}_{key}"
                try:
                    t0 = time.time()
                    kw = dict(text=text, language="Chinese", speaker=sp)
                    if instruct: kw["instruct"] = instruct
                    wavs, sr = m.generate_custom_voice(**kw)
                    dt = time.time() - t0
                    sf.write(f"{out}/{name}.wav", wavs[0], sr)
                    dur = len(wavs[0]) / sr
                    res.append({"clip": name, "engine": tag, "speaker": sp, "text_key": key, "dtype": str(dtype),
                                "load_s": round(load, 1), "gen_s": round(dt, 2), "audio_s": round(dur, 2),
                                "rtf": round(dt / dur, 3), "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2)})
                    print("ok", name, res[-1]["rtf"], flush=True)
                except Exception as e:
                    res.append({"clip": name, "engine": tag, "error": repr(e)[:300]}); print("fail", name, repr(e)[:300], flush=True)
    if tag == "q17":
        try:
            texts = [TEXTS[k] for k in ("market", "debate_bull", "debate_bear", "numbers")] * 2
            t0 = time.time()
            wavs, sr = m.generate_custom_voice(text=texts, language=["Chinese"] * len(texts), speaker=["Vivian"] * len(texts))
            dt = time.time() - t0; dur = sum(len(w) / sr for w in wavs)
            res.append({"clip": "q17_batch8", "engine": tag, "gen_s": round(dt, 2), "audio_s": round(dur, 2),
                        "rtf": round(dt / dur, 3), "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2)})
            sf.write(f"{out}/q17_batch8_first.wav", wavs[0], sr)
            print("batch ok", res[-1], flush=True)
        except Exception as e:
            res.append({"clip": "q17_batch8", "error": repr(e)[:300]}); print("batch fail", repr(e)[:300], flush=True)
    del m; torch.cuda.empty_cache()
json.dump(res, open(f"{out}/_res.json", "w"), ensure_ascii=False)
'''

ENGINE_SCRIPTS["kokoro"] = r'''
import json, sys, time, torch, numpy as np, soundfile as sf
from kokoro import KPipeline
TEXTS = json.load(open(sys.argv[1])); out = sys.argv[2]; res = []
t0 = time.time(); pipe = KPipeline(lang_code="z", repo_id="hexgrad/Kokoro-82M"); load = time.time() - t0
for voice in ("zf_xiaobei", "zm_yunjian"):
    for key, text in TEXTS.items():
        name = f"kokoro_{voice}_{key}"
        try:
            t0 = time.time(); parts = [a for _, _, a in pipe(text, voice=voice, speed=1.0)]
            audio = np.concatenate([p.numpy() if hasattr(p, "numpy") else np.asarray(p) for p in parts]); dt = time.time() - t0
            sf.write(f"{out}/{name}.wav", audio, 24000)
            res.append({"clip": name, "engine": "kokoro", "speaker": voice, "text_key": key, "load_s": round(load, 1),
                        "gen_s": round(dt, 2), "audio_s": round(len(audio) / 24000, 2), "rtf": round(dt / (len(audio) / 24000), 3),
                        "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2)})
            print("ok", name, flush=True)
        except Exception as e:
            res.append({"clip": name, "engine": "kokoro", "error": repr(e)[:300]}); print("fail", name, repr(e)[:300], flush=True)
json.dump(res, open(f"{out}/_res.json", "w"), ensure_ascii=False)
'''

ENGINE_SCRIPTS["cosy"] = r'''
import json, sys, time, torch, torchaudio
sys.path[:0] = ["/tmp/bake/CosyVoice", "/tmp/bake/CosyVoice/third_party/Matcha-TTS"]
from cosyvoice.cli.cosyvoice import AutoModel
from huggingface_hub import snapshot_download
TEXTS = json.load(open(sys.argv[1])); out = sys.argv[2]; prompt_wav = sys.argv[3]; prompt_text = sys.argv[4]; res = []
d = snapshot_download("FunAudioLLM/Fun-CosyVoice3-0.5B-2512", local_dir="/tmp/bake/cosy_model")
t0 = time.time(); m = AutoModel(model_dir=d); load = time.time() - t0
torch.cuda.reset_peak_memory_stats()
for key, text in TEXTS.items():
    name = f"cosy_ref_{key}"
    try:
        t0 = time.time(); chunks = []
        for r in m.inference_zero_shot(text, "You are a helpful assistant.<|endofprompt|>" + prompt_text, prompt_wav, stream=False):
            chunks.append(r["tts_speech"])
        wav = torch.cat(chunks, dim=1); dt = time.time() - t0
        torchaudio.save(f"{out}/{name}.wav", wav.cpu(), m.sample_rate)
        dur = wav.shape[1] / m.sample_rate
        res.append({"clip": name, "engine": "cosy", "speaker": "ref=Qwen Vivian", "text_key": key, "load_s": round(load, 1),
                    "gen_s": round(dt, 2), "audio_s": round(dur, 2), "rtf": round(dt / dur, 3),
                    "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2)})
        print("ok", name, flush=True)
    except Exception as e:
        res.append({"clip": name, "engine": "cosy", "error": repr(e)[:300]}); print("fail", name, repr(e)[:300], flush=True)
json.dump(res, open(f"{out}/_res.json", "w"), ensure_ascii=False)
'''


def log(msg):
    line = f"[{time.time() - T0:6.0f}s] {msg}"
    print(line, flush=True)
    with open(f"{OUT}/log.txt", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sh(cmd, timeout=1800, env=None):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=env)
    return r.returncode, (r.stdout + r.stderr)


def venv(name, pip_cmds, python="3.12"):
    """Own interpreter + packages per engine (uv fetches the Python; Kaggle's 3.13 lacks wheels for some)."""
    path = f"{WORK}/venv_{name}"
    rc, o = sh(f"uv venv --python {python} {path}")
    if rc:
        log(f"venv {name} failed: {o[-800:]}")
        return None
    for cmd in pip_cmds:
        rc, o = sh(f"uv pip install --python {path}/bin/python {cmd}", timeout=2400)
        if rc:
            log(f"pip install {cmd} failed: {o[-1500:]}")
            return None
    return f"{path}/bin/python"


def run_engine(name, py, extra_args=()):
    d = f"{OUT}/{name}"
    os.makedirs(d, exist_ok=True)
    script = f"{WORK}/run_{name}.py"
    open(script, "w", encoding="utf-8").write(ENGINE_SCRIPTS[name])
    json.dump(TEXTS, open(f"{WORK}/texts.json", "w"), ensure_ascii=False)
    args = " ".join(f'"{a}"' for a in (f"{WORK}/texts.json", d, *extra_args))
    rc, o = sh(f"{py} {script} {args}", timeout=3000)
    open(f"{d}/stdout.txt", "w", encoding="utf-8").write(o[-20000:])
    log(f"{name}: exit {rc}; tail: {o[-600:]!r}")
    p = f"{d}/_res.json"
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else [{"engine": name, "error": f"no result, exit {rc}"}]


def main():
    log(sh("nvidia-smi --query-gpu=name,memory.total --format=csv")[1].strip())
    log(sh("python --version")[1].strip() + " torch " + sh("python -c 'import torch;print(torch.__version__)'")[1].strip())
    results = []
    json.dump(TEXTS, open(f"{WORK}/texts.json", "w"), ensure_ascii=False)
    log(sh("pip install -q uv")[1][-200:])

    py = venv("qwen", ["-U qwen-tts soundfile"])
    if py:
        results += run_engine("qwen", py)

    sh("apt-get update -qq && apt-get install -y -qq espeak-ng sox libsox-dev", timeout=900)
    py = venv("kokoro", ["\"kokoro>=0.9.4\" soundfile", "misaki[zh]"], python="3.11")
    if py:
        results += run_engine("kokoro", py)

    # CosyVoice3 needs a reference clip: use the Qwen Vivian clip of the first text (cloning a synthetic voice).
    ref = f"{OUT}/qwen/q17_Vivian_market.wav"
    if os.path.exists(ref):
        rc, o = sh(f"cd {WORK} && git clone -q --recursive https://github.com/FunAudioLLM/CosyVoice.git")
        if rc == 0:
            req = open(f"{WORK}/CosyVoice/requirements.txt").read().splitlines()
            skip = ("deepspeed", "tensorrt", "onnxruntime-gpu", "gradio", "fastapi", "grpcio", "tensorboard", "pyarrow",
                    "--extra-index", "torch==", "torchaudio==", "numpy==", "matplotlib", "openai-whisper", "pyworld")
            extra = "openai-whisper\ninflect\ntqdm\nhyperpyyaml\nlibrosa\n"
            keep = [l for l in req if l.strip() and not l.startswith(skip) and ";" not in l]
            open(f"{WORK}/cosy_req.txt", "w").write("\n".join(keep) + "\nonnxruntime-gpu\nHyperPyYAML\nmodelscope\nwetext\n" + extra)
            py = venv("cosy", ["torch==2.3.1 torchaudio==2.3.1 numpy==1.26.4", "-r " + f"{WORK}/cosy_req.txt", "soundfile"],
                      python="3.10")
            if py:
                results += run_engine("cosy", py, (ref, TEXTS["market"]))
        else:
            log(f"clone failed: {o[-500:]}")
    else:
        log("no reference clip, skipping CosyVoice")

    json.dump(results, open(f"{OUT}/results.json", "w"), ensure_ascii=False, indent=1)

    # Whisper CER (system python: transformers pipeline)
    log("whisper")
    code = textwrap.dedent(r'''
        import json, glob, os, re, sys, torch
        from transformers import pipeline
        texts = json.load(open(sys.argv[1])); out = sys.argv[2]
        asr = pipeline("automatic-speech-recognition", model="openai/whisper-large-v3",
                       torch_dtype=torch.float16, device="cuda:0")
        try:
            from opencc import OpenCC; t2s = OpenCC("t2s").convert
        except Exception:
            t2s = lambda s: s
        try:
            import cn2an
            to_digits = lambda s: cn2an.transform(s, "cn2an")
        except Exception:
            to_digits = lambda s: s
        def norm(s):
            s = to_digits(t2s(s)); s = s.replace("百分之", "").replace("%", "")
            return re.sub(r"[^\w]", "", s).lower()
        def cer(a, b):
            prev = list(range(len(b) + 1))
            for i, ca in enumerate(a, 1):
                cur = [i]
                for j, cb in enumerate(b, 1):
                    cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
                prev = cur
            return prev[-1] / max(len(a), 1)
        res = {}
        for p in sorted(glob.glob(out + "/*/*.wav")):
            name = os.path.basename(p)[:-4]; key = name.split("_", 2)[-1] if name.startswith(("q17", "q06")) else name.split("_")[-1]
            for k in texts:
                if name.endswith("_" + k): key = k
            h = asr(p, generate_kwargs={"language": "chinese", "task": "transcribe"})["text"]
            res[name] = {"heard": h, "cer": round(cer(norm(texts[key]), norm(h)), 3)}
        json.dump(res, open(out + "/whisper.json", "w"), ensure_ascii=False, indent=1)
    ''')
    open(f"{WORK}/whisper.py", "w").write(code)
    rc, o = sh(f"pip install -q opencc-python-reimplemented cn2an; python {WORK}/whisper.py {WORK}/texts.json {OUT}", timeout=1800)
    log(f"whisper exit {rc}: {o[-800:]!r}")
    log("done")


try:
    main()
except Exception as e:  # keep partial output downloadable
    log(f"fatal: {e!r}")
