import torch

print("=" * 50)
print("ETHERION — PyTorch GPU Diagnostics")
print("=" * 50)

print(f"PyTorch version: {torch.__version__}")
print(f"CUDA available: {torch.cuda.is_available()}")

if torch.cuda.is_available():
    print(f"CUDA version: {torch.version.cuda}")
    print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"VRAM: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB")

    device = torch.device("cuda")

    a = torch.randn(4096, 4096, device=device)
    b = torch.randn(4096, 4096, device=device)

    result = torch.matmul(a, b)
    torch.cuda.synchronize()

    print(f"Matrix test: SUCCESS")
    print(f"Result shape: {result.shape}")
    print(f"Allocated VRAM: {torch.cuda.memory_allocated() / 1024**2:.2f} MB")
else:
    print("CUDA GPU unavailable. Check NVIDIA driver and PyTorch installation.")

print("=" * 50)
