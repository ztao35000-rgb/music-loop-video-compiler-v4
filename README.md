# Music Loop Video Compiler V4

Termux + GitHub Actions edition. V4 is a separate project and does not modify the original V1–V3 files.

## Get the project

```bash
git clone https://github.com/ztao35000-rgb/music-loop-video-compiler-v4.git
cd music-loop-video-compiler-v4
```

Fork or clone the project into a repository you own before using Cloud Render; the token must be limited to that repository.

## Features

- Local rendering on Android/Termux using the V3 rendering engine.
- Cloud rendering on GitHub Actions for phones with limited CPU/RAM.
- Thai and multilingual font fallback, looping background video, cover artwork and progress bar inherited from V3.
- Fine-grained GitHub token is stored locally under `~/.config/music-loop-video-compiler-v4/config.json` with restrictive file permissions.
- Reset the locally stored key with `python launcher.py reset-key`.
- Cloud input and output bundles are encrypted with AES-256-GCM. The one-time decryption key is sent as a temporary GitHub Actions repository secret, then deleted after the run.
- GitHub's sealed-box secret encryption is performed with the Termux libsodium library.
- Temporary encrypted release and its tag are deleted after the run. The encrypted Actions artifact expires after one day.

## Requirements (Termux)

```bash
pkg update
pkg install python ffmpeg python-cryptography libsodium -y
python -m pip install -r requirements.txt
python launcher.py
```

## GitHub setup

1. Create a **Fine-grained personal access token** in GitHub.
2. Select **Only select repositories** and choose only this V4 repository.
3. Grant repository permissions:
   - **Contents: Read and write** (temporary encrypted release asset)
   - **Actions: Read and write** (workflow dispatch and artifact access)
   - **Secrets: Read and write** (temporary one-time encryption key)
   - Metadata is granted read-only automatically.
4. Run `python launcher.py`, choose Cloud Render, and enter `owner/repository` and the token when prompted.
5. The token is never committed, uploaded as a workflow input, or stored in the project folder. It is saved locally for reuse. Choose Reset GitHub Key to remove the local copy.

The project uses the system libsodium library directly for GitHub secret encryption; PyNaCl is not required.

The launcher does not create GitHub tokens. Create the fine-grained token yourself and restrict it to this repository. The GitHub token is a credential: never share it or add it to source files.

## Input file naming

Keep matching media files together, for example:

- `Song Name - Artist.m4a`
- `Song Name - Artist.mp4`
- `Song Name - Artist.png`

The scanner supports recursive folders and the formats handled by the V3 engine.

## Local vs Cloud

- Local: `python launcher.py local`
- Cloud: `python launcher.py cloud`
- Reset local key: `python launcher.py reset-key`

Cloud rendering runs on GitHub-hosted Ubuntu runners. GitHub Actions usage limits apply. Cloud input and output are encrypted while stored as public-repository release/artifact files, but repository workflow logs and GitHub account access should still be protected. Do not upload media you do not have permission to use.

## License

MIT. Keep the copyright and license notice when redistributing.
