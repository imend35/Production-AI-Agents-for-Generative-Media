# Little Explorers of Türkiye

Can a replacement GPU worker finish an interrupted batch without redrawing saved pictures? In this run it drew all 20 missing orders and repeated zero of the five saved orders.

[DataTalksClub Homework 3](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/blob/main/cohorts/2026/homework/03-batch-media-generation-at-scale/homework.md) · Esila Nur Demirci · 18 December 2026

## Results

| Metric | Observed |
| --- | ---: |
| Orders prepared | 200 |
| Distinct readable PNGs | 50 |
| Elapsed minutes including waits | 49.3672 |
| Peak concurrent Spot jobs | 1 |
| Estimated GPU and review cost, USD | 0.9071127 |
| Redraws on recovery | 0 |
| Reviewed / accepted | 1 / 0 |

## What happened

The first worker finished all 25 orders before cancellation took effect. I retained these outputs and their cost. For the second group I used the course pause worker to wait after five images, then cancelled the job. The replacement received only the missing IDs. Its illustration timings show k31–k50. None overlap the saved k26–k30. The five SHA-256 fingerprints matched after recovery.

Gemma 3 27B rejected the initial request format. I combined the instructions and image into one user message and retried the review through the course review_picture helper. The verdict was RETRY for k26. The illustration showed a rider on a full-size horse instead of miniature toys. The judge also flagged a possible watermark and uncertainty about age. With one review and zero passes, the preselected 80% minimum stopped production at 50 of 200. The remaining 49 saved images were unreviewed. One sample cannot establish batch quality.

## Cost and constraints

One preemptible H100 in eu-north1 at an assumed $2.37 per GPU hour. All three attempt windows contribute to the estimate. The judge used 420 input and 110 output tokens at $0.10 and $0.30 per million respectively. Storage, discounts and any variation in Spot price are excluded. Budget target $10, deadline 120 minutes.

## Inspect the results offline

Read summary.json and recovery.json, then run `python verify.py` from this folder. The verification uses exported order IDs and fingerprints. The private source archive holds the original PNGs and full job receipts. samples/ contains three representative images including the rejected example.

## Reproduce the workflow

Use the [course setup](https://github.com/DataTalksClub/production-ai-agents-for-media-generation/tree/main/03-batch-media-generation-at-scale) with Python 3.13. Copy the files in workflow/ into the course Module 3 code directory. Configure your own Nebius credentials, bucket and Token Factory key locally. Run `python test_factory.py` for an offline simulation. The notebook starts with LIVE disabled. Review current prices and limits before submitting any paid job.

The notebook is the original starter. The two additional scripts record the recovery paths used in this run. Use continue_hw3 only after a complete first group and a no-partial-checkpoint stop. Use finish only for the specific failed judge state after three attempts. Do not execute all three sequentially on a fresh run.

## Next experiment

Test explicit miniature scale cues and a larger, preregistered review sample in a separate run.
