"""Minimal owner-deployable Hugging Face ZeroGPU attestation Space.

This file is a template only. It does not create or deploy a Space.
Run the benchmark inside @spaces.GPU so CUDA is a real allocated GPU,
not the ZeroGPU compatibility/emulation context outside the decorated call.
"""
from __future__ import annotations

import time

import gradio as gr
import spaces
import torch


@spaces.GPU(duration=20)
def robocop_gpu_attestation(challenge: str) -> dict:
    if challenge != "FOX_PROVIDER_SMOKE_OK":
        raise ValueError("unexpected synthetic challenge")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available inside the allocated GPU function")

    device = torch.device("cuda")
    started = time.perf_counter()
    # Small deterministic matrix workload: real CUDA allocation + kernel execution.
    generator = torch.Generator(device=device)
    generator.manual_seed(20261226)
    left = torch.rand((512, 512), generator=generator, device=device)
    right = torch.rand((512, 512), generator=generator, device=device)
    result = torch.matmul(left, right)
    torch.cuda.synchronize(device)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 3)

    return {
        "status": "PASS",
        "device": str(result.device),
        "cuda_available": torch.cuda.is_available(),
        "gpu_name": torch.cuda.get_device_name(device),
        "gpu_runtime_ms": elapsed_ms,
        "checksum": round(float(result.sum().item()), 6),
        "challenge": challenge,
    }


demo = gr.Interface(
    fn=robocop_gpu_attestation,
    inputs=gr.Textbox(value="FOX_PROVIDER_SMOKE_OK", label="Synthetic challenge"),
    outputs=gr.JSON(label="ROBOCOP GPU attestation"),
    api_name="robocop_gpu_attestation",
)

if __name__ == "__main__":
    demo.launch()
