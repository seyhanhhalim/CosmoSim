# Sum and Max beam rankings for Haiti

This note follows *ANSR Lab 11_19*, slides 2–6. The experiment asks whether
ranking feasible beams by total interference or by the worst existing
receiver produces a better final allocation.

## Shared allocation and RF feasibility

The run uses the Haiti snapshot at `t=0`, with 136 cells, 1,000 terminals per
cell, and eight requested channels per cell. An assignment `a = (g, s, c, r)`
maps a ground cell `g` to a visible satellite `s`, channel `c = 0…7`, and
reuse slot `r = 0…3`. Evaluate INR at each representative cell-center receiver.

For the current request, evaluate all candidate beams against the same
active allocation. Sum incoming interference power from existing co-channel
transmitters at the proposed receiver. In the opposite direction, add the
candidate's contribution at each existing co-channel receiver to that
receiver's current total. Use linear power for both sums. With a shared noise
power `N`, the −12 dB INR cap gives `I_max = N × 10^(−12/10)`. Reject a
candidate when the proposed receiver or any existing receiver exceeds its cap.

Let `x = I_new(a) / I_max` and `y[j] = (I_j + ΔI_a,j) / I_max`, where `j`
ranges over existing co-channel receivers.

### Max proposal

Minimize `x + max(y, default=0)`. The incoming term protects the proposed
receiver, while the second term favors candidates that leave the most headroom
at the worst-positioned existing receiver.

### Sum proposal

Minimize `x + sum(y)`. The incoming term is identical to Max. The second term
favors candidates with less combined interference burden across existing
receivers. An empty peer group contributes zero to either score.

### First-feasible baseline

Take the first beam that passes the same resource, co-channel, and RF checks.
Use the same cell traversal and candidate ordering rules for all policies.
For equal scores, keep the first feasible candidate in that order.

## Draft PR comment with pseudocode

> Compare first-feasible, Max, and Sum on identical Haiti inputs. Keep the
> active allocation fixed while scoring a request. Reserve a resource and
> update the interference cache only after choosing the winner.
>
> ```text
> for each unfilled cell/channel request in shared traversal order:
>     best = none
>     for a in shared candidate order:
>         skip a unless visible, available, and allowed by co-channel rules
>         peers = active co-channel assignments
>         incoming = sum(power(j -> a) for j in peers)
>         after[j] = cached[j] + power(a -> j) for j in peers
>         skip a if incoming > I_max or any after[j] > I_max
>         x = incoming / I_max
>         y = [after[j] / I_max for j in peers]
>         if first-feasible: select a and break
>         score = x + max(y, default=0) for Max, x + sum(y) for Sum
>         keep a and its updates if its score strictly improves the best
>     if selected: reserve the beam, cache incoming and after, and commit
> ```

## Presentation results

Slide 5 places two candidates for cell `854c886bfffffff`, channel 0, against
the same three existing receivers. The rerun script verifies that the published
budget fractions rank satellite 5560 first under Max and 4318 first under Sum.
The printed fractions are rounded.

| Quantity | Satellite 5560 | Satellite 4318 |
| --- | ---: | ---: |
| Incoming fraction | 0.001972142 | 0.001972142 |
| Receiver 1 afterward | 0.162519510 | 0.162541201 |
| Receiver 2 afterward | 0.185525107 | 0.185408362 |
| Receiver 3 afterward | 0.186084569 | 0.186111348 |
| Max score in deck | **0.188056711** | 0.188083489 |
| Sum score in deck | 0.536101328 | **0.536033052** |

Slide 6 reports these allocation results for the original RF model.

| Metric | Max | Sum | Sum − Max |
| --- | ---: | ---: | ---: |
| Accepted assignments | 292 | 294 | +2 |
| Served cells | 46 | 42 | −4 |
| Nominal admitted demand (Gbps) | 373.76 | 376.32 | +2.56 |
| Final modeled INR violations | 0 | 0 | 0 |
| Candidate evaluations | 217,844 | 215,599 | −2,245 |
| Allocator time, single run (s) | 11.16 | 11.03 | −0.13 |

The deck provides Max and Sum totals. A matched first-feasible result for the
deck's RF model requires its power inputs. The older workspace Haiti routing
baselines use population and clustered dummy demand, so their offered demand
differs from the saturated experiment in the deck.

## Matched Haiti rerun

The Starlink five-shell Haiti snapshot supplies visibility. The constellation
TLEs supply satellite positions at the snapshot epoch. The rerun uses the same
directional Gaussian beam model for all three policies. At off-axis angle
`θ` and receiver slant range `R`, a transmitter contributes linear INR
`10^(−12/10) × 0.2 × (550 km / R)^2 × exp(−(θ / atan(30/550))^2)`.
The beam points at its intended cell center. Reuse slots have identical
RF contributions in this model. The gain and range parameters are assumptions
for the rerun. The presentation gives example powers and the cap, and exact
reproduction of its full results requires the original power model.

The rerun traverses cells by decreasing Haiti population, requests channels
in ascending order, and retries unfilled requests once. It fixes the initial
coordinated satellite order for each cell and scans reuse slots in ascending
order for all three policies. Each policy independently audits final INR from
its committed assignments.

Accepted assignments count committed mappings. A served cell receives at least
one assignment. Nominal admitted demand is assignments × 1.28 Gbps under
saturated demand, before routing. Candidate evaluations count eligible resource
slots reaching the RF stage, including rejected candidates. The rerun shares
the power calculation across equivalent reuse slots. Allocator time excludes
snapshot loading, model preparation, and final audit.

Use the saved Haiti graph if available. To generate the snapshot from a clean
checkout with the repository dependencies installed, run the first command
below. Graph generation can take several minutes. The second command reads the
locally generated graph.

```bash
python graph_generation/generate_graphs.py -c starlink_5shells \
  -g ground_stations_starlink -n haiti --duration 1 \
  --graphs-dir data/beam_research/graphs

python scripts/compare_haiti_sum_max.py \
  data/beam_research/graphs/starlink_5shells/haiti/graph_0.txt
```

Snapshot SHA-256
`da580d661177e4e82f8f7189fbb858c3819c201532a2a9b3da26b5410e396c3a`.

| Metric | First-feasible | Max | Δ vs. baseline | Sum | Δ vs. baseline |
| --- | ---: | ---: | ---: | ---: | ---: |
| Accepted assignments | 472 | 488 | +16 | 568 | +96 |
| Served cells | 59 | 61 | +2 | 71 | +12 |
| Nominal admitted demand (Gbps) | 604.16 | 624.64 | +20.48 | 727.04 | +122.88 |
| Final modeled INR violations | 0 | 0 | 0 | 0 | 0 |
| Candidate evaluations | 118,368 | 172,056 | +53,688 | 157,584 | +39,216 |
| Allocator time, single run (s) | 0.148 | 0.207 | +0.059 | 0.211 | +0.063 |
| Worst final budget fraction | 0.999999 | 0.999620 | −0.000379 | 0.999998 | −0.000001 |

With this model, both scores improved admissions and coverage over
first-feasible. Sum admitted 80 more assignments and served 10 more cells
than Max, with 14,472 fewer candidate evaluations. In the presentation's
original run, Sum gained two assignments and served four fewer cells than
Max. The coverage trade-off depends on the scenario and power model.

## Review during the week of December 7, 2026

- Confirm the original RF model inputs and exact request order used for the
  presentation. Run first-feasible, Max, and Sum with those original inputs.
- Review the trade-off between accepted assignments and served cells and
  compare the modeled INR audits.
