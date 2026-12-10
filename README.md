# Kitty Project Launcher

A Linux desktop app for browsing project folders and opening files in Neovim
inside Kitty. Select a project on the left, then double-click a folder or file
on the right. Use `..` to go up one level.

## Requirements

- Python 3.11 or later with Tkinter
- Kitty and Neovim (`nvim`) on your PATH

On Fedora, install Tkinter with:

```bash
sudo dnf install python3-tkinter
```

## Set up your projects

Open a terminal in the project directory and run:

```bash
mkdir -p ~/.config/kitty-project-launcher
cp -i projects.example.toml ~/.config/kitty-project-launcher/projects.toml
nvim ~/.config/kitty-project-launcher/projects.toml
```

Edit each `folder` to match a directory on your computer. Each project must
have a unique `name`. The optional `file` field is used by the terminal
launcher to open a specific file. In the desktop app, you choose the file
from the project browser.

## Start the desktop app

```bash
python3 project_browser.py
```

Select a project and double-click a file to open it in a new Kitty window.
The project browser stays open.

To add the app to your Linux application menu, create
`~/.local/share/applications/kitty-project-launcher.desktop` with this content:

```ini
[Desktop Entry]
Type=Application
Name=Kitty Project Launcher
Comment=Browse project files and open them in Neovim
Exec=/usr/bin/python3 "/absolute/path/to/kitty-project-launcher/project_browser.py"
Icon=folder
Terminal=false
Categories=Development;
```

Replace `/absolute/path/to/kitty-project-launcher/project_browser.py` with the
full path to `project_browser.py` on your computer.

## Start the terminal launcher

```bash
python3 project_launcher.py --config ~/.config/kitty-project-launcher/projects.toml
```

## File handling

The desktop browser skips symbolic links when listing files and checks that
the selected path resolves inside the project folder. It passes filenames as
separate arguments when starting Kitty and Neovim. Neovim starts with user
plugins, local project configuration and modelines disabled.
