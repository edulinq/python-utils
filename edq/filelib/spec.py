import enum
import glob
import logging
import os
import pathlib
import re
import typing
import urllib.parse

import edq.core.errors
import edq.net.request
import edq.util.dirent
import edq.util.encoding
import edq.util.enum
import edq.util.git
import edq.util.json
import edq.util.parse
import edq.util.serial

SIMPLE_TEXT_SEP: str = '::'
SIMPLE_TEXT_UTL_PATTERN: re.Pattern = re.compile(r'https?://')

# TEST - Need to check all dir handling. os.path.isdir() returns true for symlinks (that are linked to dirs).

_logger = logging.getLogger(__name__)

class FileSpecErrorCode(enum.IntEnum):
    """
    Codes for the types of errors that can occur with FileSpecs.
    """

    UNKNOWN = 1
    """
    Unknown issue.
    Should be avoided whenever possible.
    """

    IMPLEMENTATION = 2
    """
    The implementation encountered an error outside of the specification.
    """

    DESERIALIZATION = 3
    """ General issues with deserialization. """

    USER_INPUT = 4
    """ Data specified from the user is erroneous. """

    CONTAINMENT = 5
    """ An operation broke containment. """

    IO = 6
    """ An error occurred during an IO operation. """

    NOT_FOUND = 7
    """ A component referenced in a FileSpec does not exist. """

class FileSpecError(edq.core.errors.UtilsError):
    """ Errors that occur when working with FileSecs, which have a specific error code defined by the specification. """

    def __init__(self, error_code: FileSpecErrorCode = FileSpecErrorCode.UNKNOWN, message: str = ''):
        super().__init__(f"Error Code {error_code} -- {message}")

        self.error_code: FileSpecErrorCode = error_code
        """ The specific error code associated with this error. """

class FileSpecImplementationError(FileSpecError):
    """ Errors that occur because of the implementation and not the specification. """

    def __init__(self, message: str):
        super().__init__(FileSpecErrorCode.IMPLEMENTATION, message)

class FileSpecDeserializationError(FileSpecError):
    """ Errors that occur when deserializing/parsing a FileSpec. """

    def __init__(self, message: str):
        super().__init__(FileSpecErrorCode.DESERIALIZATION, message)

class FileSpecUserInputError(FileSpecError):
    """ Errors that arise from bad data provided by a user. """

    def __init__(self, message: str):
        super().__init__(FileSpecErrorCode.USER_INPUT, message)

class FileSpecContainmentError(FileSpecError):
    """ Errors that occur when a FileSpec breaks containment. """

    def __init__(self, message: str):
        super().__init__(FileSpecErrorCode.CONTAINMENT, message)

class FileSpecIOError(FileSpecError):
    """ Errors that occur during IO operations. """

    def __init__(self, message: str):
        super().__init__(FileSpecErrorCode.IO, message)

class FileSpecNotFoundError(FileSpecError):
    """ Errors that occur during IO operations. """

    def __init__(self, message: str):
        super().__init__(FileSpecErrorCode.NOT_FOUND, message)

