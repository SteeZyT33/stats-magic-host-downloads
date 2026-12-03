# Stats Magic Host downloads

[![Current version](https://img.shields.io/github/v/release/SteeZyT33/stats-magic-host-downloads?display_name=tag&label=current%20version)](https://github.com/SteeZyT33/stats-magic-host-downloads/releases/latest)

Public distribution of Stats Magic Host by Amara’s Lab. This repository contains the download page, installation instructions, and release assets. It does not contain the Stats Magic application source.

## Windows

Download [the latest sm-host for Windows](https://github.com/SteeZyT33/stats-magic-host-downloads/releases/latest/download/sm-host-windows-amd64.zip) ([release notes](https://github.com/SteeZyT33/stats-magic-host-downloads/releases/latest)), extract the ZIP, and run `sm-host.exe`. Keep the `_internal` directory beside the executable. Follow the prompts and pair using the code from your Stats Magic website.

The package is unsigned. Windows may show a SmartScreen warning.

## Linux (x86_64)

Stats Magic Host + SM² installs from the signed apt repository (served from [stats-magic-apt](https://github.com/SteeZyT33/stats-magic-apt)):

```
wget -qO- https://steezyt33.github.io/stats-magic-apt/setup.sh | sudo sh
```

Then pair with `sudo sm2-setup pair` and open SM² with `sm2`. `sudo apt upgrade` keeps it up to date.

The older host-only build: download [the latest sm-host for Linux](https://github.com/SteeZyT33/stats-magic-host-downloads/releases/latest/download/sm-host-linux-amd64.tar.gz), then run `tar -xzf sm-host-linux-amd64.tar.gz` and start `./sm-host` from the extracted folder. Pair using the code from your Stats Magic website. Linux packages are included from v1.13.4 onward.

## Integrity

Each release includes SHA256SUMS. On Windows, compare it with `Get-FileHash .\sm-host-windows-amd64.zip -Algorithm SHA256` in PowerShell. On Linux, run `sha256sum -c SHA256SUMS --ignore-missing` in the download folder.

## Plugins

`plugins/catalog.json` lists the Metamod:Source, CounterStrikeSharp, MultiAddonManager and MatchZy release each Stats Magic Host installs, with a SHA-256 for every download. Hosts check it once an hour and use it only when `plugins/catalog.json.sig` is a valid Ed25519 signature from the key built into sm-host and the `serial` is higher than the last list they used.

To publish a plugin update: change the version, URL and SHA-256, raise `serial` by one, and merge to main. The Sign plugin list workflow waits for the owner's approval, signs the list with the `PLUGIN_SIGNING_KEY` secret of the `plugin-signing` environment, commits the `.sig`, and rebuilds the site. Until the new signature is published, hosts keep the list they have.

The Watch upstream releases workflow checks every hour (and from its Run workflow button) for a newer release of those four plugins (stable only, except Metamod 2.0, which upstream publishes only as pre-releases). It keeps one open issue per plugin, labelled `upstream-release`, with both SHA-256 values and the catalog entry ready to paste. It never edits, merges or signs the list. GitHub turns off a scheduled workflow after 60 days without a commit to this repository; re-enable it on the Actions tab if that happens.

## Maintainers

Only publish reviewed release packages and public documentation here. Never upload device.json, credentials, local state, private logs, or a checkout of the application repository. Do not overwrite existing release assets: publish a new version for changes.

Releases are published here automatically by the CS2-Stats-Magic release workflow. index.html links to the latest release and reads its version, sizes and checksums from the GitHub API, so it needs no edit per release. latest.json is not updated automatically. The website is served by GitHub Pages from main at the repository root. Custom domain target: downloads.amaras-lab.com. DNS CNAME target: SteeZyT33.github.io.
