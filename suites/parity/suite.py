#!/usr/bin/env python3
"""parity — engine-vs-engine sweep over the model corpus.

The central regression pathway: every case in the tier is run through every
resolved engine in the registry, then every declared comparison pair is
evaluated element-by-element and period-by-period.

Graded on three of the platform's five dimensions:
  * parity      every subcatchment/node/link/system variable (incl. pollutants)
                at every reported period, against the pair's tolerances
  * mass balance runoff / routing / quality continuity from the .rpt
  * stability    % steps not converging, iterations, timestep collapse, crashes

Cases are selected by TAG QUERY from manifests/tier_*.yaml, never by path.

    python run_regression.py --suite parity --tier pr
    python -m suites.parity.suite --tier nightly --only extran1,test1
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from harness import (compare, corpus, engines, readers, rptparse, runner,  # noqa: E402
                     runtime, scoring, solver_health)

SUITE = "parity"
SUITE_DIR = Path(__file__).resolve().parent
MANIFESTS = SUITE_DIR / "manifests"
RESULTS = REPO_ROOT / "results" / SUITE


def _manifest(tier: str) -> dict:
    import yaml
    path = MANIFESTS / f"tier_{tier}.yaml"
    if not path.exists():
        raise SystemExit(f"no manifest for tier {tier!r} ({path})")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _skip_list() -> set[str]:
    import yaml
    path = MANIFESTS / "skip_list.yaml"
    if not path.exists():
        return set()
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {e["case"] if isinstance(e, dict) else e
            for e in (doc.get("skip") or [])}


#: Free bytes that must remain after a case's outputs are written. A sweep of
#: the whole corpus writes ~167 GiB of .out across two engines, and a single
#: 500k-element case writes >11 GiB per engine — enough to fill a disk before
#: the first comparison runs. The sweep degrades to UNAVAILABLE (an environment
#: limit, not a result) rather than filling the volume it is running on.
DISK_FLOOR_BYTES = 3 * 1024 ** 3


def _free_bytes(path: Path) -> int:
    return shutil.disk_usage(path).free


def _est_out_bytes(case: corpus.Case) -> int:
    """Upper-bound .out size for one engine, from the deck's own geometry.

    period record = 8-byte datetime + 4 bytes per saved variable, where the
    saved-variable count is the .out format invariant used by harness.readers:
    (8+P) per subcatchment, (6+P) per node, (5+P) per link, plus 15 system
    variables. Reporting periods come from the simulation span / REPORT_STEP.
    """
    import datetime as _dt
    try:
        text = case.inp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0

    def section(name: str) -> str:
        marker = f"[{name}]"
        upper = text.upper()
        i = upper.find(marker)
        if i < 0:
            return ""
        body = text[i + len(marker):]
        j = body.find("\n[")
        return body if j < 0 else body[:j]

    def count(name: str) -> int:
        return sum(1 for ln in section(name).splitlines()
                   if ln.strip() and not ln.strip().startswith(";"))

    opts = dict(re.findall(r"^\s*([A-Z_]+)\s+(\S.*?)\s*$", section("OPTIONS"), re.M))

    def hms(v: str, default: float) -> float:
        try:
            parts = [float(x) for x in v.split(":")] + [0.0, 0.0]
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        except ValueError:
            return default

    # Both engines start a deck without START_DATE on 01/01/2004.
    try:
        start = _dt.datetime.strptime(
            f"{opts.get('START_DATE', '1/1/2004')} {opts.get('START_TIME', '0:00:00')}",
            "%m/%d/%Y %H:%M:%S")
        end = _dt.datetime.strptime(
            f"{opts.get('END_DATE', opts.get('START_DATE', '1/1/2004'))} "
            f"{opts.get('END_TIME', '24:00:00')}", "%m/%d/%Y %H:%M:%S")
        span = (end - start).total_seconds()
    except ValueError:
        return 0
    step = hms(opts.get("REPORT_STEP", "0:15:00"), 900.0) or 900.0
    periods = max(int(span / step), 1)

    npoll = count("POLLUTANTS")
    nsub = count("SUBCATCHMENTS")
    nnode = sum(count(s) for s in ("JUNCTIONS", "OUTFALLS", "STORAGE", "DIVIDERS"))
    nlink = sum(count(s) for s in ("CONDUITS", "PUMPS", "ORIFICES", "WEIRS", "OUTLETS"))
    per_period = (nsub * (8 + npoll) + nnode * (6 + npoll)
                  + nlink * (5 + npoll) + 15)
    return periods * (per_period * 4 + 8)


#: Ceiling on retained run trees. Retention exists for triage, but a sweep with
#: many failures must not be able to fill the volume it is running on: past this
#: budget the sweep keeps reclaiming and says so, rather than dying at case 900
#: with nothing published.
DEFAULT_RETAIN_BUDGET_BYTES = 2 * 1024 ** 3


def _dir_size(path: Path) -> int:
    return sum(p.stat().st_size for p in Path(path).rglob("*") if p.is_file())


class _Reclaimer:
    """Summarize each case into its cells, then delete its run tree.

    Everything a result means — continuity, stability, wall time, parity
    metrics, the worst offender — is extracted into the scores envelope before
    this runs. The tree on disk is then evidence for a human, not data the
    platform needs, so it can go immediately.

    That matters because the corpus does not fit on a runner: ~0.1 TiB of
    ``.out`` per engine across 1,396 cases, against ~14 GiB free. Deleting per
    case turns unbounded growth into a bounded working set — the peak is one
    case's outputs, not the sweep's.

    keep='fail'  retain a case's tree only if something about it failed
                 (default); those are the ones a human drills into
    keep='all'   retain everything — local debugging only
    keep='none'  retain nothing; the envelope is the whole record
    """

    def __init__(self, keep: str = "fail",
                 budget: int = DEFAULT_RETAIN_BUDGET_BYTES):
        self.keep = keep
        self.budget = budget
        self.reclaimed = 0
        self.retained = 0
        self.over_budget = False

    #: Characters a retained file name must not carry if the tree is to leave
    #: the runner: GitHub's artifact upload refuses `" : < > | * ?` and line
    #: breaks anywhere in a path, and Windows refuses those and `\` in a name.
    #: The legacy engine writes whatever file a deck names, verbatim, so a deck
    #: naming `F:\2016PC\November, 2013 Models\A1 Podium RainBarrel.txt` leaves
    #: a file of exactly that name in its run tree on Linux. Three of the four
    #: Linux parity shards swept to the end on 2026-11-22 and then lost every
    #: result at the upload.
    _UNPORTABLE = re.compile(r'["\\:<>|*?\x00-\x1f]')

    @classmethod
    def _make_portable(cls, case_dir: Path) -> int:
        """Rename retained files whose names cannot leave the runner."""
        renamed = 0
        # Deepest first, so renaming a directory never strands its children.
        for p in sorted(case_dir.rglob("*"), key=lambda p: -len(p.parts)):
            if not cls._UNPORTABLE.search(p.name):
                continue
            target = p.with_name(cls._UNPORTABLE.sub("_", p.name))
            if target.exists():
                target = target.with_name(f"{renamed}_{target.name}")
            p.rename(target)
            renamed += 1
        return renamed

    @staticmethod
    def _has_evidence(case_dir: Path) -> bool:
        """Did anything worth looking at actually get produced?

        A tree holding only the seeded inputs is not evidence — it is a copy of
        a file already in `corpus/`. Cases that fail as UNAVAILABLE (no engine
        on this machine, or a build that never completed) produce exactly that,
        and retaining them re-creates the ~4 GiB of duplicated models this
        reclaimer exists to prevent.
        """
        return any(p.suffix in (".out", ".rpt")
                   for p in Path(case_dir).rglob("*") if p.is_file())

    def finish_case(self, case_dir: Path, failed: bool) -> None:
        case_dir = Path(case_dir)
        if not case_dir.exists():
            return
        size = _dir_size(case_dir)

        want_keep = self.keep == "all" or (
            self.keep == "fail" and failed and self._has_evidence(case_dir))
        if want_keep and self.retained + size > self.budget:
            # Retaining this one would breach the budget. Say so once, then
            # keep reclaiming — a sweep that dies of a full disk publishes
            # nothing, which is strictly worse than losing drill-down detail.
            if not self.over_budget:
                self.over_budget = True
                print(f"retention budget of {self.budget / 2**30:.1f} GiB "
                      f"reached; further failed cases are summarized in the "
                      f"envelope but their outputs are not kept",
                      file=sys.stderr)
            want_keep = False

        if want_keep:
            self.retained += size
            self._make_portable(case_dir)
            return
        shutil.rmtree(case_dir, ignore_errors=True)
        self.reclaimed += size

    def summary(self) -> str:
        return (f"disk: reclaimed {self.reclaimed / 2**30:.2f} GiB, "
                f"retained {self.retained / 2**30:.2f} GiB"
                + (" (budget reached)" if self.over_budget else ""))


#: Files that describe a case rather than feed the engine.
_NON_MODEL = {"metadata.yaml", "provenance.yaml", "README.md"}


def _seed_run_dir(case: corpus.Case, run_dir: Path) -> Path:
    """Copy the model and its colocated data into an isolated run directory.

    Two problems solved at once:

    * **Relative references resolve.** Models write and read files by bare
      name (``SAVE RAINFALL "greenville.rff"``, ``USE RAINFALL "rain.dat"``),
      which resolve against the process working directory. Running from the
      repo root sent them somewhere the model never intended.
    * **The corpus stays read-only.** Running *in* the case directory would
      make every sweep write engine output into ``corpus/``, mutating the
      library it is supposed to be measuring.

    ``reference/`` is deliberately not copied: it holds evidence and reference
    data, never model inputs.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    for src in case.dir.iterdir():
        if src.is_dir() or src.name in _NON_MODEL:
            continue
        dst = run_dir / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
    return run_dir / case.inp.name