class FileSpecType(enum.Enum):
    """ Supported (non-abstract) types of file specs. """

    BASE64 = 'base64'
    """
    A binary file with base64-encoded contents.
    Corresponds to Base64FileSpec.
    """

    DIR = 'dir'
    """
    An empty dir.
    Corresponds to DirFileSpec.
    """

    GIT = 'git'
    """
    A git repository pointed to by a clone-able URL.
    Corresponds to GitFileSpec.
    """

    PATH = 'path'
    """
    A local file pointed to by a path.
    Corresponds to PathFileSpec.
    """

    SYMLINK = 'symlink'
    """
    A symbolic/soft link.
    Corresponds to SymlinkFileSpec.
    """

    TEXT = 'text'
    """
    A UTF-8 text file.
    Corresponds to TextFileSpec.
    """

    URL = 'url'
    """
    A file pointed to by a URL.
    Corresponds to URLFileSpec.
    """

    def get_class(self) -> typing.Type['FileSpec']:
        """ Get the Python class associated with this value. """

        if (self == FileSpecType.BASE64):
            return Base64FileSpec
        elif (self == FileSpecType.DIR):
            return DirFileSpec
        elif (self == FileSpecType.GIT):
            return GitFileSpec
        elif (self == FileSpecType.PATH):
            return PathFileSpec
        elif (self == FileSpecType.SYMLINK):
            return SymlinkFileSpec
        elif (self == FileSpecType.TEXT):
            return TextFileSpec
        elif (self == FileSpecType.URL):
            return URLFileSpec
        else:
            raise FileSpecImplementationError(f"Unsupported FileSpec type does not have a class: '{self.value}'.")

    @staticmethod
    def parse(text: str) -> 'FileSpecType':
        """ Get the enum value associated with this raw file spec type string. """

        if (not edq.util.enum.has_value(FileSpecType, text)):
            raise FileSpecDeserializationError(f"Unknown FileSpec type: '{text}'.")

        return FileSpecType(text)

    @staticmethod
    def parse_class(text: str) -> typing.Type['FileSpec']:
        """ Get the class associated with this raw file spec type string. """

        return FileSpecType.parse(text).get_class()

# TEST - Move source out to the classes that need it.

# TEST - Make type aliases for the differnt types of paths: SystemPath & PosixPath

