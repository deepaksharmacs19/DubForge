"""Contract tests with fake vendor modules; no requests leave the process."""
import sys
from types import SimpleNamespace
import pytest
from dubforge.providers.google_asr import GoogleSpeech
from dubforge.providers.google_translate import GoogleTranslation
from dubforge.providers.google_tts import GoogleTTS
from dubforge.errors import ProviderError


def test_asr_contract(monkeypatch,tmp_path):
    class Audio:
        def __init__(self,path): self.path=path
        def __enter__(self): return self
        def __exit__(self,*args): pass
    class Unknown(Exception): pass
    class Recognizer:
        def record(self,source): return source.path
        def recognize_google(self,recording,language):
            assert self.operation_timeout == 30 and language == 'hi-IN'
            return 'नमस्ते'
    monkeypatch.setitem(sys.modules,'speech_recognition',SimpleNamespace(Recognizer=Recognizer,AudioFile=Audio,UnknownValueError=Unknown))
    assert GoogleSpeech().transcribe(tmp_path/'in.wav','hi-IN') == 'नमस्ते'
    def silent(*args,**kwargs): raise Unknown()
    monkeypatch.setattr(Recognizer,'recognize_google',silent)
    assert GoogleSpeech().transcribe(tmp_path/'in.wav','hi-IN') == ''
    def failed(*args,**kwargs): raise RuntimeError('network failure')
    monkeypatch.setattr(Recognizer,'recognize_google',failed)
    with pytest.raises(ProviderError): GoogleSpeech().transcribe(tmp_path/'in.wav','hi-IN')


def test_translation_contract(monkeypatch):
    class Client:
        def __init__(self,raise_exception): assert raise_exception
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def translate(self,text,src,dest):
            assert (text,src,dest)==('hello','en','hi')
            return SimpleNamespace(text='नमस्ते')
    monkeypatch.setitem(sys.modules,'googletrans',SimpleNamespace(Translator=Client, LANGUAGES={"en": "English", "hi": "Hindi"}))
    assert GoogleTranslation().translate('hello','en-US','hi')=='नमस्ते'
    async def fail(*args,**kwargs): raise TimeoutError()
    monkeypatch.setattr(Client,'translate',fail)
    with pytest.raises(ProviderError): GoogleTranslation().translate('hello','en-US','hi')


def test_tts_contract(monkeypatch,tmp_path):
    class TTS:
        def __init__(self,text,lang,timeout): assert (text,lang,timeout)==('hello','en',30)
        def save(self,path):
            from pathlib import Path
            Path(path).write_bytes(b'mocked')
    monkeypatch.setitem(sys.modules,'gtts',SimpleNamespace(gTTS=TTS))
    monkeypatch.setitem(sys.modules, "gtts.lang",
        SimpleNamespace(tts_langs=lambda: {"en": "English"}))
    output=tmp_path/'speech.mp3'
    GoogleTTS().synthesize('hello','en-US',output)
    assert output.read_bytes()==b'mocked'
    def failed(*args): raise OSError()
    monkeypatch.setattr(TTS,'save',failed)
    with pytest.raises(ProviderError): GoogleTTS().synthesize('hello','en-US',output)
