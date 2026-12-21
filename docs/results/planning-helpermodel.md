# Helpers on a cheaper model (planreport, files mode, recommended preset)

420 episodes, simulated model, 85s. W/L per seed against the same lead with helpers on its own model. "Priced" counts helper tokens at 0.33 of the one sim price when the helpers run on a weaker profile; same-model helpers and the lead pay full price.

| arm | seeds | success | 95% CI | W/L | p | cost $ (one price) | cost $ priced | $/solved priced | helper share | fallback |
|---|---|---|---|---|---|---|---|---|---|---|
| mid, reads itself | tuning | 30/30 | 89%–100% | – | – | 0.260 | 0.260 | 0.260 | 0% | 0% |
| mid, reads itself | held-out | 29/30 | 83%–99% | – | – | 0.259 | 0.259 | 0.267 | 0% | 0% |
| mid, mid helpers | tuning | 30/30 | 89%–100% | – | – | 0.505 | 0.505 | 0.505 | 47% | 7% |
| mid, mid helpers | held-out | 30/30 | 89%–100% | – | – | 0.505 | 0.505 | 0.505 | 47% | 7% |
| mid, weak helpers | tuning | 28/30 | 79%–98% | 0/2 | 0.500 | 0.590 | 0.409 | 0.438 | 46% | 57% |
| mid, weak helpers | held-out | 26/30 | 70%–95% | 0/4 | 0.125 | 0.577 | 0.399 | 0.461 | 46% | 63% |
| strong, reads itself | tuning | 29/30 | 83%–99% | – | – | 0.242 | 0.242 | 0.250 | 0% | 0% |
| strong, reads itself | held-out | 30/30 | 89%–100% | – | – | 0.240 | 0.240 | 0.240 | 0% | 0% |
| strong, strong helpers | tuning | 30/30 | 89%–100% | – | – | 0.487 | 0.487 | 0.487 | 47% | 0% |
| strong, strong helpers | held-out | 30/30 | 89%–100% | – | – | 0.486 | 0.486 | 0.486 | 47% | 0% |
| strong, mid helpers | tuning | 30/30 | 89%–100% | 0/0 | 1.000 | 0.503 | 0.347 | 0.347 | 47% | 10% |
| strong, mid helpers | held-out | 29/30 | 83%–99% | 0/1 | 1.000 | 0.505 | 0.348 | 0.360 | 47% | 7% |
| strong, weak helpers | tuning | 28/30 | 79%–98% | 0/2 | 0.500 | 0.588 | 0.407 | 0.436 | 46% | 57% |
| strong, weak helpers | held-out | 28/30 | 79%–98% | 0/2 | 0.500 | 0.576 | 0.398 | 0.426 | 46% | 63% |
