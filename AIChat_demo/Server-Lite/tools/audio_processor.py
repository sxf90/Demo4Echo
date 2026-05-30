import struct
import ctypes
import ctypes.util
from tools.logger import logger

SAMPLE_RATE = 16000
CHANNELS = 1
FRAME_DURATION_MS = 40

# Load libopus
_opus_lib_path = ctypes.util.find_library('opus')
if _opus_lib_path:
    _opus = ctypes.cdll.LoadLibrary(_opus_lib_path)
else:
    _opus = ctypes.cdll.LoadLibrary('libopus.so.0')

# Set function signatures
_opus.opus_decoder_create.restype = ctypes.c_void_p
_opus.opus_decoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]

_opus.opus_decode.restype = ctypes.c_int
_opus.opus_decode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32,
                              ctypes.POINTER(ctypes.c_int16), ctypes.c_int, ctypes.c_int]

_opus.opus_encoder_create.restype = ctypes.c_void_p
_opus.opus_encoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]

_opus.opus_encode.restype = ctypes.c_int32
_opus.opus_encode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int16), ctypes.c_int,
                              ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32]


class OpusDecoderWrapper:
    def __init__(self, sample_rate, channels, frame_size):
        self.frame_size = frame_size
        self.channels = channels
        err = ctypes.c_int(0)
        self._dec = _opus.opus_decoder_create(sample_rate, channels, ctypes.byref(err))
        if err.value != 0 or not self._dec:
            raise RuntimeError(f"opus_decoder_create failed: {err.value}")

    def decode(self, opus_data):
        opus_len = len(opus_data)
        opus_buf = (ctypes.c_ubyte * opus_len)(*opus_data)
        pcm_buf = (ctypes.c_int16 * (self.frame_size * self.channels))()

        samples = _opus.opus_decode(self._dec, opus_buf, opus_len,
                                    pcm_buf, self.frame_size, 0)
        if samples < 0:
            logger.error(f"opus_decode error: {samples}")
            return b'\x00' * (self.frame_size * 2 * self.channels)
        return bytes(pcm_buf)[:samples * 2 * self.channels]

    def __del__(self):
        if hasattr(self, '_dec') and self._dec:
            _opus.opus_decoder_destroy(ctypes.c_void_p(self._dec))


class OpusEncoderWrapper:
    def __init__(self, sample_rate, channels, frame_size):
        self.frame_size = frame_size
        self.channels = channels
        err = ctypes.c_int(0)
        # 2048 = OPUS_APPLICATION_VOIP
        self._enc = _opus.opus_encoder_create(sample_rate, channels, 2048, ctypes.byref(err))
        if err.value != 0 or not self._enc:
            raise RuntimeError(f"opus_encoder_create failed: {err.value}")

    def encode(self, pcm_data):
        frame_bytes = self.frame_size * 2 * self.channels
        pcm_buf = (ctypes.c_int16 * (self.frame_size * self.channels)).from_buffer_copy(
            pcm_data[:frame_bytes]
        )
        out_buf = (ctypes.c_ubyte * 4000)()
        nbytes = _opus.opus_encode(self._enc, pcm_buf, self.frame_size, out_buf, 4000)
        if nbytes < 0:
            logger.error(f"opus_encode error: {nbytes}")
            return b''
        return bytes(out_buf)[:nbytes]

    def __del__(self):
        if hasattr(self, '_enc') and self._enc:
            _opus.opus_encoder_destroy(ctypes.c_void_p(self._enc))


class AudioProcessor:
    HEADER_FORMAT = "!HHI"
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

    def __init__(self, sample_rate=SAMPLE_RATE, channels=CHANNELS, frame_duration_ms=FRAME_DURATION_MS):
        self.sample_rate = sample_rate
        self.channels = channels
        self.frame_duration_ms = frame_duration_ms
        self.frame_size = sample_rate // 1000 * frame_duration_ms

        self.encoder = OpusEncoderWrapper(sample_rate, channels, self.frame_size)
        self.decoder = OpusDecoderWrapper(sample_rate, channels, self.frame_size)

    def pack_bin_frame(self, version, type, payload):
        header = struct.pack(self.HEADER_FORMAT, version, type, len(payload))
        return header + payload

    def unpack_bin_frame(self, data):
        if len(data) < self.HEADER_SIZE:
            return None
        version, type, payload_size = struct.unpack(self.HEADER_FORMAT, data[:self.HEADER_SIZE])
        if len(data) < self.HEADER_SIZE + payload_size:
            return None
        payload = data[self.HEADER_SIZE:self.HEADER_SIZE + payload_size]
        return (version, type, payload)

    def encode_audio(self, pcm_data):
        """Encode PCM bytes to Opus."""
        frame_bytes = self.frame_size * 2 * self.channels
        full_frames = len(pcm_data) // frame_bytes
        if full_frames == 0:
            return None
        opus_data = b''
        for i in range(full_frames):
            frame = pcm_data[i * frame_bytes:(i + 1) * frame_bytes]
            encoded = self.encoder.encode(frame)
            opus_data += encoded
        return opus_data

    def decode_audio(self, opus_data):
        """Decode a single Opus frame to PCM bytes."""
        return self.decoder.decode(opus_data)
