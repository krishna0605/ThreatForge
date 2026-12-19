# Explanation Quality Checks

Every run records lightweight quality checks for generated explanations. These checks are not a human-subject evaluation, but they help prevent empty or unsafe explanation artifacts from being treated as research evidence.

## Metrics

- `coverage`: percentage of selected samples that produced valid explanations.
- `top_k_consistency`: overlap between top features across explained samples.
- `readability_pass`: whether analyst summaries are concise and avoid unsafe claims.
- `limitation_present`: whether every explanation includes at least one limitation.
- `method_used`: explanation method selected for each model.

## Unsafe Claims

Analyst summaries must avoid wording that treats a prediction as certain, complete, operationally final, or suitable for production security decisions. Summaries should use cautious terms such as "marked suspicious," "increased risk," and "decision-support evidence."

## Review Policy

Before copying any explanation into `RESULTS.md` or the final report, verify:

- the explanation came from a real processed dataset run;
- the run config, seed, dataset, and model are documented;
- the explanation includes limitations;
- the explanation is presented as decision-support evidence, not ground truth.
