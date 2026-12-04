# Quiiks-Gestion

[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org)
[![discord.py](https://img.shields.io/badge/discord.py-2.3.2-5865F2)](https://discordpy.readthedocs.io)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> Un bot Discord pour gérer une communauté, de la modération aux niveaux XP en passant par les tickets.

[English](README.md) · **Français**

## Points forts

- Modération avec avertissements, timeouts, bans, verrouillage de salons et historique complet des sanctions
- Niveaux XP sur les messages et le vocal, avec classement et rôles de récompense
- Panels de tickets avec claim, transfert et transcriptions
- Logs par type d'événement, et protection du serveur qui restaure les modifications dangereuses
- Multi-serveurs : chaque serveur garde ses propres réglages
- Disponible en français et en anglais

## Présentation

Quiiks-Gestion est un bot Discord écrit en Python avec [discord.py](https://discordpy.readthedocs.io). Il utilise les slash commands et stocke la configuration de chaque serveur en JSON dans le dossier `data/`. Chaque fonctionnalité est une extension chargée au démarrage.

La liste complète des commandes est dans la [référence des commandes](docs/commandes.md).

### Auteur

Créé par [Quiiks](https://github.com/Quiiks).

## Utilisation

Une fois le bot sur ton serveur, les premières commandes à lancer sont :

```text
/language              choisir la langue du serveur
/logs                  choisir où envoyer chaque type de log
/ticket-manage-setup   créer un panel de tickets
/levels-enable         activer les niveaux XP
```

Lance `/help` dans Discord pour la liste complète.

## Installation

Il faut Python 3.8 ou plus récent et une application Discord avec un token de bot. Les dépendances épinglées ne s'installent pas encore sur Python 3.13.

```bash
git clone https://github.com/Quiiks/Quiiks-Gestion.git
cd Quiiks-Gestion
pip install -r requirements.txt
cp .env.example .env
python cay.py
```

Sous Windows, utilise `Copy-Item .env.example .env` à la place de `cp`.

Remplis `.env` avant de lancer le bot :

```env
DISCORD_TOKEN=ton_token_de_bot
MAIN_OWNER_ID=ton_id_discord
```

Ton application Discord doit avoir les intents privilégiés **Presence**, **Server Members** et **Message Content** activés, dans l'onglet Bot du portail développeur.

Avant d'utiliser le bot sur un autre serveur, remplace les IDs de salons vocaux par défaut dans `tempvc.py` (lignes 32 à 39), ou configure-les avec `/tempvc-config`.

## Documentation

- [Référence des commandes](docs/commandes.md)
- [English](README.md)

## Retours et contributions

Un bug ou une idée de fonctionnalité ? Ouvre une issue sur ce dépôt.

Les pull requests sont bienvenues. Garde les changements ciblés, et teste l'extension concernée avant de l'ouvrir.

## Licence

Distribué sous licence [MIT](LICENSE).
