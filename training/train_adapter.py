"""Train and evaluate a small assistant-only LoRA on a local Qwen checkpoint."""
import argparse
import json
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

HERE = Path(__file__).resolve().parent


def examples(tokenizer, split):
    for line in (HERE / f"{split}.jsonl").read_text().splitlines():
        row = json.loads(line)
        messages = row["messages"]
        prefix = tokenizer.apply_chat_template(messages[:-1], add_generation_prompt=True)
        ids = tokenizer.apply_chat_template(messages)
        if ids[:len(prefix)] != prefix:
            raise ValueError("The base model's chat template changed the assistant boundary.")
        inputs = torch.tensor([ids])
        labels = inputs.clone()
        labels[:, :len(prefix)] = -100
        yield row["task"], {"input_ids": inputs, "labels": labels}


@torch.no_grad()
def evaluate(model, validation):
    model.eval()
    return {task: round(model(**batch).loss.item(), 4) for task, batch in validation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(42)
    torch.set_num_threads(2)
    tokenizer = AutoTokenizer.from_pretrained(args.base, local_files_only=True)
    base = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16,
                                                local_files_only=True, low_cpu_mem_usage=True)
    base.config.use_cache = False
    config = LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16, target_modules=["q_proj", "v_proj"],
                        layers_to_transform=[base.config.num_hidden_layers - 1])
    model = get_peft_model(base, config)
    train = list(examples(tokenizer, "train"))
    held_out = list(examples(tokenizer, "held_out"))
    before = evaluate(model, held_out)
    print("Held-out answer loss before training", before, flush=True)
    model.train()
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=0.001)
    for task, batch in train:
        optimizer.zero_grad()
        loss = model(**batch).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        print(task, round(loss.item(), 4), flush=True)
    after = evaluate(model, held_out)
    model.save_pretrained(args.output)
    report = {"training_examples": len(train), "before": before, "after": after}
    (args.output / "evaluation.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
