"""Open configured projects in Neovim from an interactive terminal."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tomllib

MAX_CONFIG_BYTES = 64 * 1024
MAX_PROJECTS = 100


@dataclass(frozen=True)
class Project:
    name: str
    folder: Path
    file: Path | None


def checked_text(value, label, max_length):
    # Reject control characters before displaying names or using paths.
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > max_length
        or not value.isprintable()
    ):
        raise ValueError(f"{label} must contain 1-{max_length} printable characters.")

    return value


def load_projects(config):
    # Open in nonblocking mode so a named pipe cannot hang the launcher.
    descriptor = os.open(config, os.O_RDONLY | os.O_NONBLOCK)

    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("The configuration must be a regular file.")

        raw = stream.read(MAX_CONFIG_BYTES + 1)

    if len(raw) > MAX_CONFIG_BYTES:
        raise ValueError("The configuration exeeds 64 KiB.")

    data = tomllib.loads(raw.decode("utf-8"))
    entries = data.get("projects")

    if set(data) != {"projects"} or not isinstance(entries, list):
        raise ValueError(f"Configure between 1 and {MAX_PROJECTS} projects.")

    projects = []
    names = set()

    for index, entry in enumerate(entries, start=1):
        label = f"Project {index}"

        if (
            not isinstance(entry, dict)
            or not {"name", "folder"} <= entry.keys()
            or entry.keys() - {"name", "folder", "file"}
        ):
            raise ValueError(f"{label} needs name and folder, with an optional file.")

        name = checked_text(entry["name"], f"{label} name", 80).strip()

        # Treat names that differ only by case as duplicates.
        if name.casefold() in names:
            raise ValueError(f"{label} has a duplicate name.")

        names.add(name.casefold())

        folder_text = checked_text(entry["folder"], f"{label} folder", 4096)
        folder = Path(folder_text).expanduser()

        if not folder.is_absolute():
            raise ValueError(f"{label} folder must start with / or ~/.")

        file = None

        if "file" in entry:
            file = Path(checked_text(entry["file"], f"{label}", 4096))

            if file.is_absolute() or ".." in file.parts or file == Path("."):
                raise ValueError(
                    f"{label} file must be a relative path inside the folder."
                )

        projects.append(Project(name, folder, file))

    return projects


def open_project(project, editor, use_user_config):
    folder = project.folder.resolve(strict=True)

    if not folder.is_dir():
        raise ValueError("The project must be a directory.")

    target = None

    if project.file is not None:
        # Resolve symlinks before checking that the file is inside the project.
        target = (folder / project.file).resolve(strict=True)

        if not target.is_relative_to(folder) or not target.is_file():
            raise ValueError(
                "The startup file must be a regular file inside the project."
            )

    command = [editor]

    if not use_user_config:
        command.extend(["-u", "NONE", "-i", "NONE"])

    command.extend(["--cmd", "set noexrc nomodeLine"])

    if target is not None:
        # End Neovim's option parsing and pass the path as one argument.
        command.extend(["--", str(target)])

    result = subprocess.run(command, cwd=folder, shell=False, check=False)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    config_home = os.environ.get("XDG_CONFIG_HOME", "")
    config_root = (
        Path(config_home) if os.path.isabs(config_home) else Path.home() / ".config"
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=config_root / "kitty-project-launcher" / "projects.toml",
    )
    parser.add_argument(
        "--use_user_config",
        action="store_true",
        help="Load your trusted Neovim configuration.",
    )
    args = parser.parse_args()

    try:
        projects = load_projects(args.config.expanduser())
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Configuration error: {ascii(str(error))}", file=sys.stderr)
        print("See projects.example.toml for configuration example.", file=sys.stderr)
        return 2

    editor_path = shutil.which("nvim")

    if editor_path is None:
        print("Neovim (nvim) was not found on PATH.", file=sys.stderr)
        return 2

    # Anchor the executable before changing the child's working directory.
    editor = os.path.abspath(editor_path)
    choices = {str(number): project for number, project in enumerate(projects, start=1)}

    while True:
        print("\nChoose a project")

        for number, project in choices.items():
            print(f"{number}. {project.name}")

        print("0. Exit")

        try:
            choice = input("> ").strip()

            if choice == "0":
                return 0

            project = choices.get(choice)

            if project is None:
                print("Invalid choice. Enter a number from the menu.")
                continue

            status = open_project(project, editor, args.use_user_config)

            if status:
                print(f"Neovim exited with status {status}.", file=sys.stderr)

        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        except (OSError, ValueError, RuntimeError) as error:
            print(f"Could not open project: {ascii(str(error))}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
