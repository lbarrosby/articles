#!/bin/bash
# Full matrix: 3 models x 10 scenarios x 3 conditions x 5 seeds, one model at a time.
set -u
cd ~/k8sllm
export KUBECONFIG=~/k8sllm/kc/admin.yaml
for m in ${MODELS:-qwen3-4b qwen25coder-3b llama32-3b}; do
  [ -f STOP ] && break
  python3 harness.py run --model "$m" --gguf ~/llm/modelos/$m.gguf
done
echo ALL_DONE >> ~/k8sllm/harness.log
