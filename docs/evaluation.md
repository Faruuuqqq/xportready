# Evaluation protocol and initial results

The first controlled comparison (7 curated summaries, 31 author-labeled questions, K=3) completed at [Actions run 48951704630](https://github.com/Faruuuqqq/xportready/actions/runs/48951704630). CPU GitHub runner, actual learned multilingual embedding and cross-encoder weights.

| Retrieval | Recall@3 | Precision@3 | MRR | nDCG@3 | Negative retrieval abstention | p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Lexical | 1.000 | .352 | 1.000 | 1.000 | .538 | 1.63 |
| Semantic | .778 | .278 | .750 | .757 | .846 | 32.21 |
| Hybrid | 1.000 | .352 | .972 | .979 | .538 | 33.34 |
| Hybrid + rerank | 1.000 | .352 | .972 | .979 | .538 | 200.32 |

Corpus hash: dcaeee1fdbf992909e884b872c894f604a54dd9ded887b820229570ad6c61402
Dataset hash: 01ac6603df9486c9d8ee632e55fbb05f914121c92d8a4fb9db4f6579d2c86ec3

The learned modes did not outperform lexical on ranking for this small corpus. Semantic retrieval abstained more often at the expense of recall. Keep lexical as default until a representative independent evaluation supports a change.

After expanding to 11 summaries, the old 31 cases retained lexical recall 1.0 but negative retrieval abstention dropped to .462 ([Actions run 48951970922](https://github.com/Faruuuqqq/xportready/actions/runs/48951970922)). Corpus changed, so do not attribute the difference to a model change.

## Version 2 protocol

- 39 cases, including eight additional questions for new source coverage and unsupported requests.
- Keep the old case file unchanged for longitudinal inspection.
- Report retrieval relevance separately from advisor decision mode (offline policy).
- Run real learned modes with a fresh pgvector index; fail on fallback.
- Store corpus and dataset hashes and machine-specific latency.
- Never treat correct source retrieval, citation syntax, or non-abstention as factual correctness.
- Author-labeled cases and rules were developed together. Independent held-out questions, expert review, and claim-level faithfulness remain outstanding.

Commands:
```sh
python -m evaluation.quality --dataset evaluation/quality_cases_v2.json --mode lexical
python -m evaluation.advisor_policy
```
The second command uses temporary SQLite and disables external calls. Do not report its answerable non-abstention as answer accuracy.

## V2 measured results

[Learned evaluation run 48952243253](https://github.com/Faruuuqqq/xportready/actions/runs/48952243253), 11 sources and 39 cases, same corpus/dataset for all four methods.

| Mode | Recall@3 | Precision@3 | MRR | nDCG@3 | Negative retrieval abstention | p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Lexical | 1.000 | .348 | 1.000 | 1.000 | .353 | 1.01 |
| Semantic | .818 | .288 | .795 | .801 | .824 | 22.56 |
| Hybrid | 1.000 | .348 | .977 | .983 | .353 | 34.02 |
| Hybrid + rerank | 1.000 | .348 | .977 | .983 | .353 | 125.06 |

[Offline advisor policy run 48952243256](https://github.com/Faruuuqqq/xportready/actions/runs/48952243256): 22/22 answerable non-abstentions, 14/17 negative abstentions. The related-source retrieval alone abstained on 6/17 negatives. These are distinct measurements; no claim-level factuality or independent validation is implied.

## Additional frozen challenge set

`quality_cases_holdout.json` contains 20 new cases (12 answerable, 8 without sufficient evidence). It was authored after the current coverage policy was fixed and is not used to adjust retrieval scores, thresholds or policy rules in the same change. It includes paraphrases, conditional rules, multi-source requests, unsupported regulatory details, temporal and filter-conflict cases. Both lexical retrieval and offline advisor decision are evaluated separately in CI. This is a developer-authored challenge set, not an independent blind evaluation or expert legal validation. Do not tune against it and continue calling it held-out; freeze it or version a new test set if tuning occurs. No live generation or claim-level entailment is measured.

Challenge set results ([CI 48954669226](https://github.com/Faruuuqqq/xportready/actions/runs/48954669226)): lexical Recall@3 1.0, precision@3 .3611, MRR .9167, nDCG .9385; 12/12 answerable non-abstentions, 3/8 negative abstentions (37.5%) for both retrieval and advisor mode. The older development set's advisor abstention was 14/17 (82.35%). This reveals poor generalization to unseen unsupported details. Do not present the development-set score as general answer reliability. The policy remains frozen for this comparison.
