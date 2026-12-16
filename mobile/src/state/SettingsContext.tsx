import { createContext, useContext, useEffect, useMemo, useState, ReactNode } from 'react';
import { getPref, setPref } from '@/lib/storage';
import { setVoiceGender, VoiceGender } from '@/lib/speech';

/**
 * App preferences beyond version and theme: Scripture text size, and the
 * reading voice (male or female) used everywhere the app speaks.
 * Persisted so the reader opens the way the reader left it.
 */

export const TEXT_SIZES = [
  { key: 'compact', label: 'Compact', scale: 0.88 },
  { key: 'serene', label: 'Serene', scale: 1.0 },
  { key: 'large', label: 'Large', scale: 1.15 },
  { key: 'grand', label: 'Grand', scale: 1.32 },
] as const;

export type TextSizeKey = (typeof TEXT_SIZES)[number]['key'];

interface SettingsState {
  textSize: TextSizeKey;
  textScale: number;
  setTextSize: (key: TextSizeKey) => void;
  voiceGender: VoiceGender;
  setVoice: (g: VoiceGender) => void;
}

const Ctx = createContext<SettingsState | null>(null);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [textSize, setTextSizeState] = useState<TextSizeKey>('serene');
  const [voiceGender, setVoiceState] = useState<VoiceGender>('female');

  useEffect(() => {
    getPref('textSize').then((v) => {
      if (v && TEXT_SIZES.some((t) => t.key === v)) setTextSizeState(v as TextSizeKey);
    });
    getPref('voiceGender').then((v) => {
      const g: VoiceGender = v === 'male' ? 'male' : 'female';
      setVoiceState(g);
      setVoiceGender(g);
    });
  }, []);

  const value = useMemo<SettingsState>(() => {
    const entry = TEXT_SIZES.find((t) => t.key === textSize) ?? TEXT_SIZES[1];
    return {
      textSize,
      textScale: entry.scale,
      setTextSize: (key: TextSizeKey) => {
        setTextSizeState(key);
        setPref('textSize', key);
      },
      voiceGender,
      setVoice: (g: VoiceGender) => {
        setVoiceState(g);
        setVoiceGender(g);
        setPref('voiceGender', g);
      },
    };
  }, [textSize, voiceGender]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useSettings(): SettingsState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error('useSettings must be used within SettingsProvider');
  return ctx;
}
