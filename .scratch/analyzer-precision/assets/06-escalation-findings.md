# Escalate borderline fast-mode verdicts: findings

Ticket: [Escalate borderline fast-mode verdicts](../issues/06-fast-mode-escalation.md). Laptop clone, HEAD `205b350` (after the grid build and the hole bound), 2026-12-17.

Prototype: `tests/proto_fast_escalation.py`. It swaps in a copy of `core.decoder._decode_multi_window` with configurable window fractions (10 s windows) and runs `evaluate_track` in four modes:

| mode | windows |
|---|---|
| fast | 0.20, 0.50, 0.75 (today) |
| **E3** | fast + 0.35, 0.62, 0.90 |
| E6 | fast + 0.10, 0.30, 0.40, 0.60, 0.82, 0.90 |
| deep | whole track |

Tracks of 45 s or less never use windows; for them escalation is deep mode. Every file got every mode, so any trigger set can be scored offline: a file takes the escalated verdict if it triggers, else keeps its fast verdict (`report`).

Data:
- both tuning corpora (1,225 files, mostly 50 s excerpts, so E3 there is close to deep);
- a **random library sample**: 110 full tracks drawn with a fixed seed from the share (60 MP3, 40 FLAC, 10 M4A);
- the **early-digital set**: the 122 full FLACs in the veto range from [the hole-gate ticket](../issues/05-hole-confidence-gate.md).

Per-file data: [corpora](06-escalation-corpora.csv), [library](06-escalation-library.csv) (`corpus` = `libs` for random, `lib` for early-digital).

## Fast/deep disagreements today

- **Corpora:** only the three Django MP3 containers, plus the unscored Winston source. Every disagreement the ticket listed (Albéniz, Einaudi from256, Django fromV2 24-bit, Piaf and Winston V0) is already gone after the grid and the hole bound.
- **Random library:** 1 of 110 (Vollenweider *Morning Poem*, 320 MP3: fast Fake, deep Genuine).
- **Early-digital set:** 16 of 122, nearly all Suspicious in fast and Genuine in deep.

The Django disagreements are a 78 rpm transfer whose music stops at ~6.4 kHz. The VBR encodes add a weak ~10.1–10.4 kHz cliff (slope 21–30 dB/kHz) that only some windows show. More windows don't settle it:
- E3 moves V2 and V2 → V0 to the deep verdict, but V2 → V0 is a real Fake that goes Genuine (deep is wrong there too);
- V2 → 320 stays Genuine.

## Triggers tested (fast-mode inputs only)

| trigger | definition | corpus | holdout | library random | early-digital |
|---|---|---|---|---|---|
| limit | Cutoff (or p50 cliff) within ±0.15 kHz of a limit its branch uses | 15.2 % | 19.1 % | 17.3 % | 34.4 % |
| straddle | veto zone (lossless brickwall at 19.8–20.85 kHz), hole point estimate clean but 99 % bound not | 0.4 % | 5.1 % | 0 % | 41.0 % |
| unmeas | veto zone, no bound (< 4 blocks) or coverage < 0.1 | 0.7 % | 1.2 % | 0 % | 45.9 % |
| covedge | veto zone, coverage 0.10–0.15 | 0 % | 1.0 % | 0 % | 16.4 % |
| grid | lossless, fast grid z 2.5–7.5 | 0.7 % | 0.6 % | 0 % | 0.8 % |
| lowcliff | lossy > 96 kbps, Cutoff ≤ 12.15 kHz | 0.4 % | 0.8 % | 0.9 % | 0 % |
| weakcliff | brickwall with slope < 30 dB/kHz | 1.1 % | 6.0 % | 9.1 % | 39.3 % |

## Results with E3

22 disagreements in all (4 corpora, 18 library).

