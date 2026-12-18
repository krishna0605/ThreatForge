# Research

ThreatForge is also a research project. It asks how a machine learning model can explain its decisions well enough that an analyst can use them.

The main topic is unusual network traffic. Malware and data hidden in pictures are smaller side topics. The experiments are separate from the live scanner, which uses its own models from [`hf-ml-service`](hf-ml-service).

## Questions

1. How well do the models recognize network attacks, malware and hidden data in public data sets?
2. How much better are they than simple baselines and fixed rules?
3. Do SHAP, LIME and feature importance make a decision easier to understand?
4. Which cases lead to false alarms and missed threats?
5. Can the raw result become a report with evidence, a confidence and a next step?

## How it works

```mermaid
flowchart LR
    A["Public data sets"] --> B["Clean and split"]
    B --> C["Train baselines<br>and better models"]
    C --> D["Measure"]
    D --> E["Explain decisions"]
    D --> F["Study mistakes"]
    E --> G["Research pages<br>and reports"]
    F --> G
```

| Step | Where |
|---|---|
| Describe the data sets | [`datasets`](datasets) and [DATASETS.md](DATASETS.md) |
| Clean and split them | [`ml-service/data`](ml-service/data) |
| Train, measure, explain and analyze | [`ml-service/experiments`](ml-service/experiments), settings in [`experiments/configs`](experiments/configs) |
| Load the summaries into the database | `flask index-research-artifacts` in [`backend`](backend) |
| Show them on the website | Research pages, see [docs/research_mode.md](docs/research_mode.md) |

## Read on

- [Results](RESULTS.md)
- [Run the experiments yourself](REPRODUCIBILITY.md)
- [Limitations](LIMITATIONS.md)
- [Ethics and safety](ETHICS_AND_SAFETY.md)
- Details on [baselines](research/baselines/network/README.md), [better models](research/improved_models/README.md), [explanations](research/explainability/README.md) and [mistakes](research/error_analysis/README.md)