class FileSpec(edq.util.serial.DictConverter):
    """
    FileSpecs (File Specifications) describe dirents that will need to exist at some point in time.
    A FileSpec knows how to crate the specified dirent,
    which may include things like
    creating a file with known text (TextFileSpec),
    coping a local dirent (PathFileSpec),
    fetching a URL (URLFileSpec),
    or cloning a git repository (GitFileSpec).

    FileSpecs can be deserialized from two forms:
    a simple form that is more straightforward for most (but more limited),
    and a JSON form that is filly expressive (but less writable).

    A more accurate name for this abstraction would be "DirentSpec",
    but FileSpecs may be used by a wider audience who does not know about the distinction.

    Any path passed into FileSpec operations (e.g., create()) should be paths specific to the current OS.
    Any path stored within a FileSpec (e.g., the "source" for a PathFileSpec) should be a POSIX-style path.
    """

    serialization_omit_empty = True
    serialization_omit_none = True

    def __init__(self,
            type: typing.Union[FileSpecType, None] = None,
            source: typing.Union[str, None] = None,
            _require_empty_source: bool = False,
            dest: typing.Union[str, None] = None,
            _resolve_empty_dest: bool = True,
            _allow_empty_dest: bool = False,
            **kwargs: typing.Any) -> None:
        if (type is None):
            raise FileSpecUserInputError('No FileSpec type provided.')

        self.type: FileSpecType = type
        """
        The type of FileSpec.

        From a Python perspective, this field is unnecessary (as we have classes with inheritance),
        but this field is required for proper deserialization.
        """

        source = edq.util.parse.empty_string_or_null(source, True)
        if ((source is None) and (not _require_empty_source)):
            raise FileSpecUserInputError('FileSpec source cannot be null or empty.')
        elif ((source is not None) and _require_empty_source):
            raise FileSpecUserInputError('FileSpec source must be null or empty.')

        if (source is None):
            source = ''

        self.source: str = source
        """
        The primary content that represents the source of this FileSpec.
        The exact form of this depends on the child class (e.g., for a PathFileSpec, this is a POSIX-style path).
        """

        dest = edq.util.parse.empty_string_or_null(dest, True)

        if ((dest is None) and _resolve_empty_dest):
            dest = self.resolve_dest(self.source)

        if ((dest is None) and (not _allow_empty_dest)):
            raise FileSpecUserInputError('FileSpec dest cannot be null or empty.')

        if (dest is None):
            dest = ''

        self.dest: str = dest
        """ A POSIX-style path pointing to where this FileSpec should write its data. """

    def resolve_dest(self, source: typing.Union[str, None]) -> typing.Union[str, None]:
        """
        Attempt to resolve the dest path/name from a source.
        Returns None is no resolution is made.
        """

        return None

    def __lt__(self, other: 'FileSpec') -> bool:  # type: ignore[override]
        return (f"{self.dest}::{self.source}" < f"{other.dest}::{other.source}")

    @staticmethod
    def parse(raw_text: str, strict_json: bool = True) -> 'FileSpec':
        """
        Parse a FileSpec from a string.

        Input strings will always be stripped.
        If the input starts with a brace (`{`), it will be parsed as JSON.
        """

        text = edq.util.parse.empty_string_or_null(raw_text, True)
        if (text is None):
            raise FileSpecDeserializationError('FileSpecs cannot be empty strings or null.')

        if (not text.startswith('{')):
            return FileSpec.parse_simple(text)

        return FileSpec.parse_json(text, strict = strict_json)

    @staticmethod
    def parse_json(text: str, strict: bool = True) -> 'FileSpec':
        """ Parse a FileSpec from a JSON string. """

        try:
            data = edq.util.json.loads(text, strict = strict)
        except Exception as ex:
            raise FileSpecDeserializationError('Failed to parse FileSpec JSON.') from ex

        return FileSpec.from_dict(data)

    @classmethod
    def from_dict(cls,
            data: typing.Dict[str, edq.util.serial.PODType],
            context: typing.Union[edq.util.serial.SerializationContext, None] = None,
            ) -> 'FileSpec':
        raw_type = data.get('type', None)
        if (raw_type is None):
            raise FileSpecDeserializationError("FileSpec dict is missing a 'type' field.")

        spec_class = FileSpecType.parse_class(str(raw_type))
        return spec_class.from_pod(data)

    @staticmethod
    def parse_simple(text: str) -> 'FileSpec':
        """
        Parse a FileSpec from a string.

        Not all types and options are supported in the simple text representation.

        The basic format is: `[<type>::]<payload>`.
        If the type is not provided, it is guessed using the following logic:
         - If match: `^https?://`, it is a URL.
         - Else, it is a path.
        """

        parts = text.split(SIMPLE_TEXT_SEP, 1)

        raw_type = parts[0]
        text = parts[-1]

        if (len(parts) == 1):
            if (SIMPLE_TEXT_UTL_PATTERN.search(text)):
                raw_type = FileSpecType.URL.value
            else:
                raw_type = FileSpecType.PATH.value

        spec_type = FileSpecType.parse(raw_type)

        if (spec_type == FileSpecType.DIR):
            return DirFileSpec(dest = text)
        elif (spec_type == FileSpecType.GIT):
            return GitFileSpec(source = text)
        elif (spec_type == FileSpecType.PATH):
            return PathFileSpec(source = text)
        elif (spec_type == FileSpecType.URL):
            return URLFileSpec(source = text)
        else:
            raise FileSpecDeserializationError(f"FileSpec type ('{spec_type.value}') does not support simple string deserialization (use JSON).")

    # TEST - Containment base dir? (only a soft containment, for hard containment, use a sandbox like Docker).
    def create(self,
            base_dir: str,
            dest_dir: str,
            containment_dir: typing.Union[str, None] = None,
            clobber: typing.Union[bool, None] = None,
            ) -> None:
        """
        Create a FileSpec in the specified destination directory.
        This is the core operation of a FileSpec.

        If a containment directory is provided, then any created dirents will be checked to see if they are created within that directory.
        Common usage is to pass the dest directory as the containment directory.
        Any violations will raise an exception.
        Note that this is only a soft check, and hardened environments should run FileSpecs in a sandbox.

        Clobbering can take one of three values:
          1) True -- Remove any dirent that matches the one about to be created, i.e., overwrite the existing dirent.
          2) False -- Leave any matching dirent and skip creation of a new one.
          3) null/None -- Infer the appropriate action based on the type of the existing dirent and type of FileSpec.
             The action for conflicting non-dirs will generally be to clobber the existing dirent.
             If the conflicting dirent is a dir, then the dirent type may decide to
             ignore it (e.g., dir), clobber it (e.g., text and base64), or place the created dirents inside of the existing dir (e.g., path, url).
        """

        base_dir = os.path.abspath(base_dir)
        dest_dir = os.path.abspath(dest_dir)
        dest_path = self.compute_dest_path(dest_dir)

        self._create_single(base_dir, self.source, dest_dir, dest_path, containment_dir, clobber)

    def _create_single(self,
            base_dir: str,
            source: str,
            dest_dir: str,
            dest_path: str,
            containment_dir: typing.Union[str, None] = None,
            clobber: typing.Union[bool, None] = None,
            ) -> None:
        """
        Create a for a single source/dest.
        See create() for all semantics.
        """

        base_dir = os.path.abspath(base_dir)

        dest_dir = os.path.abspath(dest_dir)
        dest_path = os.path.abspath(dest_path)

        if (containment_dir is not None):
            self._containment_check(dest_path, containment_dir)

        edq.util.dirent.mkdir(base_dir)
        edq.util.dirent.mkdir(dest_dir)
        edq.util.dirent.mkdir(os.path.dirname(dest_path))

        if (edq.util.dirent.exists(dest_path)):
            new_dest_path = self.handle_dest_conflict(clobber, source, dest_path)
            if (new_dest_path is None):
                _logger.debug("Destination of FileSpec creation already exists, skipping because of no-clobber: '%s'.", dest_path)
                return

            dest_path = new_dest_path

        try:
            self._create(base_dir, source, dest_dir, dest_path)
        except Exception as ex:
            raise FileSpecIOError('Failed during FileSpec creation IO.') from ex

    def handle_dest_conflict(self, clobber: typing.Union[bool, None], source: str, dest_path: str) -> typing.Union[str, None]:
        """
        Handle a conflict in the destination for this FileSpec.

        Return the dest path to use after the conflict is handled (which may be the same as the dest path passed in),
        or None if the creation of the FileSpec should be skipped (e.g., no-clobber).
        """

        # Let the child class decide how to handle this conflict.
        if (clobber is None):
            return self.infer_conflict_action(source, dest_path)

        # Clobber/Remove the existing dest.
        if (clobber):
            edq.util.dirent.remove(dest_path)
            return dest_path

        # Leave the existing dest.
        return None

    def infer_conflict_action(self, source: str, dest_path: str) -> typing.Union[str, None]:
        """
        Handle a conflict in the destination for this FileSpec when no user input about clobbering has been specified.
        See handle_dest_conflict() for semantics.
        """

        # Default to clobbering.
        edq.util.dirent.remove(dest_path)
        return dest_path

    def _infer_conflict_action_place_inside_dir(self, source: str, dest_path: str) -> typing.Union[str, None]:
        """
        A special implementation of infer_conflict_action() that clobbers non-dirs,
        and creates a new dest path inside of dirs (but clobbers and conflicting dirents there).
        """

        if (not edq.util.dirent.is_dir(dest_path)):
            edq.util.dirent.remove(dest_path)
            return dest_path

        new_dest_name = self.resolve_dest(source)
        if (new_dest_name is None):
            raise FileSpecIOError('Could not resolve new dest name for FileSpec after encountering an existing dir with the same name.')

        dest_path = os.path.join(dest_path, new_dest_name)

        edq.util.dirent.remove(dest_path)
        return dest_path

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        """
        The type-specific implementation for the create operation.
        Users should generally call create() instead.

        All path arguments (`*_dir` and `*_path`) have already been resolved and are absolute system paths.
        """

        raise edq.core.errors.UtilsNotImplementedError("FileSpec._create()")

    def _build_path(self, base_dir: str, path: str) -> str:
        """
        Create a system path from a base dir (as a system path) and a child path (as a POSIX path).
        """

        return os.path.abspath(str(pathlib.PurePath(base_dir).joinpath(pathlib.PurePosixPath(path))))

    def compute_dest_path(self, dest_dir: str) -> str:
        """ Get the dest for this FileSpec as a system path. """

        return self._build_path(dest_dir, self.dest)

    def _containment_check(self, dest_path: str, containment_dir: str) -> None:
        """
        Check if this FileSpec will be created outside of the containment dir,
        and raise on a breach.

        Note that this is only a soft check, and hardened environments should run FileSpecs in a sandbox.
        """

        if (not edq.util.dirent.contains_path_or_self(containment_dir, dest_path, follow_symlinks = True)):
            raise FileSpecContainmentError(f"Dest '{self.dest}' ('{dest_path}') breaks containment on '{containment_dir}'.")

