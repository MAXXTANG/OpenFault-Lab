"""Checkpointed experimental PCM WAV output and copy-only header recovery (MIT)."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import shutil
import signal
import struct
import wave


class CheckpointWav:
    """Patch lengths after each complete audio frame, without buffered payload loss."""
    def __init__(self, path, bits, rate):
        if bits not in (16,24) or type(rate) is not int or rate<=0:
            raise ValueError("Expected mono PCM16/24 at a positive integer rate")
        self.alignment=bits//8
        self.sample_frames=0
        self.expected_payload_bytes=0
        self.failed=False
        # BufferedWriter handles short underlying FileIO writes. Flush each frame
        # for process-interruption checkpoints; also verify the physical extent.
        self.file = Path(path).open("xb")
        try:
            self.wav = wave.open(self.file, "wb")
            self.wav.setparams((1, bits//8, rate, 0, "NONE", "not compressed"))
            self.wav.writeframes(b"")
            self.file.flush()
        except BaseException:
            self.file.close()
            raise

    def writeframesraw(self, payload):
        # Public writeframes() patches RIFF/data lengths; writeframesraw() does not.
        if self.failed:
            raise OSError("WAV writer stopped after an earlier write failure")
        try:
            if len(payload)%self.alignment:
                raise ValueError("Incomplete PCM sample")
            expected=44+self.expected_payload_bytes+len(payload)
            self.wav.writeframes(payload)
            self.file.flush()
            actual=self.file.seek(0,2)
            if actual!=expected:
                raise OSError(f"Short/misaligned WAV write: expected {expected} bytes, got {actual}")
            self.expected_payload_bytes+=len(payload)
        except BaseException:
            self.failed=True
            raise

    def _finalize_lengths(self):
        # An interrupt may happen after payload write but before wave's Python
        # counters advance. Seeking/flush commits the buffered bytes first.
        size=self.file.seek(0,2)
        payload=size-44
        if payload<0 or payload%self.alignment or size-8>0xffffffff:
            raise ValueError("Incomplete PCM sample/header or RIFF size overflow")
        self.file.seek(4);self.file.write(struct.pack('<I',size-8))
        self.file.seek(40);self.file.write(struct.pack('<I',payload))
        self.file.flush();self.sample_frames=payload//self.alignment

    def close(self):
        if self.file.closed:
            return
        first_error=None
        for name,action in (("wave close",self.wav.close),("physical header finalization",self._finalize_lengths),
                            ("file close",self.file.close)):
            try:
                action()
            except BaseException as error:
                if first_error is None:first_error=error
                elif hasattr(first_error,"add_note"):first_error.add_note(f"{name}: {type(error).__name__}: {error}")
        if first_error is not None:
            raise first_error


@contextmanager
def finalize_on_sigterm():
    """CLI main-thread guard: SIGTERM unwinds capture's normal finally block."""
    def interrupted(signum, frame):
        raise InterruptedError("Capture interrupted by SIGTERM")
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


def repair_pcm_wav(source, destination):
    """Copy this recorder's canonical PCM file; correct lengths from physical bytes.

    Never changes source, invents samples or makes an interrupted session valid.
    Noncanonical layouts or partial PCM samples require separate investigation.
    """
    source, destination = Path(source), Path(destination)
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    size = source.stat().st_size
    with source.open("rb") as stream:
        header = stream.read(44)
    if (len(header) != 44 or header[:4] != b"RIFF" or header[8:16] != b"WAVEfmt " or
        header[36:40] != b"data"):
        raise ValueError("Requires the recorder's canonical 44-byte PCM WAV header")
    fmt_size, encoding, channels, rate, byte_rate, alignment, bits = struct.unpack_from("<IHHIIHH", header, 16)
    if (fmt_size != 16 or encoding != 1 or channels != 1 or bits not in (16, 24) or
        alignment != bits//8 or byte_rate != rate*alignment or not rate):
        raise ValueError("Unsupported PCM layout")
    actual = size-44
    if actual % alignment or size-8 > 0xffffffff:
        raise ValueError("Partial PCM sample or RIFF size overflow; do not silently truncate")
    with source.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(src, dst)
        dst.seek(4); dst.write(struct.pack("<I", size-8))
        dst.seek(40); dst.write(struct.pack("<I", actual))
    repaired = destination.read_bytes()
    if hashlib.sha256(source.read_bytes()).hexdigest() != original_hash:
        raise ValueError("Source changed during recovery")
    if repaired[44:] != source.read_bytes()[44:]:
        raise ValueError("PCM payload changed during recovery")
    with wave.open(str(destination), "rb") as wav:
        if wav.getnframes() != actual//alignment or len(wav.readframes(wav.getnframes()+1)) != actual:
            raise ValueError("Recovered WAV reader verification failed")
    return {"source": str(source), "destination": str(destination), "source_sha256": original_hash,
            "repaired_sha256": hashlib.sha256(repaired).hexdigest(), "sample_rate_hz": rate,
            "bits": bits, "old_declared_data_bytes": struct.unpack_from("<I", header, 40)[0],
            "physical_data_bytes": actual, "sample_frames": actual//alignment,
            "payload_sha256": hashlib.sha256(repaired[44:]).hexdigest(), "payload_unchanged": True,
            "source_unchanged": True, "valid_for_evaluation": False,
            "limitation": "Header recovery only; missing samples, frame CRCs and final session metadata are not reconstructed"}
