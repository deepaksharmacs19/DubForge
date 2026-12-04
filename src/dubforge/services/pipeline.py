from pathlib import Path
from tempfile import TemporaryDirectory
import logging
import os
import wave
from ..config import DubConfig, validate_paths
from ..errors import MediaError, ProviderError
from ..models import Caption, DubResult
from ..media.runner import CommandRunner
from ..media.probe import probe
from ..media.audio import RATE, extract_segment, fit_audio, concatenate
from ..media.video import mux_video
from ..providers.base import Providers
from ..storage.jobs import JobStore
from .segments import plan_segments, plan_silence_aware
from ..media.silence import detect_silences

log = logging.getLogger(__name__)

class DubbingPipeline:
    def __init__(self, providers: Providers, config: DubConfig, store: JobStore | None = None):
        self.providers = providers
        self.config = config
        self.store = store

    def run(self, source: Path, output: Path) -> DubResult:
        config = self.config
        config.validate()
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
            if config.silence_aware:
                update("detect_silences")
                silences = detect_silences(
                    source, info.duration, runner
                )
                segments = plan_silence_aware(
                    info.duration,
                    config.segment_seconds,
                    silences,
                )
            else:
                segments = plan_segments(
                    info.duration, config.segment_seconds
                )

            captions = []
            parts = []
            with TemporaryDirectory(prefix="dubforge-", dir=output.parent) as tmp:
                work = Path(tmp)
                for seg in segments:
                    update(f"segment:{seg.index}:extract")
                    raw = work / f"raw-{seg.index}.wav"
                    fitted = work / f"fit-{seg.index}.wav"
                    # Round absolute boundaries to avoid cumulative sample drift.
                    frames = round(seg.end * RATE) - round(seg.start * RATE)
                    if frames <= 0:
                        continue
                    extract_segment(source, seg, raw, runner)
                    update(f"segment:{seg.index}:transcribe")
                    text = self.providers.transcriber.transcribe(raw, config.source_lang).strip()
                    translated = ""
                    if text:
                        update(f"segment:{seg.index}:translate")
                        translated = self.providers.translator.translate(text, config.source_lang, config.target_lang).strip()
                        if not translated:
                            raise ProviderError("Translation returned empty text")
                        update(f"segment:{seg.index}:synthesize")
                        speech = work / f"speech-{seg.index}.mp3"
                        self.providers.synthesizer.synthesize(translated, config.target_lang, speech)
                        fit_audio(speech, fitted, seg.duration, runner, frames=frames)
                    else:
                        with wave.open(str(fitted), "wb") as wav:
                            wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(RATE)
                            wav.writeframes(b"\0\0" * frames)
                    captions.append(Caption(seg, text, translated))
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
