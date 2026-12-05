# File Lib

## File Specifications (FileSpecs)

A FileSpec ("file specification") is a portable definition of a file or directory entry (dirent) to be created.
A more accurate, but less catchy, name would be "Directory Entry Specification".

FileSpecs are defined by the documentation here along with the test cases in [testdata/filelib/spec](/testdata/filelib/spec).
This repository provides a reference implementation of FileSpecs in the [edq/filelib/spec.py](/edq/filelib/spec.py) module.

### Types

FileSpecs come in a variety of types that cover the cases of basic dirent types (dir, file, and symlink),
as well as common ways of fetching files (copying from the local filesystem, fetching a URL, and cloning a Git repository).
The following table gives an overview of each FileSpec type.

| Name                | Python Class    | File Conflict | Dir Conflict | Dest Name Inference | Approximate POSIX Command |
|---------------------|-----------------|---------------|--------------|---------------------|---------------------------|
| [Base64](#Base64)   | Base64FileSpec  | Clobber       | Clobber      | No                  | `echo "YWJj" | base64 -d > test.txt` |
| [Dir](#Dir)         | DirFileSpec     | Clobber       | No-Clobber   | No                  | `mkdir -p`                |
| [Git](#Git)         | GitFileSpec     | Clobber       | Place Inside | Basename (- `.git`) | `git clone`               |
| [Path](#Path)       | PathFileSpec    | Clobber       | Place Inside | Basename            | `cp -r`                   |
| [Symlink](#Symlink) | SymlinkFileSpec | Clobber       | Clobber      | No                  | `ln -s`                   |
| [Text](#Text)       | TextFileSpec    | Clobber       | Clobber      | No                  | `echo "abc" > test.txt`   |
| [URL](#URL)         | URLFileSpec     | Clobber       | Place Inside | Basename (no hash or params) | `curl -o`        |

Conflict behavior ("File Conflict" and "Dir Conflict") will be discussed later in the [FileSpec Creation section](#conflict-behavior).

The "Dest Name Inference" column describes how the FileSpec will infer the name of the dirent to create when no dest is explicitly provided.

#### Base64

The Base64 FileSpec creates a file (binary or text) using a provided [base64-encoded](https://en.wikipedia.org/wiki/Base64) contents.

| Argument | Type   | Optional? | Default Value | Notes |
|----------|--------|-----------|---------------|-------|
| type     | string | No        | n/a           | Must be "base64". |
| dest     | string | No        | n/a           | Where the file will be created. |
| contents | string | Yes       | ''            | The base64-encoded file contents. |

The following Baase64 FileSpec creates a text file called `abc.txt` with the contents "abc\n".

```json
{
    "type": "base64",
    "dest": "abc.txt",
    "contents": "YWJjCg=="
}
```

Likewise, the following Base64 FileSpec creates a 2x2 png file called "tiny.png".

```json
{
    "type": "base64",
    "dest": "tiny.png",
    "contents": "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAABmJLR0QA/wD/AP+gvaeTAAAACXBIWXMAAC4jAAAuIwF4pT92AAAAEUlEQVQI12NgYGD4z4AE/gMADwMB/4OExBQAAAAASUVORK5CYII="
}
```

#### Dir

The Dir FileSpec ensures a directory with the given name exists.
If the directory does not exist, an empty one will be created.
If the directory already exists, nothing will be done.

| Argument | Type   | Optional? | Default Value | Notes |
|----------|--------|-----------|---------------|-------|
| type     | string | No        | n/a           | Must be "dir". |
| dest     | string | No        | n/a           | Where the dir will be created. |

The following Dir FileSpec creates a dir with the name `foo`.

```json
{
    "type": "dir",
    "dest": "foo"
}
```

#### Git

The Git FileSpec clones a [Git](https://en.wikipedia.org/wiki/Git) repository at the given location.
The specified path can be anything accepted by the `git clone` command (e.g., an HTTP URL, SSH URL, or filesystem path).

| Argument       | Type    | Optional? | Default Value  | Notes |
|----------------|---------|-----------|----------------|-------|
| type           | string  | No        | n/a            | Must be "base64". |
| source         | string  | No        | n/a            | The source (e.g., URL) to clone the Git repo from. |
| dest           | string  | Yes       | basename(source) - '.git' | What to name the output repository directory. Defaults to the name of the repo (without `.git`).
| reference      | string  | Yes       | Default Branch | The Git reference (e.g., branch, commit hash, tag) to use. Defaults to the repo's default branch. |
| username       | string  | Yes       |                | The username to authenticate with. |
| token          | string  | Yes       |                | The token to authenticate with. Since this is stored as cleartext, it is recommended to use a token with read-only access. |
| remove_git_dir | boolean | Yes       | false          | If true, the `.git` directory will be deleted after cloning. This can save some space if you don't need to do Git operations. |

Authentication can be handled via the `username` and `token`,
or by [setting the username and token in the URL itself](https://docs.gitlab.com/user/profile/personal_access_tokens/#use-git-over-https).

The following Git FileSpec clones this public repo into a dir named `python-utils`.

```json
{
    "type": "git",
    "source": "https://github.com/edulinq/python-utils.git"
}
```

The following clones an imaginary private repo with the credentials `user`/`pass`.

```json
{
    "type": "git",
    "source": "https://github.com/edulinq/imaginary-private-repo.git",
    "username": "user",
    "token": "pass"
}
```

The following clones the same imaginary repo as above, but embeds the credentials into the Git URL.

```json
{
    "type": "git",
    "source": "https://user:pass@github.com/edulinq/imaginary-private-repo.git"
}
```

#### Path

globbing
 - Globs output should be sorted lexicographically by abs path.
 - Can disable on a per-spec basis.
 - Hidden bahavior (no hidden).

#### Symlink

#### Text

UTF-8 encoded file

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

| Argument        | Type        | Optional? | Default Value     | Notes |
|-----------------|-------------|-----------|-------------------|-------|
| Base Dir        | System Path | No        | n/a               | TEST
| Dest Dir        | System Path | No        | n/a               |
| Containment Dir | System Path | Yes       | null              |
| Clobber         | Boolean     | Yes       | null (infer mode) |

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