class Base64FileSpec(FileSpec):
    """
    A FileSpec representing a binary file along with the base64-encoded content.
    For a text file, it may be easier to use use TextFileSpec (although this can handle it just fine).
    """

    def __init__(self,
            contents: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.BASE64
        kwargs['_require_empty_source'] = True

        super().__init__(**kwargs)

        if (contents is None):
            contents = ''

        self.contents: str = contents

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        edq.util.dirent.write_file_bytes(dest_path, edq.util.encoding.from_base64(self.contents))

class DirFileSpec(FileSpec):
    """
    A FileSpec representing a directory.
    """

    def __init__(self, **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.DIR
        kwargs['_require_empty_source'] = True

        super().__init__(**kwargs)

    def infer_conflict_action(self, source: str, dest_path: str) -> typing.Union[str, None]:
        # Leave no-clobber dirs, but clobber files.
        if (edq.util.dirent.is_dir(dest_path)):
            return None

        edq.util.dirent.remove(dest_path)
        return dest_path

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        edq.util.dirent.mkdir(dest_path)

class GitFileSpec(FileSpec):
    """
    A FileSpec representing a git repository.
    """

    def __init__(self,
            reference: typing.Union[str, None] = None,
            username: typing.Union[str, None] = None,
            token: typing.Union[str, None] = None,
            remove_git_dir: bool = False,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.GIT

        super().__init__(**kwargs)

        self.reference: typing.Union[str, None] = edq.util.parse.empty_string_or_null(reference, True)
        """ The git reference (e.g., branch, commit, tag) to use. """

        self.username: typing.Union[str, None] = edq.util.parse.empty_string_or_null(username, True)
        """ The git username to use. """

        self.token: typing.Union[str, None] = edq.util.parse.empty_string_or_null(token, True)
        """ The git token/password to use. """

        self.remove_git_dir: bool = remove_git_dir
        """
        Remove the `.git` dir after cloning.
        This is mostly useful in testing and to save space.
        """

    def resolve_dest(self, source: typing.Union[str, None]) -> typing.Union[str, None]:
        if (source is None):
            return None

        return pathlib.PurePosixPath(urllib.parse.urlparse(source).path).name.removesuffix('.git')

    def infer_conflict_action(self, source: str, dest_path: str) -> typing.Union[str, None]:
        return self._infer_conflict_action_place_inside_dir(source, dest_path)

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        edq.util.git.ensure_repo(source, dest_path, update = True, ref = self.reference, username = self.username, token = self.token)

        if (self.remove_git_dir):
            edq.util.dirent.remove(os.path.join(dest_path, '.git'))

class PathFileSpec(FileSpec):
    """
    A FileSpec representing a copy of an existing local dirent.
    """

    def __init__(self,
            relative_dest_dir: bool = False,
            no_glob: bool = False,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.PATH
        kwargs['_allow_empty_dest'] = True
        kwargs['_resolve_empty_dest'] = False

        super().__init__(**kwargs)

        # TEST - Watch this for containment.
        self.relative_dest_dir: bool = relative_dest_dir
        """
        When true, use the destination dir instead of the base dir as the relative root.
        """

        self.no_glob: bool = no_glob
        """ Disable globbing. """

    def resolve_dest(self, source: typing.Union[str, None]) -> typing.Union[str, None]:
        if (source is None):
            return None

        # Note that this source will always be a system path.
        return os.path.basename(source)

    def infer_conflict_action(self, source: str, dest_path: str) -> typing.Union[str, None]:
        return self._infer_conflict_action_place_inside_dir(source, dest_path)

    # Note that the source passed here is the full source system path.
    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        if (not edq.util.dirent.exists(source)):
            raise FileSpecNotFoundError(f"Source of path FileSpec (post glob) does not exist: '{self.source}' ('{source}').")

        edq.util.dirent.copy(source, dest_path)

    # Override the high-level create() to manage globs.
    # Much of the functionality built into FileSpec will have to be overridden to handle globs.
    def create(self,
            base_dir: str,
            dest_dir: str,
            containment_dir: typing.Union[str, None] = None,
            clobber: typing.Union[bool, None] = None,
            ) -> None:
        base_dir = os.path.abspath(base_dir)
        dest_dir = os.path.abspath(dest_dir)

        relative_root = base_dir
        if (self.relative_dest_dir):
            relative_root = dest_dir

        base_source_path = self._build_path(relative_root, self.source)

        # Source paths that are known to exist.
        source_paths = []

        if (self.no_glob):
            if (edq.util.dirent.exists(base_source_path)):
                source_paths.append(base_source_path)
        else:
            source_paths = glob.glob(base_source_path)

        if (len(source_paths) == 0):
            raise FileSpecNotFoundError(f"Source of path FileSpec does not exist: '{self.source}' ('{base_source_path}').")

        for source_path in sorted(source_paths):
            dest = self.dest

            # If there is no dest set, infer from source.
            # Don't use resolve_dest(), since that uses net paths and we have a system path.
            if (dest == ''):
                dest = os.path.basename(source_path)

            dest_path = os.path.join(dest_dir, dest)

            # Skip files that are the same.
            if (edq.util.dirent.same_dirent(source_path, dest_path)):
                _logger.debug("Source and destination of path FileSpec are the same, skipping: '%s'.", source_path)
                continue

            self._create_single(base_dir, source_path, dest_dir, dest_path, containment_dir, clobber)

class SymlinkFileSpec(FileSpec):
    """
    A FileSpec representing a symbolic/soft link.
    """

    def __init__(self,
            target: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.SYMLINK
        kwargs['_require_empty_source'] = True

        super().__init__(**kwargs)

        if (target is None):
            raise FileSpecUserInputError('No link target specified.')

        self.target: str = target
        """ The POSIX-style target of the link. """

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        os.symlink(str(pathlib.PurePosixPath(self.target)), dest_path)

    def _containment_check(self, dest_path: str, containment_dir: str) -> None:
        super()._containment_check(dest_path, containment_dir)

        target_path = str(pathlib.PurePath(dest_path).parent.joinpath(pathlib.PurePosixPath(self.target)))
        if (not edq.util.dirent.contains_path_or_self(containment_dir, target_path, follow_symlinks = True)):
            raise FileSpecContainmentError(f"Link target '{self.target}' ('{target_path}') breaks containment on '{containment_dir}'.")

class TextFileSpec(FileSpec):
    """
    A FileSpec representing a text file along with the text (UTF-8) content.
    For a binary file, use Base64FileSpec.
    """

    def __init__(self,
            contents: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.TEXT
        kwargs['_require_empty_source'] = True

        super().__init__(**kwargs)

        if (contents is None):
            contents = ''

        self.contents: str = contents

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        edq.util.dirent.write_file(dest_path, self.contents, strip = False, newline = False)

class URLFileSpec(FileSpec):
    """
    A FileSpec representing a URL to fetch.
    """

    def __init__(self,
            username: typing.Union[str, None] = None,
            password: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.URL

        super().__init__(**kwargs)

        self.username: typing.Union[str, None] = edq.util.parse.empty_string_or_null(username, True)
        """ The username to use in HTTP basic auth. """

        self.password: typing.Union[str, None] = edq.util.parse.empty_string_or_null(password, True)
        """ The password to use in HTTP basic auth. """

    def resolve_dest(self, source: typing.Union[str, None]) -> typing.Union[str, None]:
        if (source is None):
            return None

        return pathlib.PurePosixPath(urllib.parse.urlparse(source).path).name

    def infer_conflict_action(self, source: str, dest_path: str) -> typing.Union[str, None]:
        return self._infer_conflict_action_place_inside_dir(source, dest_path)

    def _create(self, base_dir: str, source: str, dest_dir: str, dest_path: str) -> None:
        response, _ = edq.net.request.make_get(self.source, auth_username = self.username, auth_password = self.password)
        edq.util.dirent.write_file_bytes(dest_path, response.content)
