# Loki local-model pilot

This CPU experiment trains the last decoder block's query and value LoRA adapters on original conversations. The first pilot used six examples, two each for code explanation, conversational follow-ups, and single-file web apps. The current training set adds three follow-ups about changing one constraint while preserving the others. Only the final assistant answer contributes to the training loss. The three separate examples in held_out.jsonl measure how much probability the model assigns to the reference answer tokens before and after the optimizer steps. Each task has one validation example, so also test generated answers and app behavior.

The base checkpoint is Qwen/Qwen2.5-Coder-1.5B-Instruct at revision 2e1fd397ee46e1388853d2af2c993145b0f1098a. In a separate Python 3.12 environment, install the CPU build of torch 2.6.0, transformers 4.52.4 and peft 0.15.2. Supply the downloaded checkpoint directory and a new output directory:

```bash
python training/train_adapter.py /path/to/qwen-checkpoint /path/to/new-adapter
```

The script writes adapter weights, configuration and held-out losses. Generated-answer checks use additional prompts. For a code explanation, request both the reason and a different worked example. For a follow-up, change one scheduling constraint and check that the earlier constraints still apply. For a build, request a counter with Add one and Reset buttons. Verify the count goes from zero to one to two to zero when the buttons are activated with Enter.

With the Loki backend running, collect the same prompts again using `python training/check_responses.py /tmp/loki-review-1`. The output directory includes two Chat responses and the runnable HTML. For the scheduling follow-up, the revised answer should allow ten minutes of binary search and five minutes of walking. Review correctness, whether each instruction was followed, and the recorded response time. The optional `--provider gemini` sends these fixed synthetic prompts to the configured Gemini API.
