# Homework 1 — GPU Media Worker

**Production AI Agents for Generative Media · DataTalks.Club**  
Esila Nur Demirci · December 8, 2026

I generated ten vintage-style postcards inspired by Türkiye’s natural landscapes, from Cappadocia’s fairy chimneys to Lake Nemrut’s volcanic caldera. Each location had its own prompt, while all ten prompts shared a muted teal and terracotta palette, subtle paper grain, and the same illustration style.

## Results

| Metric | Result |
| --- | --- |
| Model | Sana 1.6B (`Efficient-Large-Model/Sana_1600M_1024px_diffusers`, FP16) |
| Deployment | Nebius Serverless AI Endpoint in `eu-north1` |
| GPU | One preemptible NVIDIA L40S |
| Output | 10 PNG images generated sequentially in one batch |
| Median request time | 2.660 seconds per image, including network latency |
| Endpoint startup | 138.248 seconds from provisioning to server process start |
| Model loading | 48.399 seconds from loading to readiness, including weight download |
| Console rate estimate | $0.81/hour ($0.76 compute + $0.05 storage) |
| Projected cost at 1,000 images | $0.0006405 per image, or about $0.64 total |

The notebook recorded the ten image request durations in `timings.csv`. Startup and model loading times came from the Endpoint logs.

## Cost projection

The estimate assumes one startup and model load, followed by 1,000 sequential requests at the measured median. It uses the console rate estimate and excludes idle and shutdown time.

```text
Fixed time = 138.248 + 48.399 = 186.647 seconds
Projected time = 186.647 + 1,000 × 2.660 = 2,846.647 seconds
Projected cost per image = (2,846.647 / 3,600) × $0.81 / 1,000
                         ≈ $0.0006405
```

## Reproduce the run

1. Clone the [course repository](https://github.com/DataTalksClub/production-ai-agents-for-media-generation).
2. Place `homework1.ipynb` in `01-consistent-media-generation-on-serverless-gpus/code/` so it can import the course helpers. From the repository root, run `uv sync --extra notebooks` and `uv run jupyter lab`, then open the notebook.
3. Deploy the Sana 1.6B template using a preemptible L40S with bearer token authentication. Enter the HTTPS Endpoint URL and token when prompted. [Course deployment guide](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/01-consistent-media-generation-on-serverless-gpus/02-first-generation.md)
4. Run the readiness cell, then the ten-postcard batch cell. The batch saves the PNGs and `timings.csv` in a timestamped folder under `code/homework1_outputs/`.
5. Stop the Endpoint after generation and confirm its status is `Stopped`. Keep the token and local `.env` out of version control.
