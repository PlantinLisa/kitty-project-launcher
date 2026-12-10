"""Show the graphical window for Kitty Project Launcher."""

import shutil
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from project_launcher import load_projects


def main():
    window = tk.Tk()
    window.title("Kitty Project Launcher")
    window.geometry("760x480")

    # Let the files panel grow when the window is resized.
    window.columnconfigure(0, minsize=240)
    window.columnconfigure(1, weight=1)
    window.rowconfigure(0, weight=1)

    projects_panel = ttk.LabelFrame(window, text="Projects", padding=12)
    projects_panel.grid(row=0, column=0, sticky="nsew", padx=12, pady=12)

    files_panel = ttk.LabelFrame(window, text="Files", padding=12)
    files_panel.grid(row=0, column=1, sticky="nsew", padx=(0, 12), pady=12)

    project_list = ttk.Treeview(projects_panel, show="tree", selectmode="browse")
    project_list.column("#0", width=200)
    project_list.pack(fill="both", expand=True)

    # Find the test configuration next to this Python file.
    config_path = Path.home() / ".config" / "kitty-project-launcher" / "projects.toml"

    try:
        projects = load_projects(config_path)
    except (OSError, ValueError, RuntimeError) as error:
        messagebox.showerror("Configuration error", str(error), parent=window)
        window.destroy()
        return

    files_list = ttk.Treeview(files_panel, show="tree", selectmode="browse")
    files_list.heading("#0", text="Name")
    files_list.pack(fill="both", expand=True)

    # Map each row ID to its project instead of reading the displayed name.
    projects_by_row = {}
    paths_by_row = {}

    for project in projects:
        row = project_list.insert("", "end", text=project.name)
        projects_by_row[row] = project

    def show_folder(project_root, folder):
        # Read the directory before replacing the current list.
        entries = sorted(folder.iterdir(), key=lambda entry: entry.name.casefold())

        rows = files_list.get_children()
        if rows:
            files_list.delete(*rows)
        paths_by_row.clear()

        if folder != project_root:
            row = files_list.insert("", "end", text="..")
            paths_by_row[row] = (project_root, folder.parent)

        for entry in entries:
            # Skip symlinks and special files.
            if entry.is_symlink() or not (entry.is_dir() or entry.is_file()):
                continue

            name = entry.name if entry.name.isprintable() else ascii(entry.name)
            label = f"{name}/" if entry.is_dir() else name
            row = files_list.insert("", "end", text=label)
            paths_by_row[row] = (project_root, entry)

    def show_project_files(_event):
        selection = project_list.selection()
        if not selection:
            return

        project = projects_by_row[selection[0]]

        try:
            project_root = project.folder.resolve(strict=True)
            show_folder(project_root, project_root)
        except (OSError, RuntimeError) as error:
            messagebox.showerror("Could not read project", str(error), parent=window)

    def open_entry(event):
        # Use the row under the pointer so a double-click on empty space does nothing.
        row = files_list.identify_row(event.y)
        item = paths_by_row.get(row)
        if item is None:
            return

        project_root, path = item

        try:
            target = path.resolve(strict=True)
            if not target.is_relative_to(project_root):
                raise ValueError("This path is outside the project folder.")

            if target.is_dir():
                show_folder(project_root, target)
                return

            if not target.is_file():
                raise ValueError("Select a regular file.")

            kitty = shutil.which("kitty")
            editor = shutil.which("nvim")
            if kitty is None or editor is None:
                raise RuntimeError("Both kitty and nvim must be available on PATH.")

            # Pass the filename as one argument and keep the browser responsive.
            subprocess.Popen(
                [
                    str(Path(kitty).absolute()),
                    "--directory",
                    str(project_root),
                    str(Path(editor).absolute()),
                    "-u",
                    "NONE",
                    "-i",
                    "NONE",
                    "--cmd",
                    "set noexrc nomodeline",
                    "--",
                    str(target),
                ],
                shell=False,
            )
        except (OSError, RuntimeError, ValueError) as error:
            messagebox.showerror("Could not open item", str(error), parent=window)

    project_list.bind("<<TreeviewSelect>>", show_project_files)
    files_list.bind("<Double-1>", open_entry)

    # Keep the window open and respond to user input.
    window.mainloop()


if __name__ == "__main__":
    main()
