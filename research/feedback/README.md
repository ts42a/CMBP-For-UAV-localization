# Delayed acceptance feedback

With a simulated 60 s delay, updating the map forecast lowered Brier loss in six of seven Chinese groups and both Swiss surveys. With one match per pair, the update left **86 fewer positions within 100 m in China and five fewer in Switzerland** than the map rule.

## Forecasting a correct acceptance

A fix succeeds if accepted within 100 m of the reference. One second before exposure, update map probability `p` to `(2p+s)/(2+n)`. Count `s` acceptances, including wrong ones, among the last `n` returns available strictly before that instant, up to 20. Forecast scoring uses every opportunity.

| Brier loss, lower is better | China, equal groups | Switzerland, equal sites |
|---|---:|---:|
| Map | 0.26169 | 0.45981 |
| Constant 0.5 | 0.25000 | 0.25000 |
| Mean source success rate | 0.27960 | 0.15932 |
| Map with recent returns | 0.13824 | 0.10532 |
| Map counting each return as a rejection | 0.36763 | 0.09795 |
| All earlier returns with a neutral starting probability | 0.13567 | 0.05879 |
| Source rate with recent returns | 0.13917 | 0.04218 |

The [Chinese replay](china.json) covers 58,995 attempts on 6,555 nonpilot photos. The [source rate](baseline.json) averages six other groups per Chinese target and all seven for Switzerland. The [geographic breakdown](geography.json) separates differences within and between groups.

In [Switzerland](swiss.json), seven successes in 1,215 attempts came from just two photos. Always predicting zero scored 0.00697. Treating all returns as rejections beat the update on 76 photos and tied on 59. In [China](control.json) the update beat that control in four groups.

## One match per pair

The map and update rules try the first position at probabilities of at least 0.5, otherwise the second. Only attempted matches supply feedback. [Chinese counts](china_decisions.csv) and Swiss `decisions` are pooled below over complete pairs in fixed streams.

| Sample | Calls per policy | Within 100 m, map → update | Wrong accepts, map → update |
|---|---:|---:|---:|
| China | 29,475 | 29,874 → 29,788 | 428 → 444 |
| Switzerland | 603 | 443 → 438 | 12 → 19 |

Weighting groups or sites equally, the update failed to improve accuracy without increasing wrong accepts per call against both map and random choice. These replays used simulated priors and archived decisions.

## Reproduction

The [Chinese protocol](CHINA-METHOD.md), [Swiss follow-up](SWISS-METHOD.md) and [Chinese addendum](CHINA-CONTROL.md) preserve three successive local locks. All cohorts were already exposed. These exploratory replays leave the original Swiss evaluation unchanged.

From the repository root, use Python 3.10+ to check digests and aggregate arithmetic, rebuild source comparisons from public counts and test policy logic with synthetic data.

```sh
python3 -B research/feedback/verify.py
python3 -B research/feedback/test_decision.py
python3 -B research/feedback/test_swiss.py
```

The optional replay needs the [study environment](../../requirements-p3.txt) and 13 restricted inputs. Set `INPUT_MAPPING` to a private JSON file mapping each `controlled` key in [inputs.json](inputs.json) to an absolute path or one relative to the mapping. Supply the Chinese capture manifest, original and fresh outcomes, P0 predictions, P1 scores, development manifest, rerun agreement receipt and six named Swiss ledgers. Keep all outside the checkout.

```sh
python3 -B -m unittest discover -s research/feedback
python3 -B research/feedback/verify.py --controlled "$INPUT_MAPPING"
```

This checks input digests and replays all released forecast and policy rows to an absolute tolerance of 1e−12. It does not run the image matcher.
