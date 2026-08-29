#!/bin/bash
set -e

echo "=== Step 1: Add NVIDIA CUDA repository ==="
cd /tmp
wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2604/x86_64/cuda-keyring_1.1-1_all.deb
sudo dpkg -i cuda-keyring_1.1-1_all.deb
sudo apt update

echo "=== Step 2: Check available CUDA 12.x packages ==="
apt list 2>/dev/null | grep "cuda-toolkit-12" || echo "No cuda-toolkit-12 found, checking nvidia-cuda-toolkit..."
apt list 2>/dev/null | grep "nvidia-cuda-toolkit"

echo "=== Step 3: Install CUDA toolkit ==="
# Try cuda-toolkit-12-8 first, fallback to nvidia-cuda-toolkit
sudo apt install -y cuda-toolkit-12-8 2>/dev/null || sudo apt install -y nvidia-cuda-toolkit

echo "=== Step 4: Setup PATH ==="
if [ -d /usr/local/cuda-12.8 ]; then
    echo 'export PATH=/usr/local/cuda-12.8/bin:$PATH' >> ~/.bashrc
    echo 'export LD_LIBRARY_PATH=/usr/local/cuda-12.8/lib64:$LD_LIBRARY_PATH' >> ~/.bashrc
    export PATH=/usr/local/cuda-12.8/bin:$PATH
    export LD_LIBRARY_PATH=/usr/local/cuda-12.8/lib64:$LD_LIBRARY_PATH
elif [ -d /usr/local/cuda ]; then
    echo 'export PATH=/usr/local/cuda/bin:$PATH' >> ~/.bashrc
    echo 'export LD_LIBRARY_PATH=/usr/local/cuda/lib64:$LD_LIBRARY_PATH' >> ~/.bashrc
    export PATH=/usr/local/cuda/bin:$PATH
    export LD_LIBRARY_PATH=/usr/local/cuda/lib64:$LD_LIBRARY_PATH
fi

echo "=== Step 5: Verify nvcc ==="
nvcc --version || echo "nvcc not found in PATH"
which nvcc || find / -name nvcc -type f 2>/dev/null | head -5

echo "=== DONE ==="
