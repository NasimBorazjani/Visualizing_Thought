This repository is associated with the paper [VISUALIZING THOUGHT: CONCEPTUAL DIAGRAMS ENABLE ROBUST PLANNING IN LMMs](https://arxiv.org/pdf/2503.11790). Visualizing Thought introduces a framework that enables large multimodal models to reason through self-generated conceptual diagrams — abstract visuals composed of simple shapes that capture entity interactions. By generating multiple parallel multimodal chains of thought (diagram + text for each state) within a graph-based search enhanced with beam search, it significantly improves performance on challenging PDDL planning domains.

## Setup

1. Install dependencies:
```bash
pip install openai numpy
pip install validate  # For plan validation
```

2. Set OpenAI API key:
```bash
export OPENAI_API_KEY="your-api-key-here"
```

## Usage

Run the script with:
```bash
python visual_thinking.py <domain_name> <start_instance> <end_instance> <setup_domain> [--optional_args]
```

Example:
```bash
python visual_thinking.py blocksworld 1 5 false --beam_width=5
```

This will:
- Process blocksworld domain
- Run instances 1-5
- Use a beam width of 5 for the search

## DeepInfra Models
We ran generalization tests against models hosted by [DeepInfra](https://deepinfra.com), which exposes an OpenAI-compatible API. To reproduce these runs:

1. Install the OpenAI SDK (already required by the project):
   ```bash
   pip install openai
   ```
2. Export your DeepInfra token and base URL:
   ```bash
   export OPENAI_API_KEY="$DEEPINFRA_TOKEN"
   export OPENAI_BASE_URL="https://api.deepinfra.com/v1/openai"
   ```
3. Choose the DeepInfra model you want to evaluate (e.g., `meta-llama/Meta-Llama-3-8B-Instruct`), then either
   - set `VT_MODEL` to that value, or
   - pass `--model=<model-name>` on the CLI command you are running.

The new model setting will propagate through `visual_thinking.py`, the search worker, and all one-shot helper scripts without additional changes.

## Model Selection
- Every CLI entry point (`visual_thinking.py`, `search.py`, `one_shot_*`) accepts `--model=<name>`.
- If the flag is omitted, the code falls back to `VT_MODEL` (defaults to `gpt-4o`).
- `visual_thinking.py` will pass the chosen model to all helper scripts and also export `VT_MODEL` for subprocesses.

Example overriding the model at the top level:
```bash
VT_MODEL=meta-llama/Meta-Llama-3-8B-Instruct \
python visual_thinking.py blocksworld 1 5 true --model=meta-llama/Meta-Llama-3-8B-Instruct
```


## Structure
Each domain needs:
- A folder with domain name
- A domain.pddl file
- A PDDL_tranlation.py module
- An instances folder with problem files
