"""Space taken on disk, shown under "Stockage" in the page's settings menu."""
import os


def _own_size(path):
    """Space of one file or folder entry: its disk blocks, like du, or its length on Windows."""
    try:
        st = os.lstat(path)
    except OSError:  # gone since it was listed, or not readable
        return 0
    return st.st_blocks * 512 if hasattr(st, "st_blocks") else st.st_size


def disk_size(path):
    """Space of a file, or of a folder and all it holds; 0 if it does not exist. Links are not followed."""
    if path is None or not os.path.lexists(path):
        return 0
    total = _own_size(path)
    for folder, dirs, files in os.walk(path):
        total += sum(_own_size(os.path.join(folder, name)) for name in dirs + files)
    return total
