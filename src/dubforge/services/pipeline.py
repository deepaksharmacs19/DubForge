from pathlib import Path
from tempfile import TemporaryDirectory
import logging
import os
import wave
from threading import local
from typing import Callable
from ..config import DubConfig, validate_paths
from ..errors import MediaError, ProviderError, ValidationError
from ..models import Caption, DubResult
from ..media.runner import CommandRunner
from ..media.probe import probe
from ..media.audio import RATE, extract_segment, fit_audio, concatenate
from ..media.video import mux_video
from ..providers.base import Providers
from ..storage.jobs import JobStore
from .segments import plan_segments
from .parallel import ordered_map

log = logging.getLogger(__name__)

class DubbingPipeline:
    def __init__(
        self,
        providers: Providers,
        config: DubConfig,
        store: JobStore | None = None,
        *,
        provider_factory: Callable[[], Providers] | None = None,
    ):
        self.providers = providers
        self.config = config
        self.store = store
        self.provider_factory = provider_factory

    def run(self, source: Path, output: Path) -> DubResult:
        config = self.config
        config.validate()

        if (
            config.workers > 1
            and self.provider_factory is None
        ):
            raise ValidationError(
                "Parallel execution requires a provider factory"
            )
        validate_paths(source, output, config.overwrite)
        job = self.store.start(config.source_lang, config.target_lang) if self.store else None
        stage = "probe"
        runner = CommandRunner(config.media_timeout)
        def update(value: str):
            nonlocal stage
            stage = value
            log.info("Stage: %s", stage)
            if self.store and job:
                self.store.update(job, stage)
        try:
            info = probe(source, runner)
            if not info.has_audio or not info.has_video:
                raise MediaError("Input must contain both video and audio")
            captions = []
            parts = []
            with TemporaryDirectory(prefix="dubforge-", dir=output.parent) as tmp:
                work = Path(tmp)
                segments = plan_segments(
                    info.duration,
                    config.segment_seconds,
                )

                def process_segment(
                    seg, providers, notify
                ):
                    worker_runner = CommandRunner(
                        config.media_timeout
                    )

                    notify(f"segment:{seg.index}:extract")

                    raw = work / f"raw-{seg.index}.wav"
                    fitted = work / f"fit-{seg.index}.wav"

                    frames = (
                        round(seg.end * RATE)
                        - round(seg.start * RATE)
                    )

                    if frames <= 0:
                        return None

                    extract_segment(
                        source, seg, raw, worker_runner
                    )

                    notify(
                        f"segment:{seg.index}:transcribe"
                    )

                    text = providers.transcriber.transcribe(
                        raw, config.source_lang
                    ).strip()

                    translated = ""

                    if text:
                        notify(
                            f"segment:{seg.index}:translate"
                        )

                        translated = providers.translator.translate(
                            text,
                            config.source_lang,
                            config.target_lang,
                        ).strip()

                        if not translated:
                            raise ProviderError(
                                "Translation returned empty text"
                            )

                        notify(
                            f"segment:{seg.index}:synthesize"
                        )

                        speech = work / f"speech-{seg.index}.mp3"

                        providers.synthesizer.synthesize(
                            translated,
                            config.target_lang,
                            speech,
                        )

                        fit_audio(
                            speech,
                            fitted,
                            seg.duration,
                            worker_runner,
                            frames=frames,
                        )

                    else:
                        with wave.open(str(fitted), "wb") as wav:
                            wav.setnchannels(1)
                            wav.setsampwidth(2)
                            wav.setframerate(RATE)
                            wav.writeframes(b"\0\0" * frames)

                    return (
                        Caption(seg, text, translated),
                        fitted,
                    )

                if config.workers == 1:
                    results = [
                        process_segment(
                            seg, self.providers, update
                        )
                        for seg in segments
                    ]

                else:
                    update("segments:parallel")
                    worker_state = local()

                    def notify_worker(value):
                        log.info("Stage: %s", value)

                    def worker(seg):
                        try:
                            if not hasattr(
                                worker_state, "providers"
                            ):
                                worker_state.providers = (
                                    self.provider_factory()
                                )

                            return process_segment(
                                seg,
                                worker_state.providers,
                                notify_worker,
                            )

                        except Exception:
                            log.exception(
                                "Segment %s failed",
                                seg.index,
                            )
                            raise

                    results = ordered_map(
                        worker,
                        segments,
                        workers=config.workers,
                    )

                for item in results:
                    if item is not None:
                        caption, fitted = item
                        captions.append(caption)
                        parts.append(fitted)

                if not parts:
                    raise MediaError("No audio segments produced")
                update("mux")
                track = work / "dub.wav"
                concatenate(parts, track)
                rendered = work / "render.mp4"
                mux_video(source, track, rendered, info.duration, runner)
                # Recheck before publishing; no-overwrite uses an atomic hard link.
                if config.overwrite:
                    os.replace(rendered, output)
                else:
                    os.link(rendered, output)
            if self.store and job:
                self.store.update(job, "complete", "succeeded")
            return DubResult(output, info.duration, tuple(captions), job)
        except Exception:
            if self.store and job:
                try:
                    self.store.update(job, stage, "failed")
                except Exception:
                    log.exception("Failed to record job status")
            raise
