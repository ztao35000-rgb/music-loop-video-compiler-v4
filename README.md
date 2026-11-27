# Music Loop Video Compiler V4

Termux + GitHub Actions edition. V4 is a separate project and does not modify the original V1–V3 files.

## Use your own GitHub Fork (required for Cloud Render)

1. Open the source project: https://github.com/ztao35000-rgb/music-loop-video-compiler-v4
2. Press **Fork** and create a copy under your own GitHub account. The compiler does not create repositories.
3. In the Fork, open **Actions** and enable workflows if GitHub asks.
4. Clone your Fork to Termux (replace YOUR_USERNAME with your GitHub username):

    git clone https://github.com/YOUR_USERNAME/music-loop-video-compiler-v4.git
    cd music-loop-video-compiler-v4

5. Run the compiler. Cloud Render asks for YOUR_USERNAME/music-loop-video-compiler-v4 and a fine-grained token scoped only to that Fork.

The installer downloads the public source as a template, but each Cloud Render release, secret, workflow dispatch, run and artifact is created/read in your Fork. It never creates a GitHub repository for you.

## Features

- Local rendering on Android/Termux using the V3 rendering engine.
- Cloud rendering on GitHub Actions for phones with limited CPU/RAM.
- Automatically downloads the encrypted GitHub Actions artifact after a successful run, decrypts it on the phone, and restores the rendered MP4 files under output/cloud-render-<run-id>/.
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
2. Select **Only select repositories** and choose only your Fork (YOUR_USERNAME/music-loop-video-compiler-v4).
3. Grant repository permissions:
   - **Contents: Read and write** (temporary encrypted release asset)
   - **Actions: Read and write** (workflow dispatch and artifact access)
   - **Secrets: Read and write** (temporary one-time encryption key)
   - Metadata is granted read-only automatically.
4. Run `python launcher.py`, choose Cloud Render, and enter your Fork owner/repository and token when prompted.
5. The token is never committed, uploaded as a workflow input, or stored in the project folder. It is saved locally for reuse. Choose Reset GitHub Key to remove the local copy.

The project uses the system libsodium library directly for GitHub secret encryption; PyNaCl is not required.

The launcher does not create GitHub repositories or tokens. Fork the source project first, then create the fine-grained token and restrict it to your Fork. The GitHub token is a credential: never share it or add it to source files.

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
