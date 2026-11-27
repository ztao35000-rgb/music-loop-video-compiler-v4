# Music Loop Video Compiler V4

Termux + GitHub Actions edition. V4 is a separate project and does not modify the original V1–V3 files.

## Features

- Local rendering on Android/Termux using the V3 rendering engine.
- Cloud rendering on GitHub Actions for phones with limited CPU/RAM.
- Thai and multilingual font fallback, looping background video, cover artwork and progress bar are inherited from the V3 engine.
- GitHub Fine-grained Personal Access Token is stored locally under `~/.config/music-loop-video-compiler-v4/config.json` with restrictive file permissions.
- Reset the locally stored key with `python launcher.py reset-key`.
- Input media is uploaded as a temporary prerelease asset; rendered MP4 files are returned as a GitHub Actions artifact and downloaded to `output/`.

## Requirements (Termux)

```bash
pkg update
pkg install python ffmpeg -y
python -m pip install -r requirements.txt
python launcher.py
```

## GitHub setup

1. Create a **public** repository for this project and push the complete V4 folder to its default branch.
2. In GitHub, create a **Fine-grained personal access token**.
3. Select **Only select repositories** and choose only this V4 repository.
4. Grant repository permissions:
   - **Contents: Read and write** (temporary release input asset)
   - **Actions: Read and write** (dispatch workflow and download artifacts)
   - Metadata is granted read-only automatically.
5. Run `python launcher.py`, choose Cloud Render, and enter `owner/repository` and the token when prompted.
6. The token is never written into the project folder, committed, or sent as a workflow input. It is saved locally for reuse. Choose Reset GitHub Key to remove the local copy.

The launcher does not create or mint GitHub tokens. Create the fine-grained token in GitHub yourself and keep it private.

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

Cloud rendering runs on GitHub-hosted Ubuntu runners. GitHub Actions usage limits and artifact retention apply. Do not upload media you do not have permission to use.

## License

MIT. Keep the copyright and license notice when redistributing.