| trigger set | fired (corpus / holdout / random / early) | disagreements → deep | `corpus/` ok | holdout ok | random-library median / p95 s |
|---|---|---|---|---|---|
| none (today) | 0 / 0 / 0 / 0 | – | 250 | 839 | 0.36 / 0.78 |
| ticket's three (limit, straddle, unmeas) | 43 / 222 / 19 / 89 | 13 | 250 | 839 | 0.46 / 1.81 |
| **veto zone (straddle, unmeas)** | 2 / 52 / 0 / 64 | 12 | 250 | 839 | **0.36 / 0.78** |
| veto zone + covedge | 2 / 58 / 0 / 78 | 13 | 250 | 839 | 0.36 / 0.78 |
| veto zone + covedge + weakcliff | 5 / 100 / 10 / 91 | 16 | 250 | 839 (−1 +1) | 0.39 / 1.39 |
| escalate everything | all | 16 | 250 | 839 (−1 +1) | 1.08 / 2.18 |

- **limit is pure cost.** It fires on 17 % of random library tracks and changes none of their verdicts. Every disagreement it fixes, straddle or unmeas also catches.
- **The veto zone only upgrades Suspicious → Genuine,** which the map's strictness rule allows:
  - holdout: 1 (the unscored Winston source);
  - early-digital: 11 (Bill Douglas, Fauré, Winston ×2, Garbarek ×3, Les Luthiers, Stolzman ×2, Gymnopédie).

  It never ends more lenient than deep. Early-digital Suspicious counts: fast 64, fast + E3 53, deep 54. Still Suspicious after E3 but Genuine in deep: Winston *Sea* (E6 fixes it) and Joan Baez (coverage 0.04).
- **covedge** adds one downgrade toward deep (Villancicos, Genuine → Suspicious) and fires on 14 more early-digital tracks. The two Clemencic tracks it also targets stay Genuine with E3. Those three sit at coverage 0.10–0.11 in fast, right on the veto's floor, so their verdict is fragile by construction.
- **weakcliff and lowcliff flip Fake → Genuine:**
  - Django V2 → V0, a real Fake, loses its ok;
  - Vollenweider is unverified.

  No Fake → Genuine flip is proven right on either tuning corpus, so the strictness rule rules them out.
- **grid** changes nothing. Its targets (Ferrier from256) are excerpts whose fast and deep grid z already agree on the verdict.
- **E6 is never better than E3 overall.** In every trigger set it fixes as many disagreements or fewer (veto zone: 10 vs 12). It fixes different ones (Winston *Sea*, Clemencic 06) but misses others (Garbarek *Folk Song* and *Equilibrista*, Stolzman), and it costs more and escalating everything with E6 loses Torrent fromaac128 (Fake → Genuine).

### Disagreements no trigger reaches

- **Garbarek *Cego Aderaldo*:** fast Genuine, deep Fake, only because deep's slope reads 60.6, just past the veto's slope < 60 gate (fast 44.5; holes, grid and edge all clean). This is the slope-gate question already in the map's fog, not an escalation case.
- **Clemencic ×2 and Villancicos:** coverage on the floor (see covedge).
- **Vollenweider:** 18 dB/kHz "cliff", the detector's minimum.
- **Django ×3.**

### Albéniz in reverse

The handoff's original example, `mp3_320nohdr_piano_albeniz.mp3`, is now Genuine in both fast and deep. Both E3 and E6 make it Fake ("Upscaled from ~128k"). No proposed trigger fires on it, but it shows that extra windows on an MP3 container can create disagreements as well as remove them.

## Runtime

Laptop, single process, nothing else running, best of 2, on 15 triggered early-digital FLACs:

| | median |
|---|---|
| fast | 0.35 s |
| E3 run from scratch | 0.63 s |
| decoding the 3 extra windows alone | 0.04 s |

So a triggered track pays about +0.6 s if escalation re-runs `evaluate_track` on 6 windows. Almost all of that is re-analysing 60 s instead of 30 s, not decoding.
- **Random library:** the veto-zone trigger fires on 0 of 110 tracks, so median and p95 don't move.
- **Collections of early-digital masters:** about half the tracks trigger, so there the median rises by roughly 0.3 s. That's at the edge of the +0.3 s budget for that kind of collection only.
