# Prayer Circle voice calls, the free route

Written 16 December 2026. Nothing here is switched on.

## The plan

LiveKit's server is open source under the Apache 2.0 licence, so it can be
run on our own machine with no LiveKit account and no bill. The free home
for it is the Oracle Always Free server already planned for Oluchi Fire's
brain (an ARM machine with 4 cores and 24 GB of memory). LiveKit publishes
an ARM build.

The app and backend already speak LiveKit, so nothing in the app changes.
The backend only needs three values pointing at our own server, plus the
switch:

| Key | Value |
|---|---|
| `LIVEKIT_URL` | `wss://calls.<our domain>` |
| `LIVEKIT_API_KEY` | made up by us in livekit.yaml |
| `LIVEKIT_API_SECRET` | made up by us in livekit.yaml, kept only on the two servers |
| `HOLYBIBLE_VOICE_CALLS` | `on`, only after Anthony says yes |

## Steps, when Anthony says yes

1. On the Oracle server, install LiveKit server with its official install
   script and write a livekit.yaml with one key pair.
2. Open the ports LiveKit needs in Oracle's security list: 7880 for the
   signal (behind HTTPS), 7881 TCP and a UDP range (for example 50000 to
   50100) for the audio itself.
3. Give it a name such as calls.<domain> with a free certificate, using
   LiveKit's built-in TURN and Let's Encrypt support.
4. Put the three values on the backend and set the switch to on.
5. Check `/api/health` shows `"voice_configured": true`, then ring a test
   call between two phones.

## Privacy

Calls are encrypted in transit (DTLS-SRTP). Because the server is ours,
no outside company can listen. LiveKit also supports end-to-end
encryption between the phones; turning that on is the next step before
the Circle opens to the public.

## Limits to be honest about

A free Oracle machine handles a small community's audio calls well
(four people per call is the app's limit). If the Circle grows large, a
paid server may be needed later, and that would come to Anthony first.
Oracle's free machines can be hard to get in busy regions; that is
already on Yvette's list.
