# tools/

Mis de côté, pas utilisé par le bot (`cay.py` ne charge rien d'ici).

- `unused/` : anciens modules retirés du bot (doublons ou fonctions jamais chargées).
  - `ban`, `kick`, `unban`, `clear`, `nick`, `ping`, `utility_commands` : remplacés par `moderation_advanced`, `message_cleanup`, `userinfo`, `cay.py`.
  - `booster_system`, `pinmsg`, `membercount`, `staff_system`, `role`, `mention_role`, `mentionrole` : sans équivalent, à réactiver si besoin.
  - `unban`, `role`, `mention_role`, `ping` : versions bilingues `pick()` (avant la migration JSON).
- `dev/` : scripts de conversion, de scan et de test utilisés pendant la migration FR/EN (`convert_one.py`, `scan_en.py`, `test_*.py`, `fix2/`).
