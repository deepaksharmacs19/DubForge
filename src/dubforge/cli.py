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
from .services.subtitle_export import (
    publish_srt,
    save_recovery_srt,
    retry_subtitles,
)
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
    retry = sub.add_parser(
        "retry-subtitles",
        help="Export saved subtitles without repeating dubbing",
    )
    retry.add_argument("recovery", type=Path)
    retry.add_argument("--output", type=Path, required=True)
    retry.add_argument("--overwrite", action="store_true")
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
            report = {
                "output": str(result.output),
                "duration": result.duration,
                "segments": len(result.captions),
                "job_id": result.job_id,
            }

            if args.subtitles:
                recovery = None
                report["video_status"] = "succeeded"

                try:
                    content = render_srt(result.captions)

                    recovery = save_recovery_srt(
                        content, result.output
                    )

                    publish_srt(
                        content,
                        args.subtitles,
                        overwrite=args.overwrite,
                    )

                except (OSError, ValueError) as exc:
                    report["subtitle_status"] = "failed"
                    report["recovery_srt"] = (
                        str(recovery) if recovery else None
                    )

                    print(json.dumps(report))
                    print(
                        f"Video saved; subtitle export failed: {exc}",
                        file=sys.stderr,
                    )

                    return 1

                report["subtitle_status"] = "succeeded"
                report["subtitles"] = str(args.subtitles)

                try:
                    recovery.unlink()
                except OSError:
                    report["recovery_srt"] = str(recovery)

                    logging.warning(
                        "Could not remove recovery subtitle file"
                    )

            print(json.dumps(report))
        elif args.command == "jobs":
            if not args.db.is_file():
                raise ValidationError("Job database does not exist")
            print(json.dumps(JobStore(args.db).recent(args.limit), indent=2))
        elif args.command == "retry-subtitles":
            retry_subtitles(
                args.recovery,
                args.output,
                overwrite=args.overwrite,
            )

            print(json.dumps({
                "subtitle_status": "succeeded",
                "subtitles": str(args.output),
            }))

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
