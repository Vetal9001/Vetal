"""FOX ROBOCOP bounded ZeroGPU CUDA stress/attestation app."""
from __future__ import annotations
import hashlib, json, time
import gradio as gr
import spaces
import torch

CHALLENGE = "FOX_ROBOCOP_HARD_TEST_2026_12_26"
MAX_SECONDS = 18.0

@spaces.GPU(duration=20)
def hard_test(challenge: str, size: int, iterations: int):
    if challenge != CHALLENGE:
        raise gr.Error("Challenge mismatch; refusing execution.")
    if size not in (512, 1024, 1536, 2048) or iterations not in (1, 2, 3):
        raise gr.Error("Unsupported bounded test parameters.")
    if not torch.cuda.is_available():
        raise gr.Error("CUDA unavailable inside allocated GPU function.")
    device = torch.device("cuda")
    started = time.perf_counter()
    generator = torch.Generator(device=device).manual_seed(20261226)
    a = torch.rand((size, size), device=device, generator=generator, dtype=torch.float16)
    b = torch.rand((size, size), device=device, generator=generator, dtype=torch.float16)
    checksum = 0.0
    for _ in range(iterations):
        c = torch.matmul(a, b)
        torch.cuda.synchronize(device)
        checksum += float(c[0, 0].item())
        if time.perf_counter() - started > MAX_SECONDS:
            raise gr.Error("Hard test exceeded 18-second safety budget.")
    elapsed = time.perf_counter() - started
    digest = hashlib.sha256(f"{challenge}:{size}:{iterations}:{checksum:.8f}".encode()).hexdigest()
    report = {
        "status": "PASS", "execution": "real_cuda_inside_spaces.GPU",
        "gpu_name": torch.cuda.get_device_name(device), "device": str(c.device),
        "matrix_size": size, "iterations": iterations,
        "gpu_runtime_seconds": round(elapsed, 4), "checksum": round(checksum, 8),
        "result_sha256": digest, "challenge": challenge,
    }
    return report, json.dumps(report, indent=2)

with gr.Blocks(title="FOX ROBOCOP GPU Hard Test") as demo:
    gr.Markdown("# FOX ROBOCOP — GPU hard test\nBounded real CUDA stress; no model downloads or paid fallback.")
    challenge = gr.Textbox(value=CHALLENGE, label="Fixed challenge", interactive=False)
    size = gr.Dropdown(choices=[512, 1024, 1536, 2048], value=1024, label="Matrix size")
    iterations = gr.Radio(choices=[1, 2, 3], value=2, label="Iterations")
    run = gr.Button("Run bounded CUDA hard test", variant="primary")
    result = gr.JSON(label="Attested result")
    raw = gr.Code(label="Machine-readable report", language="json")
    run.click(hard_test, inputs=[challenge, size, iterations], outputs=[result, raw], api_name="robocop_gpu_attestation")

if __name__ == "__main__":
    demo.launch()
