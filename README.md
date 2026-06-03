<p align="center">
	<img src="BuildApp/Icon02.png" width="220" alt="SystemData Fucker Logo">
</p>

<h1 align="center">SystemData Fucker</h1>

<p align="center">
	<img src="https://img.shields.io/badge/macOS-12%2B-000000?style=for-the-badge&logo=apple&logoColor=white" alt="macOS 12+">
	<img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+">
	<img src="https://img.shields.io/badge/System%20Data-Finally%20Visible-2f7d32?style=for-the-badge" alt="System Data visible">
</p>

<p align="center">
	<img src="https://img.shields.io/static/v1?label=%F0%9F%A7%B9&message=Clean%20up%20time&style=flat&color=f39c12" alt="Clean up time">
	<img src="https://img.shields.io/static/v1?label=%F0%9F%A7%BE&message=No%20mystery%20blob&style=flat&color=16a085" alt="No mystery blob">
	<img src="https://img.shields.io/static/v1?label=%F0%9F%92%BE&message=Retro%20vibes&style=flat&color=34495e" alt="Retro vibes">
</p>

## About

You open Storage settings, see System Data taking half your disk, and macOS gives you basically zero details.

This app fixes that.

SystemData Fucker scans your Mac locally and breaks the giant System Data blob into real categories you can understand and clean, without guessing.

Easy, fun, and a little bit aggressive (because we hate the systemdata).

## Bring back the marvelous Apple System 1 style!

<p align="center">
	<img src="_imgs/home.png" width="900" alt="SystemData Fucker main window">
</p>

<p align="center">
	<img src="_imgs/details.png" width="900" alt="SystemData Fucker details dialog">
</p>

## Install

1. Requirements

- macOS 12+
- Python 3.11+

2. Install dependencies (mandatory for app to work)

```bash
pip3 install -r requirements.txt
```

3. Run

```bash
python3 main.py
```

The UI opens at http://localhost:7681

## Build .app

```bash
cd BuildApp
chmod +x build_app.sh
./build_app.sh
```

Optional DMG:

```bash
./build_app.sh --dmg
```
The `.app` file will be in the folder `BuildApp`, if removed from that folder and placed somewhere else it will now work as it needs the `.venv` of the project. the `.venv` is about 52MB, unfortunally that is manadatory.

## Icon option (USE_CUSTOM_ICON)

In BuildApp/build_app.sh you can choose the icon behavior with:

```bash
USE_CUSTOM_ICON=true
```

- true: use BuildApp/logo.png and generate a custom icon via make_icon.py
- false: use the original Apple-style BuildApp/Icon02.png (no custom icon drawing)

Set the value you want, then run build_app.sh.

**NOTE**: the custom icon, when `USE_CUSTOM_ICON=true` makes the app much more lightweight, so if you do not have lots of space on you mac, i would suggest you to use that one.


```bash
- app size with custom Icon ~ 100KB
- app size with apple style ~ 1Mb
```


## Safety

- Local-only app.
- No cloud upload.
- No hidden network calls, except localhost for the UI.
- Always double-check before deleting system files.
