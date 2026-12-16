/**
 * One place for every spoken word in the app, so the person's choice of
 * a male or female voice (Anthony's standing rule, 16 December 2026)
 * reaches the Bible reader, Listen, the guides and the guided prayers.
 *
 * The voices are the free ones already on the phone or in the browser.
 * Phones do not label voices by gender, so the choice is matched by the
 * voice's name; when no match is found the device's own default speaks,
 * so a prayer is never silenced by a missing voice.
 */
import * as Speech from 'expo-speech';

export type VoiceGender = 'female' | 'male';

let chosen: VoiceGender = 'female';
let cachedVoiceId: string | undefined;
let resolved = false;
let pending: Promise<string | undefined> | null = null;

const FEMALE = [
  'female', 'woman', 'samantha', 'karen', 'moira', 'tessa', 'serena', 'martha', 'kate',
  'fiona', 'victoria', 'allison', 'ava', 'susan', 'zira', 'hazel', 'libby', 'sonia',
  'aria', 'jenny', 'catherine', 'stephanie', 'emma', 'amy', 'joanna', 'salli',
  // Android Google voices
  'en-gb-x-gba', 'en-gb-x-gbc', 'en-gb-x-gbg', 'en-us-x-tpc', 'en-us-x-tpf', 'en-us-x-sfg', 'en-us-x-iob', 'en-us-x-iog',
];
const MALE = [
  ' male', 'man', 'daniel', 'arthur', 'oliver', 'alex', 'fred', 'aaron', 'tom', 'rishi',
  'gordon', 'lee', 'david', 'mark', 'george', 'ryan', 'guy', 'brian', 'matthew', 'thomas',
  'en-gb-x-gbb', 'en-gb-x-gbd', 'en-gb-x-rjs', 'en-us-x-tpd', 'en-us-x-iol', 'en-us-x-iom',
];

function matches(v: { name?: string; identifier?: string }, list: string[]): boolean {
  const hay = ` ${(v.name ?? '').toLowerCase()} ${(v.identifier ?? '').toLowerCase()}`;
  return list.some((w) => hay.includes(w));
}

/** Pure so it can be tested: picks the best English voice for a gender. */
export function pickVoice(
  voices: { identifier: string; name?: string; language?: string; quality?: string }[],
  gender: VoiceGender,
): string | undefined {
  const english = voices.filter((v) => (v.language ?? '').toLowerCase().startsWith('en'));
  const pool = english.length ? english : voices;
  const want = gender === 'female' ? FEMALE : MALE;
  const avoid = gender === 'female' ? MALE : FEMALE;
  // "female" contains "male", so a female-named voice never counts as male.
  const hits = pool.filter((v) => matches(v, want) && !(gender === 'male' && matches(v, FEMALE)));
  const clean = hits.filter((v) => gender === 'female' || !matches(v, avoid));
  const list = clean.length ? clean : hits;
  const gb = list.find((v) => (v.language ?? '').toLowerCase().startsWith('en-gb'));
  const enhanced = list.find((v) => v.quality === 'Enhanced');
  return (enhanced ?? gb ?? list[0])?.identifier;
}

// One shared lookup, so two utterances queued together keep their order.
function resolveVoice(): Promise<string | undefined> {
  if (resolved) return Promise.resolve(cachedVoiceId);
  if (pending) return pending;
  const forGender = chosen;
  pending = Speech.getAvailableVoicesAsync()
    .then((voices) => pickVoice(voices as any, forGender))
    .catch(() => undefined)
    .then((id) => {
      pending = null;
      if (forGender === chosen) {
        cachedVoiceId = id;
        resolved = true;
      }
      return id;
    });
  return pending;
}

export function setVoiceGender(g: VoiceGender): void {
  if (g !== chosen) {
    chosen = g;
    resolved = false;
    pending = null;
    cachedVoiceId = undefined;
  }
  // Warm the choice so the next prayer starts without delay.
  void resolveVoice();
}

export function getVoiceGender(): VoiceGender {
  return chosen;
}

/** Speak with the chosen voice. Same options as expo-speech. */
export function speak(text: string, options: Speech.SpeechOptions = {}): void {
  if (resolved) {
    Speech.speak(text, { ...options, voice: options.voice ?? cachedVoiceId });
    return;
  }
  // First words of the session: find the voice, then speak in order.
  resolveVoice().then((id) => Speech.speak(text, { ...options, voice: options.voice ?? id }));
}

export const stop = Speech.stop;