_SECTION = re.compile(r"^\s*\[([A-Za-z0-9_]+)\]")
_DRIVE_QUOTED = re.compile(r'"([A-Za-z]:[\\/][^"]*)"')
_DRIVE_BARE = re.compile(r'(?<![\S"])([A-Za-z]:[\\/][^\s"]+)')


def _localize_outputs(model: Path) -> str:
    """Point output files the deck names by another machine's absolute path
    (``SAVE OUTFLOWS "D:\\...\\Extran3.txt"``, an [LID_USAGE] report file
    ``"C:\\...\\drain_out.txt"``) at their bare file names in the run directory.

    Legacy cannot open a drive that does not exist (ERROR 351 / 305 on
    Windows), while on Linux the same path is a literal file name with
    backslashes and a colon -- so one deck was an error on one platform and
    a pass on the other. Only output columns change, and only in the SEEDED
    copy: an input such as ``USE RAINFALL`` or a rain-gage FILE stays as
    written, since the file it names is not in the corpus under any name.
    """
    data = model.read_bytes().decode("latin-1")
    out, changed, section = [], 0, None

    def local(m):
        name = re.split(r"[\\/]", m.group(1))[-1]
        return f'"{name}"' if m.group(0).startswith('"') else name

    for line in data.splitlines(keepends=True):
        m = _SECTION.match(line)
        if m:
            section = m.group(1).upper()
        elif not line.lstrip().startswith(";") and (
                (section == "FILES" and line.split()[:1] and line.split()[0].upper() == "SAVE")
                or section == "LID_USAGE"):
            new = _DRIVE_BARE.sub(local, _DRIVE_QUOTED.sub(local, line))
            changed += new != line
            line = new
        out.append(line)
    if not changed:
        return ""
    model.write_bytes("".join(out).encode("latin-1"))
    return (f"seeded copy: {changed} output path(s) on another machine's drive "
            f"written to the run directory")


