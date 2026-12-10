# Verification timeline

Build an offline timeline from explicitly selected saved project overviews. Each
point may also select a release manifest and a readiness receipt. The repeated
`--point` order defines the displayed order; the command does not infer dates or
sort by file timestamps.

Run this from the project checkout or pass `--root`:

```sh
kicad-team verification-timeline --project <id> \
  --point engineering=build/review-overview/<engineering>/overview.json \
  --release engineering=releases/engineering.json \
  --readiness engineering=build/release-readiness-view/<engineering>/readiness.json \
  --point candidate=build/review-overview/<candidate>/overview.json \
  --release candidate=releases/candidate.json \
  --readiness candidate=build/release-readiness-view/<candidate>/readiness.json
```

Select at least two points, up to 32. Every `LABEL` must be unique. Each
overview, release manifest, and readiness receipt is selected by path; the
command never chooses a latest artifact. It writes an ignored
`build/verification-timeline/<project>-<run>/` with an offline `index.html` and
typed `timeline.json`. `--format json` prints the typed report. MCP
`export_verification_timeline` calls the same service and takes an ordered
`points` array with `label`, `overview`, and optional `release` and `readiness`
paths, plus a fresh `view_id`.

The view shows each point's recorded source identity, evidence integrity,
verification stage outcomes, release-manifest status, artifact hashes, and
readiness result. Transitions compare adjacent points for changed source bytes,
evidence, native checks, stages, findings, declared release artifacts, and
readiness issue codes. Missing findings evidence leaves that comparison
unavailable; a missing or stale stage receipt never becomes `NOT_RUN` or
`PASS`.

Source ancestry is shown only when the saved native checks bind each overview to
a commit and Git can evaluate whether the earlier point's commit is an ancestor
of the next point's commit in the selected checkout. If either commit is
unavailable or cannot be evaluated, ancestry is `UNKNOWN`. A reported
`NOT_ANCESTOR` means Git did not prove that direction; it does not determine
which point is newer. The point order remains the caller's explicit order.

Release status is authored source data. Readiness is a saved computed check.
This timeline reruns no engineering check and performs no packaging, approval,
electrical judgment, or manufacturing authorization.
