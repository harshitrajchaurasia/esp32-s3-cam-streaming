# Making a release

What it takes to publish a new version, from the first step to the last. It takes about 20 minutes, mostly waiting.

A release has these files:

| File | Made by |
|---|---|
| `esp32-s3-cam-vX-full.bin`, `-update.bin` | `tools/make_release.py` on your computer |
| Programs for Windows, Linux and macOS, and the Python file | GitHub, with `.github/workflows/programs.yml` |
| `SHA256SUMS.txt` | GitHub, for all files together |

PyInstaller can only build for the system it runs on. That's why GitHub's Windows, Linux and Mac machines do that part. It's free for public repos.

You need `arduino-cli`, Python with `esptool`, a board, and the [GitHub CLI](https://cli.github.com/), logged in with `gh auth login`. The examples use version 1.1.0.

## 1. Set the version

Change `APP_VERSION` in `camera_app/camera_app.ino`, add a part to `CHANGELOG.md`, then:

```
git add -A
git commit -m "Version 1.1.0"
git push
```

## 2. Build the firmware

```
python tools/make_release.py <path to arduino-cli> release
```

It builds from the last commit, not from your folder, and stops if your Wi-Fi details or user name end up in a file.

## 3. Test it on a board

```
python tools/test_app.py <address of the camera> --device release/esp32-s3-cam-v1.1.0-update.bin
```

This installs the update file and tests the app, including the password and the update itself.

## 4. Make a draft

Nobody else can see a draft. Write what's new in `notes.md` first.

```
gh release create v1.1.0 --draft --target main --title "Camera app 1.1.0" --notes-file notes.md release/*.bin
```

## 5. Let GitHub build the programs

```
gh workflow run programs.yml -f tag=v1.1.0
gh run watch
```

It builds five programs, tests each one, and adds them to the draft with the checksums. If one test fails, nothing is added. Leave out `-f tag=...` to try the build without touching a release.

## 6. Publish

Look at the draft on GitHub, then:

```
gh release edit v1.1.0 --draft=false --latest
```

From now on "Install the camera app" in the desktop program uses this version.

## 7. Update the demo page

The install button on the demo page has its own copy of the firmware, because browsers can't load it from a release.

```
git worktree add ../site gh-pages
cd ../site
git pull
python build.py <path to camera_app> <path to esp32-s3-cam-v1.1.0-full.bin>
git add -A
git commit -m "Version 1.1.0"
git push
```

## Building a program on your own computer

For your own system only:

```
python -m pip install -r tools/requirements.txt pyinstaller
pyinstaller --onefile --name esp32-s3-cam --collect-all esptool tools/camera.py
python tools/test_camera_tool.py dist/esp32-s3-cam
```

The program is then in `dist/`.