def _usable_output(out: Path) -> tuple[bool, str]:
    """Did the engine actually produce a readable ``.out``?

    A zero exit status is not proof. SWMM can report a fatal input error in
    the ``.rpt`` and still exit 0, leaving no output file — which is exactly
    how a nightly sweep died mid-run with a FileNotFoundError deep inside the
    comparison code, losing every case after it.
    """
    if not out.exists():
        return False, "engine exited 0 but wrote no .out file"
    if out.stat().st_size < 32:
        return False, f"engine wrote a truncated .out ({out.stat().st_size} bytes)"
    try:
        output = readers.Out(out)
        if output.err_code:
            return False, f".out records fatal error code {output.err_code}"
        if output.n_periods <= 0:
            return False, ".out contains no reporting periods"
    except Exception as exc:
        return False, f"unreadable .out: {type(exc).__name__}: {exc}"
    return True, ""


def _run_case(case: corpus.Case, engine: engines.Engine, out_dir: Path,
              timeout: float | None, trim_h: float | None = None) -> dict:
    """Run one case through one engine; return run info + .rpt metrics."""
    out_dir.mkdir(parents=True, exist_ok=True)
    model = _seed_run_dir(case, out_dir)
    localized_note = _localize_outputs(model)
    trim_note = ""
    if trim_h:
        # The SEEDED copy only — corpus/ holds the model exactly as it was
        # contributed, and a trim that edited it would quietly change what the
        # case tests for everyone, forever.
        trim_note = runtime.apply_trim(model, trim_h)
    rpt = out_dir / f"{case.id}.rpt"
    out = out_dir / f"{case.id}.out"

    # cwd is the seeded run directory so the model's own relative paths work.
    info = runner.run(engine.exe, model, rpt, out, timeout=timeout,
                      cwd=out_dir)
    info["rpt"] = rpt
    info["out"] = out
    info["trim_note"] = trim_note
    info["localized_note"] = localized_note

    parsed = rptparse.parse(rpt)
    info["report_errors"] = [s for s in parsed.get("errors", [])
                             if s.startswith("ERROR")]
    # A run whose mass balance is nan or inf diverged, even when the engine
    # exited 0 and wrote a readable .out: legacy and EPA SWMM 5.2.4 run on
    # through a blow-up and report it only as non-finite continuity, which
    # graded such a run PASS and so the engine that stopped with an error
    # looked like the failure (engine issue #218). Record it as the run's own
    # fatal diagnostic, so it fails like one and can be documented in
    # `expected_failures.report_error` like one ("DIVERGED:").
    info["report_errors"] += [
        f"DIVERGED: the report's {label} continuity error is {value}"
        for label, value in rptparse.nonfinite_continuity(parsed)]
    info.update({k: v for k, v in parsed.items()
                 if k in ("runoff_err", "routing_err", "groundwater_err",
                          "worst_quality_err", "pct_not_converging",
                          "avg_iter", "min_dt", "avg_dt", "max_dt",
                          "nodes_flooded", "nodes_surcharged",
                          "conduits_surcharged", "links_instability",
                          "had_error")})

    produced, why = _usable_output(out) if info["launched"] else (False, "")
    # A readable partial output is not a completed result. Do not let its
    # pair comparison advertise PASS after the run has failed.
    info["produced_output"] = produced and info["ok"] and not info["report_errors"]
    if info["ok"] and (not produced or info["report_errors"]):
        # The engine claimed success but its report/output contradicts it.
        # Prefer a fatal diagnostic over the generic output validation reason.
        engine_said = "; ".join(info["report_errors"][:2])
        info["ok"] = False
        info["stderr"] = (engine_said or why)[:500]
    elif not info["ok"] and not info.get("stderr"):
        # openswmm-v6 rejects a model with a non-zero exit, its reasons only
        # in the .rpt and nothing on stderr, so its ERROR cells carried an
        # empty note and every rejection read the same as a crash.
        info["stderr"] = ("; ".join(info["report_errors"][:2])
                          or f"exit code {info.get('returncode')} with no "
                             "message and no report errors")[:500]
    if info["produced_output"]:
        info["out_bytes"] = out.stat().st_size
        info["out_sha16"] = _out_fingerprint(out)
    return info


