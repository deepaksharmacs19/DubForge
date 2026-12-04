import argparse
import json
import logging
import sqlite3
import sys
from pathlib import Path
from .config import DubConfig
from .errors import DubForgeError, ValidationError
from .providers.registry import get_providers
from .services.pipeline import DubbingPipeline
from .services.subtitles import render_srt
from .storage.jobs import JobStore
from .evals.dataset import load_cases
from .harness.runner import evaluate


def parser():
    root = argparse.ArgumentParser(prog="dubforge", description="Modular video dubbing toolkit")
    root.add_argument("--verbose", action="store_true")
    sub = root.add_subparsers(dest="command", required=True)
    dub = sub.add_parser("dub", help="Translate and replace a video's audio")
    dub.add_argument("video", type=Path)
    dub.add_argument("target_lang")
    dub.add_argument("--source-lang", default="en-US")
    dub.add_argument("--output", type=Path, default=Path("output_video.mp4"))
    dub.add_argument("--provider", choices=["google", "demo"], default="google")
    dub.add_argument("--allow-network", action="store_true", help="Consent to sending audio/text to Google services")
    dub.add_argument("--segment-seconds", type=float, default=25)
    dub.add_argument("--media-timeout", type=float, default=300)
    dub.add_argument("--db", type=Path, help="Optional SQLite job history")
    dub.add_argument("--subtitles", type=Path, help="Write translated SRT sidecar")
    dub.add_argument("--overwrite", action="store_true")
    jobs = sub.add_parser("jobs", help="List recent jobs as JSON")
    jobs.add_argument("--db", type=Path, required=True)
    jobs.add_argument("--limit", type=int, default=20)
    recovery = sub.add_parser(
        "recover-jobs",
        help="Inspect and reconcile interrupted jobs",
    )
    recovery.add_argument(
        "--db", type=Path, required=True
    )
    recovery.add_argument(
        "--older-than-seconds", type=int, default=3600
    )
    recovery.add_argument("--job-id")
    recovery.add_argument("--expected-updated-at")
    recovery.add_argument(
        "--confirm-stopped", action="store_true",
        help="Confirm the selected job process is stopped",
    )
    ev = sub.add_parser("eval", help="Run provider evaluation fixtures")
    ev.add_argument("--provider", choices=["demo", "google"], default="demo")
    ev.add_argument("--allow-network", action="store_true")
    ev.add_argument("--dataset", type=Path)
    ev.add_argument("--min-score", type=float, default=1.0)
    return root

def main(argv=None):
    args = parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s: %(message)s")
    try:
        if getattr(args, "provider", None) == "google" and not args.allow_network:
            raise ValidationError("Google providers send audio/text to external services; pass --allow-network to consent")
        if args.command == "dub":
            paths = [p for p in (args.video, args.output, args.db, args.subtitles) if p is not None]
            if len({p.resolve() for p in paths}) != len(paths):
                raise ValidationError("Input, output, database and subtitles must be different files")
            if args.subtitles:
                if args.subtitles.suffix.lower() != ".srt" or not args.subtitles.parent.is_dir():
                    raise ValidationError("Subtitles require an .srt path in an existing directory")
                if args.subtitles.exists() and not args.overwrite:
                    raise ValidationError("Subtitle file exists; use --overwrite")
            if args.provider == "demo":
                print("DEMO: canned text and generated tone, not real dubbing", file=sys.stderr)
            store = JobStore(args.db) if args.db else None
            config = DubConfig(args.source_lang, args.target_lang, args.segment_seconds, args.media_timeout, args.overwrite)
            result = DubbingPipeline(get_providers(args.provider), config, store).run(args.video, args.output)
            if args.subtitles:
                with args.subtitles.open("w" if args.overwrite else "x", encoding="utf-8") as handle:
                    handle.write(render_srt(result.captions))
            print(json.dumps({"output": str(result.output), "duration": result.duration, "segments": len(result.captions), "job_id": result.job_id}))
        elif args.command == "jobs":
            if not args.db.is_file():
                raise ValidationError("Job database does not exist")
            print(json.dumps(JobStore(args.db).recent(args.limit), indent=2))
        elif args.command == "recover-jobs":
            if not args.db.is_file():
                raise ValidationError(
                    "Job database does not exist"
                )

            store = JobStore(args.db)

            applying = (
                args.job_id is not None
                or args.expected_updated_at is not None
                or args.confirm_stopped
            )

            if applying:
                if not (
                    args.job_id
                    and args.expected_updated_at
                    and args.confirm_stopped
                ):
                    raise ValidationError(
                        "Recovery requires --job-id, "
                        "--expected-updated-at and "
                        "--confirm-stopped"
                    )

                recovered = store.recover_job(
                    args.job_id,
                    args.expected_updated_at,
                    args.older_than_seconds,
                )

                print(json.dumps({
                    "job_id": args.job_id,
                    "recovered": recovered,
                }))

                return 0 if recovered else 1

            candidates = store.stale_jobs(
                args.older_than_seconds
            )

            print(json.dumps({
                "mode": "preview",
                "total": len(candidates),
                "candidates": candidates,
            }, indent=2))

        else:
            if not 0 <= args.min_score <= 1:
                raise ValidationError("Minimum score must be between zero and one")
            report = evaluate(load_cases(args.dataset), get_providers(args.provider))
            print(json.dumps(report, ensure_ascii=True, indent=2))
            return 0 if not report["errors"] and report["exact_match_rate"] >= args.min_score else 1
        return 0
    except (DubForgeError, OSError, sqlite3.Error, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
