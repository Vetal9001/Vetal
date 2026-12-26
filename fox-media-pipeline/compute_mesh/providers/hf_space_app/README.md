---
title: FOX ROBOCOP GPU CHECK
emoji: 🦊
colorFrom: gray
colorTo: red
sdk: gradio
sdk_version: 5.49.1
python_version: 3.10
app_file: app.py
pinned: false
---

# FOX ROBOCOP — ZeroGPU verification

Bounded synthetic CUDA stress test only. No model downloads, private assets, or external inference APIs.

Important: the `hardware` YAML key does not assign Space hardware. The deployment workflow explicitly requests Hugging Face's legacy ZeroGPU flavor `zero-a10g` through the owner API, then verifies the live runtime and quota before a single bounded test. If ZeroGPU cannot be confirmed, the workflow stops without invoking CUDA.