#: Larger outputs are not fingerprinted: hashing costs about a second per GiB,
#: and the corpus writes ~0.1 TiB of .out per engine.
_FINGERPRINT_MAX_BYTES = 256 * 2**20


def _out_fingerprint(out: Path) -> str | None:
    """First 16 hex digits of the .out's SHA-256, or None when too large.

    The same case and engine on two platforms with the same fingerprint wrote
    byte-identical results, which is the strongest cross-platform statement the
    dashboard can make; differing fingerprints say only that some byte moved.
    """
    if out.stat().st_size > _FINGERPRINT_MAX_BYTES:
        return None
    h = hashlib.sha256()
    with out.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]


def _shard(text: str) -> tuple[int, int]:
    """Parse ``K/N`` (1 <= K <= N) for --shard."""
    try:
        k, n = (int(x) for x in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected K/N, got {text!r}")
    if not 1 <= k <= n:
        raise argparse.ArgumentTypeError(f"need 1 <= K <= N, got {text!r}")
    return k, n


def run(argv: list[str] | None = None) -> dict | None:
    ap = argparse.ArgumentParser(prog="parity")
    ap.add_argument("--tier", default="pr")
    ap.add_argument("--only", help="comma-separated case ids")
    ap.add_argument("--engines", help="comma-separated engine ids to resolve")
    ap.add_argument("--keep-out", choices=("fail", "all", "none"), default="fail",
                    help="retain a case's run tree (.out, .rpt, seeded inputs) "
                         "only where something failed (default), always, or "
                         "never. Every result is summarized into the scores "
                         "envelope first, so 'none' loses drill-down detail, "
                         "never a verdict.")
    ap.add_argument("--retain-budget-gib", type=float, default=2.0,
                    help="ceiling on retained run trees; past it the sweep "
                         "keeps reclaiming and says so, rather than filling "
                         "the volume (default 2 GiB)")
    ap.add_argument("--skip-list", dest="use_skip_list",
                    action=argparse.BooleanOptionalAction, default=True,
                    help="honor manifests/skip_list.yaml (--no-skip-list runs "
                         "the skipped cases, to confirm the listed reason)")
    ap.add_argument("--max-wall", type=float, metavar="SECONDS",
                    help="skip cases measured to cost more than this "
                         "(harness/runtime.py). CI passes 300; unset locally.")
    ap.add_argument("--shard", metavar="K/N", type=_shard,
                    help="run only cases K, K+N, K+2N, ... (1-based) of the "
                         "selection, so a CI matrix can split one sweep "
                         "across N jobs that each fit the job time limit")
    args, _ = ap.parse_known_args(argv or [])

    manifest = _manifest(args.tier)
    reg = engines.resolve_all(
        engines.load(),
        only=args.engines.split(",") if args.engines else None)

    envelope = scoring.new_envelope(SUITE, engines.engine_sha())
    # Sharded CI jobs on two OSes publish eight parity envelopes for one engine
    # SHA; without the shard (and new_envelope's platform) the dashboard cannot
    # tell them apart.
    if args.shard:
        envelope["shard"] = "{}/{}".format(*args.shard)
    RESULTS.mkdir(parents=True, exist_ok=True)
    scores = RESULTS / f"scores_{args.tier}.json"

    cases = corpus.select(corpus.load(), manifest.get("select"), tier=args.tier)
    # UK evidence is owned by its independent-reference suites, even with --only.
    cases = [c for c in cases if not {"uk_ea_2d", "uk_ea_river"}.intersection(c.tags)]
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c.id in wanted]
    if args.shard:
        # Interleaved rather than contiguous: the corpus sorts by path, so the
        # large numbered networks cluster, and a contiguous split would hand
        # most of them to one job.
        k, n = args.shard
        cases = cases[k - 1::n]
    skip = _skip_list() if args.use_skip_list else set()

    resolved = reg.resolved()
    if not resolved:
        print("no engines resolved — every cell UNAVAILABLE", file=sys.stderr)
    if not cases:
        # A sweep that selects nothing must NOT report success. An empty
        # envelope scores as green (exit_code sees no gating cells), so a
        # mis-set tier — or a tier no case has opted into — would publish a
        # clean bill of health for zero models. That is the most dangerous
        # failure a regression platform has, because nothing about the output
        # looks wrong. `tier_pr.yaml` selects 0 cases today for exactly this
        # reason: its query matches 1,361 models, but none list `pr` in their
        # metadata `tiers:` until the PR tier is curated from measured
        # runtimes.
        detail = f"tier {args.tier!r} selected no cases"
        if args.only:
            detail += f" matching --only {args.only!r}"
        print(detail, file=sys.stderr)
        scoring.save_cell(scores, envelope, {
            "case": "-", "solver": "-",
            "reference_class": "self_consistency",
            "verdict": "ERROR",
            "note": detail + " — a sweep over zero cases is not a pass"})
        print(scoring.summary(envelope))
        return envelope

    reclaimer = _Reclaimer(args.keep_out,
                           int(args.retain_budget_gib * 1024 ** 3))
    default_timeout = float(manifest.get("timeout_s", 600))
    ledger = runtime.load()
    for case in cases:
        if case.id in skip:
            scoring.save_cell(scores, envelope,
                              {"case": case.id, "solver": "-",
                               "reference_class": case.reference_class,
                               "verdict": "SKIP", "note": "skip-list"})
            continue

        # Too expensive for this runner. A SKIP cell, not a silent omission:
        # the dashboard must show a deliberate exclusion, and SKIP is already
        # excluded from the verified count, so this cannot inflate a badge.
        too_slow = runtime.skip_reason(ledger, SUITE, case.id,
                                       args.max_wall, case.meta)
        if too_slow:
            runtime.warn(f"{case.id}: {too_slow}")
            scoring.save_cell(scores, envelope,
                              {"case": case.id, "solver": "-",
                               "reference_class": case.reference_class,
                               "verdict": "SKIP", "note": too_slow})
            continue

        # Disk guard: refuse a case whose outputs would not fit rather than
        # filling the volume. This is an environment limit, so UNAVAILABLE.
        need = _est_out_bytes(case) * max(len(resolved), 1)
        free = _free_bytes(RESULTS)
        if resolved and free - need < DISK_FLOOR_BYTES:
            scoring.save_cell(scores, envelope, {
                "case": case.id, "solver": "-",
                "reference_class": case.reference_class,
                "verdict": "UNAVAILABLE",
                "note": f"insufficient disk: needs ~{need / 2**30:.1f} GiB, "
                        f"{free / 2**30:.1f} GiB free"})
            continue

        timeout = float(case.meta.get("timeout_s", default_timeout))
        # A trim applies only where the budget applies. Locally --max-wall is
        # unset, so the model runs its full contributed period.
        trim_h = runtime.trim_hours(case.meta) if args.max_wall else None
        if trim_h:
            runtime.warn(f"{case.id}: simulated period trimmed to {trim_h:g} h "
                         f"for this run — "
                         f"{(case.meta.get('ci_runtime') or {}).get('reason', '')}")
        try:
            _sweep_case(case, resolved, reg, scores, envelope,
                        timeout, reclaimer, trim_h)
        except Exception as exc:
            # One malformed model, unreadable output, or unforeseen edge case
            # must not end the sweep. A nightly run died exactly this way and
            # took every case after it down with it — hours of work lost, and
            # the surviving partial envelope looked like a completed run.
            import traceback
            traceback.print_exc()
            scoring.save_cell(scores, envelope, {
                "case": case.id, "solver": "-",
                "reference_class": case.reference_class,
                "verdict": "ERROR",
                "note": f"harness error, sweep continued: "
                        f"{type(exc).__name__}: {exc}"[:300]})

    print(reclaimer.summary(), file=sys.stderr)
    envelope["disk"] = {"reclaimed_bytes": reclaimer.reclaimed,
                        "retained_bytes": reclaimer.retained,
                        "budget_reached": reclaimer.over_budget}
    print(scoring.summary(envelope))
    return envelope


