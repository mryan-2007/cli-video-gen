import { execFileSync } from 'node:child_process'
import { formatFor, MOVIE } from './formats.mjs'
import { DURATION } from '../src/engine/timeline.js'

const mode = process.argv[2] ?? 'preview'
const { width, height, fps } = formatFor(mode)
const probe = JSON.parse(execFileSync('ffprobe', [
  '-v', 'error', '-show_streams', '-show_format', '-of', 'json', MOVIE
], { encoding: 'utf8' }))

const video = probe.streams.find(stream => stream.codec_type === 'video')
const audio = probe.streams.find(stream => stream.codec_type === 'audio')
const [rate, scale] = (video?.avg_frame_rate ?? '0/1').split('/').map(Number)
const durationMatches = stream => Math.abs(Number(stream?.duration) - DURATION) < 0.001
const valid = video?.codec_name === 'h264' && video.pix_fmt === 'yuv420p'
  && video.width === width && video.height === height && video.sample_aspect_ratio === '1:1'
  && rate / scale === fps && Number(video.nb_frames) === DURATION * fps
  && (video.side_data_list ?? []).every(entry => !entry.rotation)
  && audio?.codec_name === 'aac' && audio.channels === 2 && Number(audio.sample_rate) === 48000
  && durationMatches(video) && durationMatches(audio) && durationMatches(probe.format)
  && probe.format.format_name.split(',').includes('mp4')

if (!valid) throw new Error(`Unexpected ${mode} MP4 metadata:\n${JSON.stringify(probe, null, 2)}`)
console.log(`Validated ${DURATION}s MP4, ${width}x${height} at ${fps} FPS, H.264/yuv420p and stereo AAC.`)
