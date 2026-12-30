"""WAV checkpoints, interruption finalization and copy-only recovery regressions (MIT)."""
import hashlib
import io
import json
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import wave
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
from openfault.wav import CheckpointWav, repair_pcm_wav
DEMO=Path(sys.argv[1]);sys.argv=sys.argv[:1]


class WavRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)

    def tearDown(self):self.temp.cleanup()

    def test_lengths_visible_before_close(self):
        path=self.path/'live.wav';writer=CheckpointWav(path,24,15957)
        try:
            writer.writeframesraw(b'\x12\x34\x56'*1024)
            writer.writeframesraw(b'\x78\x56\x34'*1024)
            with wave.open(str(path)) as reader:
                self.assertEqual(reader.getnframes(),2048)
                self.assertEqual(len(reader.readframes(4096)),6144)
        finally:writer.close()

    def test_short_write_aborts_before_another_frame_can_be_appended(self):
        path=self.path/'short.wav';writer=CheckpointWav(path,24,15957)
        class ShortWrite:
            def write(self,data):
                return writer.file.write(data[:-3] if len(data)>100 else data)
            def __getattr__(self,name):return getattr(writer.file,name)
        writer.wav._file=ShortWrite() # Fault injection: wave ignores this short count.
        try:
            with self.assertRaisesRegex(OSError,'Short/misaligned WAV write'):
                writer.writeframesraw(b'\x01\x02\x03'*1024)
            with self.assertRaisesRegex(OSError,'stopped after'):
                writer.writeframesraw(b'\x04\x05\x06'*1024)
        finally:writer.close()
        with wave.open(str(path)) as reader:self.assertEqual(reader.getnframes(),1023)

    def test_close_preserves_first_error_and_still_closes_file(self):
        writer=CheckpointWav(self.path/'close-error.wav',24,15957)
        writer.writeframesraw(b'\x01\x02\x03'*1024)
        real_close=writer.wav.close;original=OSError('first close error')
        def failed_close():
            real_close()
            raise original
        with mock.patch.object(writer.wav,'close',side_effect=failed_close), \
             mock.patch.object(writer,'_finalize_lengths',side_effect=ValueError('secondary header error')):
            with self.assertRaises(OSError) as caught:writer.close()
        self.assertIs(caught.exception,original)
        self.assertTrue(writer.file.closed)

    def child_capture(self, mode):
        binary=self.path/'input.bin';binary.write_bytes(subprocess.check_output([str(DEMO),'--raw']))
        code=r'''
from pathlib import Path
import os,sys,time
sys.path.insert(0,sys.argv[1])
from openfault.raw import read_frames,capture
from openfault.wav import finalize_on_sigterm
path=Path(sys.argv[2]);mode=sys.argv[3]
frames=list(read_frames((path/'input.bin').open('rb').read))
def interrupted_frames():
    yield from frames[:5]
    (path/'ready').write_text('two complete audio/feature pairs')
    if mode=='abrupt':os._exit(7)
    while True:time.sleep(.05)
with finalize_on_sigterm():
    capture(interrupted_frames(),path/'capture',{'raw_capture':True,'schema_version':2},'synthetic')
'''
        child=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'host'),str(self.path),mode],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        deadline=time.monotonic()+8
        while not (self.path/'ready').exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.01)
        self.assertTrue((self.path/'ready').exists(),'child did not reach checkpoint')
        if mode=='term':child.send_signal(signal.SIGTERM)
        elif mode=='int':child.send_signal(signal.SIGINT)
        try:child.communicate(timeout=8)
        finally:
            if child.poll() is None:child.kill();child.communicate()
        return child.returncode

    def test_abrupt_exit_keeps_last_checkpoint_header_and_payload(self):
        self.assertEqual(self.child_capture('abrupt'),7)
        with wave.open(str(self.path/'capture/audio.wav')) as reader:
            self.assertEqual(reader.getnframes(),2048)
            self.assertEqual(len(reader.readframes(4096)),6144)
        self.assertFalse((self.path/'capture/session.json').exists())

    def test_sigterm_finalizes_invalid_session_and_wav(self):
        self.assertNotEqual(self.child_capture('term'),0)
        summary=json.loads((self.path/'capture/session.json').read_text())
        self.assertFalse(summary['complete'] or summary['valid_for_evaluation'])
        self.assertIn('SIGTERM',summary['error'])
        with wave.open(str(self.path/'capture/audio.wav')) as reader:self.assertEqual(reader.getnframes(),2048)

    def test_sigint_finalizes_invalid_session_and_wav(self):
        self.assertNotEqual(self.child_capture('int'),0)
        summary=json.loads((self.path/'capture/session.json').read_text())
        self.assertFalse(summary['complete'] or summary['valid_for_evaluation'])
        self.assertEqual(summary['wav_sample_frames'],2048)
        with wave.open(str(self.path/'capture/audio.wav')) as reader:self.assertEqual(reader.getnframes(),2048)

    def test_finalization_uses_physical_bytes_if_python_counter_was_interrupted(self):
        path=self.path/'counter-interrupt.wav';writer=CheckpointWav(path,24,15957)
        writer.writeframesraw(b'\x01\x02\x03'*1024)
        # Simulate completed OS payload write before the wave counter advances.
        writer.file.seek(0,2);writer.file.write(b'\x04\x05\x06'*1024)
        writer.close()
        with wave.open(str(path)) as reader:self.assertEqual(reader.getnframes(),2048)

    def test_repair_preserves_source_and_payload_and_refuses_overwrite(self):
        source=self.path/'stale.wav';writer=CheckpointWav(source,24,15957)
        writer.writeframesraw(b'\x01\x02\x03'*2048);writer.close()
        with source.open('r+b') as stream:
            stream.seek(4);stream.write(struct.pack('<I',36+3072))
            stream.seek(40);stream.write(struct.pack('<I',3072))
        original=source.read_bytes();target=self.path/'repaired.wav'
        report=repair_pcm_wav(source,target)
        self.assertEqual(source.read_bytes(),original)
        self.assertEqual(target.read_bytes()[44:],original[44:])
        self.assertEqual(report['sample_frames'],2048)
        self.assertFalse(report['valid_for_evaluation'])
        with self.assertRaises(FileExistsError):repair_pcm_wav(source,target)

    def test_partial_sample_is_not_silently_truncated(self):
        source=self.path/'partial.wav';writer=CheckpointWav(source,24,15957)
        writer.writeframesraw(b'\x01\x02\x03'*1024);writer.close()
        with source.open('ab') as stream:stream.write(b'x')
        with self.assertRaisesRegex(ValueError,'Partial PCM sample'):
            repair_pcm_wav(source,self.path/'bad-repair.wav')


if __name__=='__main__':unittest.main()
