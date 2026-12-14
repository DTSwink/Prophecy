"""Minimal Audio2Face-3D hosted-API client (stdlib audio, JSON out). Based on NVIDIA's nim_a2f_3d_client sample (Apache-2.0).
usage: python a2f_run.py <wav> <config.json> <function-id> <out.json>   (API key from env NVIDIA_API_KEY)"""
import sys, os, json, wave, asyncio
try: import audioop
except ImportError: audioop = None  # py3.13+: input must already be 16-bit mono
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pylib'))
import grpc
from nvidia_ace.a2f.v1_pb2 import AudioWithEmotion, EmotionPostProcessingParameters, FaceParameters, BlendShapeParameters
from nvidia_ace.audio.v1_pb2 import AudioHeader
from nvidia_ace.services.a2f_controller.v1_pb2_grpc import A2FControllerServiceStub
from nvidia_ace.controller.v1_pb2 import AudioStream, AudioStreamHeader
from nvidia_ace.emotion_with_timecode.v1_pb2 import EmotionWithTimeCode
from nvidia_ace.emotion_aggregate.v1_pb2 import EmotionAggregate

wav, cfg_path, fid, out_path = sys.argv[1:5]
key = os.environ.get('NVIDIA_API_KEY', '')
if not key: sys.exit('NVIDIA_API_KEY missing')
cfg = json.load(open(cfg_path))
w = wave.open(wav); sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth(); pcm = w.readframes(w.getnframes())
if ch == 2: pcm = audioop.tomono(pcm, sw, 0.5, 0.5)
if sw != 2: pcm = audioop.lin2lin(pcm, sw, 2)
if sr != 16000 and audioop: pcm, _ = audioop.ratecv(pcm, 2, 1, sr, 16000, None); sr = 16000

async def main():
    md = [('function-id', fid), ('authorization', 'Bearer ' + key)]
    creds = grpc.composite_channel_credentials(grpc.ssl_channel_credentials(),
                                               grpc.metadata_call_credentials(lambda ctx, cb: cb(md, None)))
    async with grpc.aio.secure_channel('grpc.nvcf.nvidia.com:443', creds) as ch_:
        stream = A2FControllerServiceStub(ch_).ProcessAudioStream()
        hdr = AudioStream(audio_stream_header=AudioStreamHeader(
            audio_header=AudioHeader(samples_per_second=sr, bits_per_sample=16, channel_count=1, audio_format=AudioHeader.AUDIO_FORMAT_PCM),
            emotion_post_processing_params=EmotionPostProcessingParameters(**cfg['post_processing_parameters']),
            face_params=FaceParameters(float_params=cfg['face_parameters']),
            blendshape_params=BlendShapeParameters(bs_weight_multipliers=cfg['blendshape_parameters']['multipliers'],
                                                   bs_weight_offsets=cfg['blendshape_parameters']['offsets'])))
        async def writer():
            await stream.write(hdr)
            step = sr * 2
            for i in range(0, len(pcm), step):
                kw = {'audio_buffer': pcm[i:i + step]}
                if i == 0:
                    kw['emotions'] = [EmotionWithTimeCode(emotion=v['emotions'], time_code=v['time_code'])
                                      for v in cfg['emotion_with_timecode_list'].values()]
                await stream.write(AudioStream(audio_with_emotion=AudioWithEmotion(**kw)))
            await stream.write(AudioStream(end_of_audio=AudioStream.EndOfAudio()))
        wt = asyncio.create_task(writer())
        names, frames, emo, status = [], [], [], []
        while True:
            m = await stream.read()
            if m == grpc.aio.EOF: break
            if m.HasField('animation_data_stream_header'):
                names = list(m.animation_data_stream_header.skel_animation_header.blend_shapes)
            elif m.HasField('animation_data'):
                ad = m.animation_data
                for b in ad.skel_animation.blend_shape_weights:
                    frames.append([b.time_code, list(b.values)])
                agg = EmotionAggregate()
                if 'emotion_aggregate' in ad.metadata and ad.metadata['emotion_aggregate'].Unpack(agg):
                    for e in agg.a2f_smoothed_output: emo.append([e.time_code, dict(e.emotion)])
            elif m.HasField('status'):
                status.append([m.status.code, m.status.message])
        await wt
    json.dump({'names': names, 'frames': frames, 'emotions': emo, 'status': status}, open(out_path, 'w'))
    print(os.path.basename(wav), len(frames), 'frames', status)

asyncio.run(main())
