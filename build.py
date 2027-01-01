import PyInstaller.__main__

PyInstaller.__main__.run([
    'youtility/main.py',
    '--onedir',
    '--windowed',
    '--icon=icon.ico',
    '--collect-all=qfluentwidgets',
    '--collect-all=yt_dlp',
])