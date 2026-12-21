# One-variable twins, seeds 100-129

Success on each family and its twin (evals/twins.py), and the twin's drop paired by seed and profile (cluster-bootstrap 95% CI). 90 runs a cell, 3 profiles pooled.

| twin | config | original | twin | drop (pts) |
|---|---|---|---|---|
| longread@moved | recommended | 99% | 99% | +0 [-3, +3] |
| longread@moved | recommended-missing_path_hints | 99% | 0% | -99 [-100, -97] |
| longread@moved | recommended-tool_search | 99% | 99% | +0 [-3, +3] |
| longread@moved | recommended-tool_name_resolution | 99% | 99% | +0 [-3, +3] |
| needle@moved | recommended | 99% | 0% | -99 [-100, -97] |
| needle@moved | recommended-missing_path_hints | 99% | 0% | -99 [-100, -97] |
| needle@moved | recommended-tool_search | 99% | 0% | -99 [-100, -97] |
| needle@moved | recommended-tool_name_resolution | 99% | 0% | -99 [-100, -97] |
| catalog@renamed | recommended | 100% | 100% | +0 [+0, +0] |
| catalog@renamed | recommended-missing_path_hints | 100% | 100% | +0 [+0, +0] |
| catalog@renamed | recommended-tool_search | 68% | 68% | +0 [+0, +0] |
| catalog@renamed | recommended-tool_name_resolution | 100% | 100% | +0 [+0, +0] |
