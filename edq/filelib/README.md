# FileLib

The [edq.filelib](/edq/filelib) package is an implementation of our FileLib specification.
This includes tools to portably specify/define file and file contents ([FileSpecs](#file-specifications--filespecs)),
and tools to portably define operations on files ([FileOps](#file-operations--fileops)).

CLI tools for this library can be found at `edq.cli.filelib`.
For details about these, run:
```sh
python3 -m edq.cli.filelib
```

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
| [Base64](#Base64)   | Base64FileSpec  | Clobber       | Clobber      | No                  | `echo "YWJj" \| base64 -d > test.txt` |
| [Dir](#Dir)         | DirFileSpec     | Clobber       | No-Clobber   | No                  | `mkdir -p`                |
| [Git](#Git)         | GitFileSpec     | Clobber       | Place Inside | Basename (no `.git`) | `git clone`               |
| [Path](#Path)       | PathFileSpec    | Clobber       | Place Inside | Basename            | `cp -r`                   |
| [Symlink](#Symlink) | SymlinkFileSpec | Clobber       | Clobber      | No                  | `ln -s`                   |
| [Text](#Text)       | TextFileSpec    | Clobber       | Clobber      | No                  | `echo "abc" > test.txt`   |
| [URL](#URL)         | URLFileSpec     | Clobber       | Place Inside | Basename (no hash or params) | `curl -o`        |

Conflict behavior ("File Conflict" and "Dir Conflict") will be discussed later in the [FileSpec Creation section](#filespec-creation).

The "Dest Name Inference" column describes how the FileSpec will infer the name of the dirent to create when no dest is explicitly provided.

#### Base64

The Base64 FileSpec creates a file (binary or text) using a provided [base64-encoded](https://en.wikipedia.org/wiki/Base64) contents.
To create text files, it will usually be easier to use [Text FileSpecs](#text).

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
| type           | string  | No        | n/a            | Must be "git". |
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

The Path FileSpec copies an existing dirent on the local filesystem.
The source of the copy can be any copyable and addressable dirent on the file system.
Links are not followed while copying.
To maintain portability, users should favor relative paths when creating Path FileSpecs.

In addition to a single copy source, [globs](https://en.wikipedia.org/wiki/Glob_(programming)) are also allowed in the source path (unless disabled).
Globbing is active by default, and can be disabled on a per-FileSpec basis.

| Argument          | Type    | Optional? | Default Value    | Notes |
|-------------------|---------|-----------|------------------|-------|
| type              | string  | No        | n/a              | Must be "path". |
| source            | string  | No        | n/a              | The source of the copy on the local filesystem. |
| dest              | string  | Yes       | basename(source) | The destination of the copy. May be overridden when using globs. |
| relative_dest_dir | boolean | Yes       | false            | If true, use the destination dir (where the FileSpec is created) as the relative base for `source`, instead of the base dir. |
| no_glob           | boolean | Yes       | false            | If true, do not expand globs (even if they exist in `source`). |

Because of globbing, the name of the created dirents may be unexpected.
The results of globbing will be processed independently in lexicographic order.
This means that earlier dirents may get overridden (if a file) or used as a parent (if a dir).
See the [Conflict Behavior Section](#conflict-behavior) for more information.

The following Path FileSpec copies all text files from the parent into the current directory.

```json
{
    "type": "path",
    "source": "../*.txt"
}
```

#### Symlink

The Symlink FileSpec creates a [symbolic (soft) link](https://en.wikipedia.org/wiki/Symbolic_link).
The created link does not have to point to a dirent that exists at creation time (i.e., a broken link),
but non-POSIX systems may have trouble with broken links.
Symlinks can point to any type of dirent (not just regular files).

If containment is being enforces, links cannot point outside of the containment directory.

| Argument | Type   | Optional? | Default Value | Notes |
|----------|--------|-----------|---------------|-------|
| type     | string | No        | n/a           | Must be "symlink". |
| dest     | string | No        | n/a           | Where the link will be created. |
| target   | string | No        | n/a           | Where the link points. |

The following Symlink FileSpec creates a link called `link.txt` and points to a (presumably) text file called `abc.txt`.

```json
{
    "type": "symlink",
    "dest": "link.txt",
    "target": "abc.txt"
}
```

#### Text

The Text FileSpec creates a UTF-8 encoded text file from provided contents.
To create binary files (or non-UTF-8 files), use [Base64 FileSpecs](#base64).

| Argument | Type   | Optional? | Default Value | Notes |
|----------|--------|-----------|---------------|-------|
| type     | string | No        | n/a           | Must be "text". |
| dest     | string | No        | n/a           | Where the file will be created. |
| contents | string | Yes       | ''            | The file contents. |

The following Text FileSpec creates a text file called `abc.txt` with the contents "abc\n".

```json
{
    "type": "text",
    "dest": "abc.txt",
    "contents": "abc\n"
}
```

#### URL

The URL FileSpec performs an HTTP GET to fetch the provided URL.

| Argument       | Type    | Optional? | Default Value    | Notes |
|----------------|---------|-----------|------------------|-------|
| type           | string  | No        | n/a              | Must be "url". |
| source         | string  | No        | n/a              | The source URL to fetch. |
| dest           | string  | Yes       | basename(source) | What to name the output file. Defaults to the basename of the URL (without any hash or params). |
| username       | string  | Yes       |                  | The username to authenticate with using basic HTTP authentication. |
| password       | string  | Yes       |                  | The password to authenticate with using basic HTTP authentication. |

The following URL FileSpec fetches the zip file for this repository.

```json
{
    "type": "url",
    "source": "https://github.com/edulinq/python-utils/archive/refs/heads/main.zip"
}
```

### Shorthand

The most expressive way to represent a FileSpec in serial form is to use [JSON](https://en.wikipedia.org/wiki/JSON).

Some FileSpec types support a shorthand that can be more convenient for users who do not need to specify all options.
When a FileSpec is being parsed, if the parsed text does not start with an open brace (`{`), it will be treated as shorthand.
Generally the shorthand takes the form of:
```text
<type>::<payload>
```

Where `<type>` is the FileSpec's string type,
and `<payload>` is the key piece of information that FileSpec needs.
Some FileSpec types may be able to infer the type, and therefore only need the payload.
See the table below for all the supported shorthands.

| Type | Payload Argument | Type Inference |
|------|------------------|----------------|
| dir  | dest             | None           |
| git  | source           | None           |
| path | source           | Any shorthand that does not have a type and has not been inferred as another type will be treated as a path. |
| url  | source           | Any shorthand that starts with `http://` or `https://` is treated as a url. |

| Shorthand                                                                  | Equivalent JSON |
|----------------------------------------------------------------------------|-----------------|
| `dir::foo`                                                                 | `{"type": "dir", "dest": "foo"}` |
| `git::https://github.com/edulinq/python-utils.git`                         | `{"type": "git", "source": "https://github.com/edulinq/python-utils.git"}` |
| `http://github.com/edulinq/python-utils/archive/refs/heads/main.zip`       | `{"type": "url", "source": "http://github.com/edulinq/python-utils/archive/refs/heads/main.zip"}` |
| `https://github.com/edulinq/python-utils/archive/refs/heads/main.zip`      | `{"type": "url", "source": "https://github.com/edulinq/python-utils/archive/refs/heads/main.zip"}` |
| `url::https://github.com/edulinq/python-utils/archive/refs/heads/main.zip` | `{"type": "url", "source": "https://github.com/edulinq/python-utils/archive/refs/heads/main.zip"}` |
| `abc.txt`                                                                  | `{"type": "path", "source": "abc.txt"}` |
| `path::abc.txt`                                                            | `{"type": "path", "source": "abc.txt"}` |

### FileSpec Creation

After a FileSpec object has been instantiated, the dirents that it represents can be created.
FileSpec creation has two required arguments: the base directory (base dir) and the destination directory (destination dir).
The base dir represents the relative root for FileSpecs (particularly the Path FileSpec),
i.e., relative source paths will be resolved from the base dir.
The dest dir is the directory where the FileSpec will be created inside.

An optional containment directory (containment dir) can be supplied.
When supplied, a FileSpec is not allowed to create and object or reference an object that exists outside of the containment directory.
For most FileSpec types, checking containment is fast.
For example, a Text FileSpec just needs to make sure it's destination is within the containment dir,
and a Symlink FileSpec just needs to ensure it does not point outside of the containment dir.
However, FileSpecs that recursively copy directories (e.g., Git and Path) will need to recursively check all created objects for containment breaches.

When a FileSpec will be created on top of an existing dirent, we refer to this as a "conflict".
Conflicts are handled in one of three ways: "clobber", "no-clobber", and "infer":

 - Clobber Mode (`clobber = true`) -- Any conflicting dest dirent is removed before creating the new FileSpec.
 - No-Clobber Mode (`clobber = false`) -- Any conflicting dest dirent is left alone and the new FileSpec is not created.
 - Infer Mode (`clobber = null`) -- The behavior depends on both the FileSpec type and conflicting dirent type. See the table in the [Types Section](#types).
                                    The general actions are as follows:
   - Clobber -- Same as Clobber Mode.
   - No-Clobber -- Same as No-Clobber Mode.
   - Place Inside -- When the conflicting dirent is a directory, create the new FileSpec inside of the conflicting dirent.
                     This is the default behavior seen with the `cp` and `mv` POSIX commands,
                     e.g., `mkdir my-dir && cp abc.txt my-dir/` creates a copy of `abc.txt` inside of `my-dir`.


| Argument        | Type        | Optional? | Default Value     | Notes |
|-----------------|-------------|-----------|-------------------|-------|
| Base Dir        | System Path | No        | n/a               | The relative root for created FileSpecs. |
| Dest Dir        | System Path | No        | n/a               | Where the FileSpecs will be created. |
| Containment Dir | System Path | Yes       | null              | If supplied, any FileSpec that refers outside of this directory will cause an error. |
| Clobber         | Boolean     | Yes       | null (infer mode) | Clobber Mode: `true`, No-Clobber Mode: `false`, Infer Mode: `null`. |

Implementations may choose their own default values for these arguments.
Here we will state the default values for this reference implementation.

### Tests

TEST

Describe test specification.

[/testdata/filelib/spec](edq/filelib/../../testdata/filelib/spec).

### CLI Tools

TEST

edq.cli.filelib.create-specs

## FileLib Errors

All errors that are generated from within the FileLib should be accompanied by an error code (in addition to text).

| Code | Name            | Reference Python Class                                                                                                                | Description |
|------|-----------------|---------------------------------------------------------------------------------------------------------------------------------------|-------------|
| 1    | Unknown         | [FileLibError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibError)                               | An unknown error not defined in the specification. |
| 2    | Implementation  | [FileLibImplementationError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibImplementationError)   | An error specific to the FileLib implementation used (and not the specification). |
| 3    | Deserialization | [FileLibDeserializationError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibDeserializationError) | An error deserializing. |
| 4    | User Input      | [FileLibUserInputError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibUserInputError)             | The user provided bad input. |
| 5    | Containment     | [FileLibContainmentError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibContainmentError)         | An operation was instructed to break containment. Callers should consider removing potentially partially created artifacts when handling this error. |
| 6    | IO              | [FileLibIOError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibIOError)                           | An IO error occured. |
| 7    | Not Found       | [FileLibNotFoundError](https://edulinq.github.io/python-utils/docs/latest/edq/filelib/errors.html#FileLibNotFoundError)               | A component to an operation could not be found. |
