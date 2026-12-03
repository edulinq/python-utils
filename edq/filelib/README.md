# File Lib

## File Specifications (FileSpecs)

A FileSpec ("file specification") is a portable definition of a file or directory entry to be created.
A more accurate, but less catchy, name would be "Directory Entry Specification".

TEST

TEST - Table Links

| name    | Python Class    | File Conflict | Dir Conflict | Dest Name Inference | Approximate POSIX Command |
|---------|-----------------|---------------|--------------|---------------------|---------------------------|
| base64  | Base64FileSpec  | Clobber       | Clobber      | No                  | `echo "YWJj" | base64 -d > test.txt` |
| dir     | DirFileSpec     | Clobber       | No-Clobber   | No                  | `mkdir -p`                |
| git     | GitFileSpec     | Clobber       | Place Inside | Basename (- `.git`) | `git clone`               |
| path    | PathFileSpec    | Clobber       | Place Inside | Basename            | `cp -r`                   |
| symlink | SymlinkFileSpec | Clobber       | Clobber      | No                  | `ln -s`                   |
| text    | TextFileSpec    | Clobber       | Clobber      | No                  | `echo "abc" > test.txt`   |
| url     | URLFileSpec     | Clobber       | Place Inside | Basename (no hash or params) | `curl -o`        |

Conflict Mode
 - Clobber
 - No-Clobber
 - Infer
   - Often different for files and dirs (see the two table columns).

Clobbering can take one of three values:
 1) True -- Remove any dirent that matches the one about to be created, i.e., overwrite the existing dirent.
 2) False -- Leave any matching dirent and skip creation of a new one.
 3) null/None -- Infer the appropriate action based on the type of the existing dirent and type of FileSpec.
    The action for conflicting non-dirs will generally be to clobber the existing dirent.
    If the conflicting dirent is a dir, then the dirent type may decide to
    ignore it (e.g., dir), clobber it (e.g., text and base64), or place the created dirents inside of the existing dir (e.g., path, url).

Clobbering behavior

globbing
 - Globs output should be sorted lexicographically by abs path.
 - Can disable on a per-spec basis.
 - Hidden bahavior (no hidden).

FileSpec libraries should default to a "clobbering" mode, but allow for a "no-clobber" mode during FileSpec creation.
If clobbering is active, then any destination with a matching name should be removed at the beginning of the creation operation, and replaced with the created FileSpec.
Note that this behavior differs from common commands like cp and mv, which will move dirents into a directory if the destination is an existing directory.
This is because FileSpecs are not operations on dirents, but definitions of dirents.

TEST - Containment mode (supplying a containment dir).
Checking times:
 - Check before operation.
 - Check after (iterate over results) (e.g., path, git)
   - Delete any breaches (synlinks)?

On a containment breach, we recommend users delete the destination directory for FileSpec creation.

Describe test specification.
