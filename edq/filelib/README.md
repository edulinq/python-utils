# File Lib

## File Specifications (FileSpecs)

A FileSpec ("file specification") is a portable definition of a file or directory entry to be created.
A more accurate, but less catchy, name would be "Directory Entry Specification".

FileSpecs are defined by the documentation here along with the test cases in [/testdata/filelib/spec](edq/filelib/../../testdata/filelib/spec).

### Types

TEST - Table Links

| Name    | Python Class    | File Conflict | Dir Conflict | Dest Name Inference | Approximate POSIX Command |
|---------|-----------------|---------------|--------------|---------------------|---------------------------|
| base64  | Base64FileSpec  | Clobber       | Clobber      | No                  | `echo "YWJj" | base64 -d > test.txt` |
| dir     | DirFileSpec     | Clobber       | No-Clobber   | No                  | `mkdir -p`                |
| git     | GitFileSpec     | Clobber       | Place Inside | Basename (- `.git`) | `git clone`               |
| path    | PathFileSpec    | Clobber       | Place Inside | Basename            | `cp -r`                   |
| symlink | SymlinkFileSpec | Clobber       | Clobber      | No                  | `ln -s`                   |
| text    | TextFileSpec    | Clobber       | Clobber      | No                  | `echo "abc" > test.txt`   |
| url     | URLFileSpec     | Clobber       | Place Inside | Basename (no hash or params) | `curl -o`        |

Conflict behavior will be discussed later in the [FileSpec Creation section](#conflict-behavior).

#### Path

globbing
 - Globs output should be sorted lexicographically by abs path.
 - Can disable on a per-spec basis.
 - Hidden bahavior (no hidden).

 #### URL

 HTTP GET

### Formats

Plain

JSON

### Errors

| Code | Description | Reference Python Class |
|------|-------------|------------------------|
| 1    |

TEST

### FileSpec Creation

| Argument | Type | Optional? | Default Value | Notes |
|----------|------|----------------|-------|
| Base Dir        | System Path | No  | n/a |
| Dest Dir        | System Path | No  | n/a |
| Containment Dir | System Path | Yes | null |
| Clobber         | Boolean     | Yes | null (infer mode) |

Implementations may choose their own default values for these arguments.
Here we will state the default values for this reference implementation.

#### Conflict Behavior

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

FileSpec libraries should default to a "clobbering" mode, but allow for a "no-clobber" mode during FileSpec creation.
If clobbering is active, then any destination with a matching name should be removed at the beginning of the creation operation, and replaced with the created FileSpec.
Note that this behavior differs from common commands like cp and mv, which will move dirents into a directory if the destination is an existing directory.
This is because FileSpecs are not operations on dirents, but definitions of dirents.

### Secutiry

Containment

TEST

TEST - Containment mode (supplying a containment dir).
Checking times:
 - Check before operation.
 - Check after (iterate over results) (e.g., path, git)
   - Delete any breaches (synlinks)?

On a containment breach, we recommend users delete the destination directory for FileSpec creation.

### Tests

Describe test specification.

[/testdata/filelib/spec](edq/filelib/../../testdata/filelib/spec).
