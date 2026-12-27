

import sys
print("当前解释器:", sys.executable, flush=True)

print("123") 
print("start", flush=True)
import torch
print("torch imported", flush=True)

print("CUDA可用:", torch.cuda.is_available(), flush=True)
print("cuDNN版本:", torch.backends.cudnn.version() if torch.cuda.is_available() else "不可用", flush=True)
print("CUDA设备数量:", torch.cuda.device_count(), flush=True)
print("end", flush=True)