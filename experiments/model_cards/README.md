# Model Cards

Generated model cards are written inside ignored run directories:

```text
experiments/runs/<run_id>/model_cards/<model>.md
```

The tracked file in this folder documents the model-card template and review expectations. Do not commit generated cards unless a later report phase intentionally promotes a reviewed card.

Each generated card includes:

- intended use;
- not intended for;
- task;
- dataset and processed split path;
- training configuration;
- metrics;
- explainability status;
- error-analysis status;
- limitations;
- safety notes.

Model cards are created by:

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```
