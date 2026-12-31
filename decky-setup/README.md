# Decky setup

The Decky plugins and themes used on this device, for setting it up again after a wipe. Decky Loader has no backup of its own.

1. Install [Decky Loader](https://decky.xyz).
2. Install these from the Decky store:
   - Animation Changer
   - CSS Loader
   - Dimmer Deck
   - MagicPods
   - ProtonDB Badges
   - SteamGridDB
3. Install these themes from CSS Loader's own store:
   - Full Suspend
   - Round
4. Copy the list of GitHub repos, then install [Release Updater](../release-updater/):

   ```bash
   mkdir -p ~/homebrew/settings/release-updater
   cp repos.txt ~/homebrew/settings/release-updater/
   ../release-updater/install.sh
   ```

5. Open Release Updater. Everything in [repos.txt](repos.txt) shows up there. Open each one and choose **Install**.

6. Install [Vibration](../vibration/) with its own `install.sh`.

Plugin settings live in `~/homebrew/settings`. Back up that folder to keep them too.
