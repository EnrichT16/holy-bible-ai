# Phase 3 status, 16 December 2026

Done in this change:
The study companion now runs on a free open model by default (Ollama and
Llama, the same brain as Oluchi Fire). The paid Claude route is kept but
used only if chosen on purpose. With no brain connected the guide says it
is resting.
A male or female reading voice is chosen in Settings and used everywhere
the app speaks.
The Rosary and Chaplet bead now lights up as you arrive and breathes
softly; with reduce motion on it shines without moving. Each bead is
still announced to screen readers.
Voice calls have an off switch that stays off until Anthony says yes, and
a free self-hosted route is written up in docs/VOICE-CALLS-FREE.md.
The subscription is designed as an option only and is switched off in
code (docs/SUBSCRIPTION-OPTION.md).

Open items:
Prayer intentions are protected by Row Level Security and Supabase's disk
encryption, but Supabase holds those keys. Encrypt intentions on the
phone before upload before the Circle opens to the public.
The public web preview: merging app changes to main publishes them to the
GitHub Pages preview automatically. Anthony's rule is that nothing goes
public until he says so.
The backend still lists a Supabase project in its defaults; that is
public by design, as before.
