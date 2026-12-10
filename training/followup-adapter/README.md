---
base_model: Qwen/Qwen2.5-Coder-1.5B-Instruct
library_name: peft
---

# Loki follow-up adapter

This PEFT LoRA was trained from Qwen/Qwen2.5-Coder-1.5B-Instruct revision `2e1fd397ee46e1388853d2af2c993145b0f1098a` with the project's CPU training script. The nine original conversations in [the training set](../train.jsonl) include five conversational follow-ups. The adapter updates the last decoder block's query and value projections.

[Evaluation results](evaluation.json) give the reference-answer token loss on one held-out example per task. Lower values mean the model assigned more probability to the reference answer. The sample is too small to establish broad improvement.

Load these weights with PEFT against the matching base checkpoint. The deployed Loki pilot uses its own Ollama Modelfile.