_HEALTH_PINS: dict = {}


def _health_pins(eid):
    """This platform's solver-health pins for one engine; None on a platform with no pins
    by design (macOS). A missing file on a pinned platform raises."""
    key = (solver_health.current_platform(), eid)
    if key not in _HEALTH_PINS:
        _HEALTH_PINS[key] = solver_health.require_pins(*key)
    return _HEALTH_PINS[key]


def _expected_rejection(case, eid, info):
    """Match a documented input rejection, never a timeout or launch failure."""
    if (not info or not info.get("launched") or info.get("produced_output")
            or info.get("returncode", 0) < 0):
        return None
    return next((x for x in (case.meta.get("expected_failures") or [])
                 if x.get("engine") in (eid, "*") and x.get("report_error")
                 and any(x["report_error"] in s
                         for s in info.get("report_errors", []))), None)


def _rejection_codes(info) -> frozenset[str]:
    """The ERROR codes of a run that rejected its input; empty for anything else.

    A timeout, a launch failure, a run with output, a divergence (it carries
    no code) and a refusal with no reported error all give an empty set."""
    if (not info or not info.get("launched") or info.get("produced_output")
            or info.get("returncode", 0) < 0):
        return frozenset()
    return frozenset(re.findall(r"ERROR (\d+)",
                                " ".join(info.get("report_errors", []))))


