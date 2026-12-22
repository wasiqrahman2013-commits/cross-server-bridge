# NexelMC DiscordSRV upgrade and recovery plan

## Current verified inventory

- Main FreeGameHost Paper server: Minecraft 1.21.11.
- DiscordSRV installed version recorded in the server audit: 1.30.5.
- A DiscordSRV global channel mapping exists, but its saved target is an old channel ID and startup logs previously showed DiscordSRV initialization failure.
- Account linking is disabled in the saved linking configuration.
- The saved group-role-sync configuration contains placeholder role IDs. Role sync is therefore not ready.
- The currently visible NexelMC Discord server has a text channel named `server-chat` (channel ID `1584499253907169290`) and a separate announcements channel. Do not assume the old mapping still exists.

## Target configuration

1. Keep DiscordSRV as the single owner of ordinary Minecraft ↔ Discord chat relay. Do not run a second relay for the same channel; duplicate bridges create loops and duplicate messages.
2. Map the Minecraft global channel to the confirmed NexelMC `server-chat` text channel by ID, after confirming the Discord bot can view and send messages there.
3. Keep staff/console channels out of public chat mappings.
4. Leave account linking disabled until the owner chooses the link workflow and its role policy.
5. Configure role synchronization only after the real role IDs and direction (Discord-to-Minecraft, Minecraft-to-Discord, or both) are confirmed. Never use placeholder IDs.
6. Use the least-privilege bot role. It needs access to the mapped channel and the specific DiscordSRV features enabled; do not grant Administrator as a shortcut.
7. Keep DiscordSRV's token in its private config or supported secret setting only. Never commit it to GitHub or paste it into chat.

## What must be inspected before changing production

The current host does not provide an approved external API/SFTP route. Use the FreeGameHost panel to download these files and attach them here:

- `logs/latest.log` (the complete latest startup, not a cropped screenshot)
- `plugins/DiscordSRV/config.yml`
- `plugins/DiscordSRV/linking.yml`
- `plugins/DiscordSRV/synchronization.yml` (if present)
- `plugins/DiscordSRV/console.yml` (if present)

Also include the exact DiscordSRV startup error and whether the bot is online in the Discord server.

## Acceptance tests

- DiscordSRV enables without an exception on Paper 1.21.11.
- A Minecraft test message appears once in the mapped Discord channel.
- A Discord test message appears once in Minecraft with the configured format.
- Messages from bot/webhook accounts are not relayed back into a loop.
- Staff/console channels are not exposed to public chat.
- Role sync is tested with one consenting test account before enabling broadly.
- Restarting the Minecraft server does not duplicate messages or lose the configured channel mapping.

## Rollback

Before editing, copy the existing DiscordSRV folder and latest.log from the panel. Change only the necessary mapping or permission settings. If startup fails, restore the previous config folder and restart from the panel. Do not delete plugin data or regenerate the whole configuration.
