# Status: 02-gate-and-security
Closed: 2026-12-24
The gate and security points of its plan are merged.
Pull requests: 41, 42, 43, 44, danitrrga/plasma#545, danitrrga/plasma#551

## Now
Finished. No worktree or branch of this heal is left.

## Done
Merged on 2026-12-23:
- apex 41: `bin/apex` looks programs up on `PATH` only on Windows.
- apex 42: a review record may name Dependabot as the author of its own pull request (apex 34).
- plasma 545 and apex 43: the secrets scans also read merge resolutions, and stop when git fails.
- apex 44: a review record names files by their path in the repository.
- plasma 551: a project's settings files are written only inside the project.

Filed: apex 46 and 47 (`apex agent wait`: a changed output source, a worker's question), repaired since in the heal `v2/03-waiting-workers`.

## Blocked
- The guarded repositories get apex 42 when their pinned commit of the gate moves.