#: Both engines stop listing input errors at 100: legacy input.c MAXERRS and
#: openswmm-v6 DefaultReportPlugin kMaxErrs. A list that long is truncated.
_REPORT_ERROR_CAP = 100


def _shared_rejection(runs: dict) -> str:
    """Why the engines agree that the deck is invalid; empty when they do not.

    Owner decision 2026-11-30: two engines refusing a deck for the same reasons
    agree, so the deck does not gate. It is still run every night and the
    cells say so, because the deck itself needs repair. Widened 2026-12-04
    (Nightly 47069960086 graded 31 decks ERROR on 'different codes'): they
    also agree when one engine's codes contain the other's (one engine checks
    further than the other) or when either list stopped at the error cap (a
    truncated list cannot be compared). Codes that differ both ways stay
    gating: each engine finds a fault the other does not report."""
    launched = {eid: info for eid, info in runs.items() if info and info.get("launched")}
    if len(launched) < 2:
        return ""
    codes = {eid: _rejection_codes(info) for eid, info in launched.items()}
    if not all(codes.values()):
        return ""
    if len(set(codes.values())) == 1:
        return ("both engines reject the deck with the same errors ("
                + _code_list(next(iter(codes.values()))) + ")")
    capped = [eid for eid, info in launched.items()
              if len(info.get("report_errors", [])) >= _REPORT_ERROR_CAP]
    nested = all(a <= b or b <= a for a in codes.values() for b in codes.values())
    if not (capped or nested):
        return ""
    why = (", ".join(capped) + " stopped at the 100-error cap") if capped \
        else "one list contains the other"
    return ("both engines reject the deck ("
            + "; ".join(f"{eid}: {_code_list(c)}" for eid, c in sorted(codes.items()))
            + f"; {why})")


