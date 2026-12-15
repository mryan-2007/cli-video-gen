export const DEFAULT_VOICE = 'en-US-AndrewMultilingualNeural'
export const SAMPLE_VOICES = [DEFAULT_VOICE, 'en-US-EricNeural', 'en-GB-RyanNeural']

export function voiceOptions(env = process.env) {
  const voice = env.NARRATION_VOICE || DEFAULT_VOICE
  const rate = env.NARRATION_RATE || '+0%'
  const pitch = env.NARRATION_PITCH || '+0Hz'
  if (!/^[a-z]{2,3}-[A-Z]{2}-[\w-]+Neural$/.test(voice)) throw new Error('Use an Edge neural voice ID, for example en-US-AndrewMultilingualNeural.')
  if (!/^[+-]\d{1,2}%$/.test(rate) || Math.abs(Number.parseInt(rate)) > 30) throw new Error('Set NARRATION_RATE as a signed percentage between -30% and +30%.')
  if (!/^[+-]\d{1,2}Hz$/.test(pitch) || Math.abs(Number.parseInt(pitch)) > 35) throw new Error('Set NARRATION_PITCH as a signed frequency from -35Hz to +35Hz.')
  return { voice, rate, pitch }
}