def _code_list(codes: frozenset[str]) -> str:
    return ", ".join(f"ERROR {c}" for c in sorted(codes, key=int))


#: The engine under test.
V6 = "openswmm-v6"


def _inp_sections(path: Path) -> dict[str, list[str]]:
    """Each [SECTION]'s data lines, comments dropped, keyed by upper-case name."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    sections: dict[str, list[str]] = {}
    lines: list[str] | None = None
    for raw in text.splitlines():
        line = raw.split(";", 1)[0].strip()
        if line.startswith("["):
            lines = sections.setdefault(line.strip("[] \t").upper(), [])
        elif line and lines is not None:
            lines.append(line)
    return sections


def _sweep_case(case, resolved, reg, scores, envelope, timeout,
                reclaimer: "_Reclaimer", trim_h: float | None = None) -> bool:
    """Run one case through every engine and evaluate every pair.

    Returns True if anything about this case failed. Raising is allowed —
    `run()` isolates each case so a single failure cannot end the sweep.
    """
    runs: dict[str, dict] = {}
    case_failed = False
    # Legacy engines ignore [2D_*] sections, so on a 2D deck they solve another
    # problem and a pair with them measures nothing (#14, owner 2026-12-17):
    # only v6 runs it, and the other runs and every pair are SKIP.
    two_d = any(s.startswith("2D_") for s in _inp_sections(case.inp))
    two_d_note = ("legacy engines ignore the deck's [2D_*] sections; "
                  f"only {V6} solves this problem")
    # A declared flow routing continuity limit (#13): FAIL past it under
    # gate: fail; under gate: report the run is flagged and does not gate.
    limits = case.meta.get("tolerances") or {}
    limit = limits.get("continuity_fail_pct")
    limit_gates = limits.get("gate", "fail") == "fail"
    if True:            # noqa: SIM103 — keeps the body's indentation stable
        for eid, engine in resolved.items():
            if two_d and eid != V6:
                scoring.save_cell(scores, envelope, {
                    "case": case.id, "solver": eid,
                    "reference_class": case.reference_class,
                    "verdict": "SKIP", "note": two_d_note})
                continue
            runs[eid] = _run_case(case, engine, RESULTS / case.id / eid,
                                  timeout, trim_h)
        # Graded after every engine has run: whether the engines agree on a
        # rejection needs all of them.
        shared = _shared_rejection(runs)
        agreement = (shared + ": an agreement, the deck needs repair") if shared else ""
        for eid, info in runs.items():
            rejection = _expected_rejection(case, eid, info)
            expected_rejection = any(
                x.get("engine") in (eid, "*") and x.get("report_error")
                for x in (case.meta.get("expected_failures") or []))
            # a launch failure is an environment problem, not a
            # result: UNAVAILABLE, which does not gate CI
            verdict = ("XFAIL" if rejection or (shared and info.get("launched"))
                       else
                       "XPASS" if expected_rejection and info["ok"] else
                       "PASS" if info["ok"]
                       else "ERROR" if info.get("launched", True)
                       else "UNAVAILABLE")
            err = info.get("routing_err")
            limit_note = ""
            if verdict == "PASS" and limit is not None and err is not None \
                    and abs(err) > limit:
                limit_note = (f"flow routing continuity {err} % is past the case's "
                              f"continuity_fail_pct of {limit} %")
                if limit_gates:
                    verdict = "FAIL"
            cell = {
                "case": case.id, "solver": eid,
                "reference_class": case.reference_class,
                "verdict": verdict,
                "wall": info.get("wall"),
                "peak_rss_mb": info.get("peak_rss_mb"),
                "continuity_err": info.get("routing_err"),
                "runoff_err": info.get("runoff_err"),
                "groundwater_err": info.get("groundwater_err"),
                "quality_err": info.get("worst_quality_err"),
                "pct_not_converging": info.get("pct_not_converging"),
                "avg_iter": info.get("avg_iter"),
                "min_dt": info.get("min_dt"),
                "avg_dt": info.get("avg_dt"),
                "max_dt": info.get("max_dt"),
                "links_instability": info.get("links_instability"),
                "nodes_flooded": info.get("nodes_flooded"),
                "nodes_surcharged": info.get("nodes_surcharged"),
                "conduits_surcharged": info.get("conduits_surcharged"),
                "out_bytes": info.get("out_bytes"),
                "out_sha16": info.get("out_sha16"),
                # Carried onto the cell so the published mass-balance badge can
                # exclude models that never conserved mass in the first place
                # (see the tag's definition in harness/schemas/tags.yaml).
                "expected_high_continuity":
                    "expected_high_continuity" in case.tags,
                "expected_not_converging":
                    "expected_not_converging" in case.tags,
                # The trim rides on the cell: a shortened run's numbers must
                # never be published as if they came from the full period.
                "trimmed": bool(info.get("trim_note")),
                "note": "; ".join(x for x in (agreement if info.get("launched") else "",
                                              limit_note,
                                              info.get("trim_note"),
                                              info.get("localized_note"),
                                              info.get("stderr", ""))
                                  if x)[:280]}
            solver_health.apply(cell, case, _health_pins(eid))
            scoring.save_cell(scores, envelope, cell)

        for pair in reg.active_comparisons():
            # A pair compares two engines and nothing observed, whatever the
            # case's reference class (#14).
            pair_class = "self_consistency"
            if two_d:
                scoring.save_cell(scores, envelope, {
                    "case": case.id, "pair": f"{pair.a} vs {pair.b}",
                    "reference_class": pair_class,
                    "verdict": "SKIP", "note": two_d_note})
                continue
            a, b = runs.get(pair.a), runs.get(pair.b)
            # Require a readable .out from both, not merely a zero exit status
            # — the comparison reads these files and must never be handed a
            # path that does not exist.
            missing = [eid for eid, info in ((pair.a, a), (pair.b, b))
                       if not info or not info.get("produced_output")]
            if missing:
                # A pinned oracle can reject a supported v6 shape and write
                # no .out. Match the actual diagnostic before calling that
                # expected; unavailable binaries and unrelated errors remain
                # visible through their ordinary run verdicts.
                expected = bool(shared) or all(
                    _expected_rejection(case, eid, runs.get(eid)) for eid in missing)
                scoring.save_cell(scores, envelope, {
                    "case": case.id, "pair": f"{pair.a} vs {pair.b}",
                    "reference_class": pair_class,
                    "verdict": "XFAIL" if expected else "UNAVAILABLE",
                    "note": "; ".join(x for x in (
                        agreement,
                        f"no usable output from {', '.join(missing)}") if x)})
                case_failed = True
                continue
            rtol, atol = case.tolerances(pair.rtol, pair.atol)
            res = compare.compare_full(a["out"], b["out"], rtol=rtol, atol=atol)
            gate = (case.meta.get("tolerances") or {}).get("gate", pair.gate)
            verdict = res["verdict"]
            if verdict != "PASS":
                case_failed = True
            if verdict == "FAIL" and gate != "fail":
                verdict = "BASELINE-PASS"     # differences recorded, not gated

            # A documented expected failure grades XFAIL, and an expected
            # failure that starts PASSING grades XPASS — which gates, because
            # a divergence that quietly disappeared is a promotion candidate
            # somebody has to look at (see scoring.VERDICTS / GATING).
            # metadata.schema.yaml has carried `expected_failures` since the
            # schema was written; nothing read it until now, so every
            # documented divergence was still being counted as a plain FAIL.
            xfail = next(
                (x for x in (case.meta.get("expected_failures") or [])
                 if x.get("engine") in (pair.b, pair.a, "*")
                 and not x.get("report_error") and not x.get("check")), None)
            if xfail:
                verdict = "XPASS" if verdict == "PASS" else "XFAIL"

            worst = res["worst_offenders"][0] if res["worst_offenders"] else {}
            scoring.save_cell(scores, envelope, {
                "case": case.id, "pair": f"{pair.a} vs {pair.b}",
                "reference_class": pair_class,
                "verdict": verdict, "gate": gate,
                "max_rel": worst.get("max_rel", 0.0),
                "worst_var": worst.get("var"),
                "worst_element": worst.get("element"),
                "first_div_period": worst.get("first_div_period"),
                "total_cells": res["total_cells"],
                "total_over_tol": res["total_over_tol"],
                "dialects": res["dialects"],
                "note": ("XFAIL: " + xfail["reason"]) if xfail
                        else "; ".join(res["fault"])})

        reclaimer.finish_case(RESULTS / case.id, case_failed)
    return case_failed


def report(argv: list[str] | None = None) -> list[Path]:
    """Regenerate the suite's markdown report — STUB (plan step 4)."""
    return []


if __name__ == "__main__":
    env = run(sys.argv[1:])
    sys.exit(scoring.exit_code(env) if env else 0)
