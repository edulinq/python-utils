import abc
import enum
import glob
import http
import logging
import os
import pathlib
import re
import typing
import urllib.parse

import requests

import edq.core.errors
import edq.filelib.errors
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

_logger = logging.getLogger(__name__)

SystemPath = str
"""
An alias for a string path on the current machine.
"""

SerialPath = str
"""
An alias for a string path that is serialized into a FileSpec.
These are always POSIX-style paths, and are named using "serial" instead of "posix" to prevent confusion with pathlib.PosixPath.
"""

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
            raise edq.filelib.errors.FileLibImplementationError(f"Unsupported FileSpec type does not have a class: '{self.value}'.")

    @staticmethod
    def parse(text: str) -> 'FileSpecType':
        """ Get the enum value associated with this raw file spec type string. """

        if (not edq.util.enum.has_value(FileSpecType, text)):
            raise edq.filelib.errors.FileLibDeserializationError(f"Unknown FileSpec type: '{text}'.")

        return FileSpecType(text)

    @staticmethod
    def parse_class(text: str) -> typing.Type['FileSpec']:
        """ Get the class associated with this raw file spec type string. """

        return FileSpecType.parse(text).get_class()

class FileSpec(abc.ABC, edq.util.serial.DictConverter):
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
            **kwargs: typing.Any) -> None:
        if (type is None):
            raise edq.filelib.errors.FileLibUserInputError('No FileSpec type provided.')

        self.type: FileSpecType = type
        """
        The type of FileSpec.

        From a Python perspective, this field is unnecessary (as we have classes with inheritance),
        but this field is required for proper deserialization.
        """

    @abc.abstractmethod
    def get_sort_key(self) -> str:
        """
        Get a string to sort against.
        All FileSpecs will sort using this singular key (even when the types do not match.
        """

    @abc.abstractmethod
    def get_alias(self) -> str:
        """
        Get a short/loose string representation for this FileSpec.
        The returned string may not be a full representation of the FileSpec
        (i.e., it may not be able to be re-created from it),
        this is mainly for giving rough information to the user.
        """

    @abc.abstractmethod
    def set_dest(self, new_dest: typing.Union[str, None]):
        """
        Set the destination for this spec.
        """

    def __lt__(self, other: 'FileSpec') -> bool:  # type: ignore[override]
        return self.get_sort_key() < other.get_sort_key()

    @staticmethod
    def parse(raw_text: typing.Union[str, typing.Dict[str, typing.Any]], strict_json: bool = True) -> 'FileSpec':
        """
        Parse a FileSpec from a string.

        Input strings will always be stripped.
        If the input starts with a brace (`{`), it will be parsed as JSON.
        """

        # If the input is a dict and not a string, then the caller probably wanted to use from_dict() instead.
        if (isinstance(raw_text, dict)):
            return FileSpec.from_dict(raw_text)

        text = edq.util.parse.empty_string_or_null(raw_text, True)
        if (text is None):
            raise edq.filelib.errors.FileLibDeserializationError('FileSpecs cannot be empty strings or null.')

        if (not text.startswith('{')):
            return FileSpec.parse_simple(text)

        return FileSpec.parse_json(text, strict = strict_json)

    @staticmethod
    def parse_json(text: str, strict: bool = True) -> 'FileSpec':
        """ Parse a FileSpec from a JSON string. """

        try:
            data = edq.util.json.loads(text, strict = strict)
        except Exception as ex:
            raise edq.filelib.errors.FileLibDeserializationError('Failed to parse FileSpec JSON.') from ex

        return FileSpec.from_dict(data)

    @classmethod
    def from_dict(cls,
            data: typing.Dict[str, edq.util.serial.PODType],
            context: typing.Union[edq.util.serial.SerializationContext, None] = None,
            ) -> 'FileSpec':
        raw_type = data.get('type', None)
        if (raw_type is None):
            raise edq.filelib.errors.FileLibDeserializationError("FileSpec dict is missing a 'type' field.")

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
            raise edq.filelib.errors.FileLibDeserializationError(
                    f"FileSpec type ('{spec_type.value}') does not support simple string deserialization (use JSON).")

    @abc.abstractmethod
    def create(self,
            base_dir: SystemPath,
            dest_dir: SystemPath,
            containment_dir: typing.Union[SystemPath, None] = None,
            clobber: typing.Union[bool, None] = None,
            **kwargs: typing.Any) -> None:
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

    def _create_single(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[SystemPath, None] = None,
            clobber: typing.Union[bool, None] = None,
            ) -> None:
        """
        An internal version of create() for paths that are already resolved.
        """

        base_dir = os.path.abspath(base_dir)
        dest_dir = os.path.abspath(dest_dir)
        dest_path = os.path.abspath(dest_path)

        if (containment_dir is not None):
            self._containment_check(dest_path, os.path.abspath(containment_dir))

        edq.util.dirent.mkdir(base_dir)
        edq.util.dirent.mkdir(dest_dir)
        edq.util.dirent.mkdir(os.path.dirname(dest_path))

        if (edq.util.dirent.exists(dest_path)):
            new_dest_path = self.handle_dest_conflict(source_info, clobber, dest_path)
            if (new_dest_path is None):
                _logger.debug("Destination of FileSpec creation already exists, skipping because of no-clobber: '%s'.", dest_path)
                return

            dest_path = new_dest_path

        try:
            self._create(base_dir, source_info, dest_dir, dest_path, containment_dir)
        except Exception as ex:
            raise edq.filelib.errors.FileLibIOError('Failed during FileSpec creation IO.') from ex

    @abc.abstractmethod
    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        """
        The type-specific implementation for the create operation.
        Users should generally call create() instead.
        """

    def handle_dest_conflict(self,
            source_info: typing.Union[str, None],
            clobber: typing.Union[bool, None],
            dest_path: SystemPath,
            ) -> typing.Union[SystemPath, None]:
        """
        Handle a conflict in the destination for this FileSpec.

        Return the dest path to use after the conflict is handled (which may be the same as the dest path passed in),
        or None if the creation of the FileSpec should be skipped (e.g., no-clobber).
        """

        # Let the child class decide how to handle this conflict.
        if (clobber is None):
            return self.infer_conflict_action(source_info, dest_path)

        # Clobber/Remove the existing dest.
        if (clobber):
            edq.util.dirent.remove(dest_path)
            return dest_path

        # Leave the existing dest.
        return None

    def infer_conflict_action(self, source_info: typing.Union[str, None], dest_path: SystemPath) -> typing.Union[SystemPath, None]:
        """
        Handle a conflict in the destination for this FileSpec when no user input about clobbering has been specified.
        See handle_dest_conflict() for semantics.
        """

        # Default to clobbering.
        edq.util.dirent.remove(dest_path)
        return dest_path

    def _infer_conflict_action_place_inside_dir(self,
            dest_path: SystemPath,
            new_dest_name: typing.Union[str, None],
            ) -> typing.Union[SystemPath, None]:
        """
        A special implementation of infer_conflict_action() that clobbers non-dirs,
        and creates a new dest path inside of dirs (but clobbers and conflicting dirents there).
        """

        if (not edq.util.dirent.is_dir(dest_path)):
            edq.util.dirent.remove(dest_path)
            return dest_path

        if (new_dest_name is None):
            raise edq.filelib.errors.FileLibIOError(
                    'Could not resolve new dest name for FileSpec after encountering an existing dir with the same name.')

        dest_path = os.path.join(dest_path, new_dest_name)

        edq.util.dirent.remove(dest_path)
        return dest_path

    def _build_path(self, base_dir: SystemPath, path: SerialPath) -> str:
        """
        Create a system path from a base dir (as a system path) and a child path (as a POSIX path).
        """

        return os.path.abspath(str(pathlib.PurePath(base_dir).joinpath(pathlib.PurePosixPath(path))))

    def _containment_check(self, dest_path: SystemPath, containment_dir: SystemPath) -> None:
        """
        Check if this FileSpec will be created outside of the containment dir,
        and raise on a breach.

        Note that this is only a soft check, and hardened environments should run FileSpecs in a sandbox.
        """

        if (not edq.util.dirent.contains_path_or_self(containment_dir, dest_path, follow_symlinks = True)):
            raise edq.filelib.errors.FileLibContainmentError(f"Dest '{dest_path}' breaks containment on '{containment_dir}'.")

class SingleDestFileSpec(FileSpec):  # pylint: disable=abstract-method
    """
    An abstract FileSpec class that serves as a base for FileSpec child classes that have a single destination.
    """

    def __init__(self,
            dest: typing.Union[SerialPath, None] = None,
            **kwargs: typing.Any) -> None:
        super().__init__(**kwargs)

        self.dest: SerialPath = self._compute_dest(dest)
        """ A POSIX-style path pointing to where this FileSpec should write its data. """

    def get_sort_key(self) -> str:
        return self.dest

    def set_dest(self, new_dest: typing.Union[str, None]):
        self.dest = self._compute_dest(new_dest)

    def _compute_dest(self, new_dest: typing.Union[str, None]):
        """
        Compute the dest we should set based on the input.
        """

        new_dest = edq.util.parse.empty_string_or_null(new_dest, True)

        if (new_dest is None):
            new_dest = self.resolve_dest()

        if (new_dest is None):
            new_dest = ''

        return new_dest

    def resolve_dest(self) -> typing.Union[SerialPath, None]:
        """
        Attempt to resolve the dest path/name from the spec's source.
        Returns None is no resolution is made.
        """

        return None

    def create(self,
            base_dir: SystemPath,
            dest_dir: SystemPath,
            containment_dir: typing.Union[SystemPath, None] = None,
            clobber: typing.Union[bool, None] = None,
            **kwargs: typing.Any) -> None:
        self._create_single(base_dir, None, dest_dir, self.compute_dest_path(dest_dir), containment_dir, clobber)

    def compute_dest_path(self, dest_dir: SystemPath) -> SystemPath:
        """ Get the dest for this FileSpec as a system path. """

        return self._build_path(dest_dir, self.dest)

class Base64FileSpec(SingleDestFileSpec):
    """
    A FileSpec representing a binary file along with the base64-encoded content.
    For a text file, it may be easier to use use TextFileSpec (although this can handle it just fine).
    """

    def __init__(self,
            contents: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.BASE64

        super().__init__(**kwargs)

        if (contents is None):
            contents = ''

        self.contents: str = contents

    def get_alias(self) -> str:
        return f"Base64[{self.contents[:16]}]"

    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        edq.util.dirent.write_file_bytes(dest_path, edq.util.encoding.from_base64(self.contents))

class DirFileSpec(SingleDestFileSpec):
    """
    A FileSpec representing a directory.
    """

    def __init__(self, **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.DIR

        super().__init__(**kwargs)

    def infer_conflict_action(self, source_info: typing.Union[str, None], dest_path: SystemPath) -> typing.Union[SystemPath, None]:
        # Leave no-clobber dirs, but clobber files.
        if (edq.util.dirent.is_dir(dest_path)):
            return None

        edq.util.dirent.remove(dest_path)
        return dest_path

    def get_alias(self) -> str:
        return self.dest

    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        edq.util.dirent.mkdir(dest_path)

class GitFileSpec(SingleDestFileSpec):
    """
    A FileSpec representing a git repository.
    """

    def __init__(self,
            source: typing.Union[str, None] = None,
            reference: typing.Union[str, None] = None,
            username: typing.Union[str, None] = None,
            token: typing.Union[str, None] = None,
            remove_git_dir: bool = False,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.GIT

        source = edq.util.parse.empty_string_or_null(source, True)
        if (source is None):
            raise edq.filelib.errors.FileLibUserInputError('Git FileSpec source cannot be null or empty.')

        self.source: str = source
        """
        The Git URL to clone.
        """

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

        super().__init__(**kwargs)

    def get_alias(self) -> str:
        return self.source

    def resolve_dest(self) -> typing.Union[SerialPath, None]:
        if (self.source is None):
            return None

        return pathlib.PurePosixPath(urllib.parse.urlparse(self.source).path).name.removesuffix('.git')

    def infer_conflict_action(self, source_info: typing.Union[str, None], dest_path: SystemPath) -> typing.Union[SystemPath, None]:
        return self._infer_conflict_action_place_inside_dir(dest_path, self.resolve_dest())

    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        try:
            edq.util.git.ensure_repo(self.source, dest_path, update = True, ref = self.reference, username = self.username, token = self.token)
        except Exception as ex:
            if (' not found' in getattr(ex, 'stderr', '')):
                raise edq.filelib.errors.FileLibNotFoundError(f"Could not find Git repo: '{self.source}'.") from ex

            raise ex

        if (self.remove_git_dir):
            edq.util.dirent.remove(os.path.join(dest_path, '.git'))

        # Check for a containment breach after the clone.
        # A link that breaks containment may live inside the repo.
        _existing_containment_check(dest_path, containment_dir)

class SymlinkFileSpec(SingleDestFileSpec):
    """
    A FileSpec representing a symbolic/soft link.
    """

    def __init__(self,
            target: typing.Union[SerialPath, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.SYMLINK

        super().__init__(**kwargs)

        if (target is None):
            raise edq.filelib.errors.FileLibUserInputError('No link target specified.')

        self.target: SerialPath = target
        """ The POSIX-style target of the link. """

    def get_alias(self) -> str:
        return f"{self.dest} -> {self.target}"

    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        os.symlink(str(pathlib.PurePosixPath(self.target)), dest_path)

    def _containment_check(self, dest_path: SystemPath, containment_dir: SystemPath) -> None:
        super()._containment_check(dest_path, containment_dir)

        target_path = str(pathlib.PurePath(dest_path).parent.joinpath(pathlib.PurePosixPath(self.target)))
        if (not edq.util.dirent.contains_path_or_self(containment_dir, target_path, follow_symlinks = True)):
            raise edq.filelib.errors.FileLibContainmentError(
                    f"Link target '{self.target}' ('{target_path}') breaks containment on '{containment_dir}'.")

class TextFileSpec(SingleDestFileSpec):
    """
    A FileSpec representing a text file along with the text (UTF-8) content.
    For a binary file, use Base64FileSpec.
    """

    def __init__(self,
            contents: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.TEXT

        super().__init__(**kwargs)

        if (contents is None):
            contents = ''

        self.contents: str = contents

    def get_alias(self) -> str:
        return f"Text[{self.contents[:16]}]"

    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        edq.util.dirent.write_file(dest_path, self.contents, strip = False, newline = False)

class URLFileSpec(SingleDestFileSpec):
    """
    A FileSpec representing a URL to fetch via an HTTP GET.
    """

    def __init__(self,
            source: typing.Union[str, None] = None,
            username: typing.Union[str, None] = None,
            password: typing.Union[str, None] = None,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.URL

        source = edq.util.parse.empty_string_or_null(source, True)
        if (source is None):
            raise edq.filelib.errors.FileLibUserInputError('URL FileSpec source cannot be null or empty.')

        self.source: str = source
        """
        The HTTP URL to fetch.
        """

        self.username: typing.Union[str, None] = edq.util.parse.empty_string_or_null(username, True)
        """ The username to use in HTTP basic auth. """

        self.password: typing.Union[str, None] = edq.util.parse.empty_string_or_null(password, True)
        """ The password to use in HTTP basic auth. """

        super().__init__(**kwargs)

    def get_alias(self) -> str:
        return self.source

    def resolve_dest(self) -> typing.Union[SerialPath, None]:
        if (self.source is None):
            return None

        return pathlib.PurePosixPath(urllib.parse.urlparse(self.source).path).name

    def infer_conflict_action(self, source_info: typing.Union[str, None], dest_path: SystemPath) -> typing.Union[SystemPath, None]:
        return self._infer_conflict_action_place_inside_dir(dest_path, self.resolve_dest())

    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:

        try:
            response, _ = edq.net.request.make_get(self.source, auth_username = self.username, auth_password = self.password)
        except requests.HTTPError as ex:
            if ((ex.response is not None) and (ex.response.status_code == http.HTTPStatus.NOT_FOUND)):
                raise edq.filelib.errors.FileLibNotFoundError(f"Server responded with 404 (Not Found) for URL: '{self.source}'.") from ex

            raise ex

        edq.util.dirent.write_file_bytes(dest_path, response.content)

class PathFileSpec(FileSpec):
    """
    A FileSpec representing a copy of an existing local dirent.
    """

    def __init__(self,
            source: typing.Union[SerialPath, None] = None,
            dest: typing.Union[SerialPath, None] = None,
            relative_dest_dir: bool = False,
            no_glob: bool = False,
            **kwargs: typing.Any) -> None:
        kwargs['type'] = FileSpecType.PATH

        source = edq.util.parse.empty_string_or_null(source, True)
        if (source is None):
            raise edq.filelib.errors.FileLibUserInputError('Path FileSpec source cannot be null or empty.')

        self.source: str = source
        """
        The source of dirents to copy (may have globs).
        """

        self.dest: typing.Union[SerialPath, None] = edq.util.parse.empty_string_or_null(dest, True)
        """
        The destination to copy the source into.
        """

        self.relative_dest_dir: bool = relative_dest_dir
        """
        When true, use the destination dir instead of the base dir as the relative root.
        """

        self.no_glob: bool = no_glob
        """ Disable globbing. """

        super().__init__(**kwargs)

    def get_alias(self) -> str:
        return self.source

    def get_sort_key(self) -> str:
        return f"{self.dest}::{self.source}"

    def set_dest(self, new_dest: typing.Union[str, None]):
        self.dest = edq.util.parse.empty_string_or_null(new_dest, True)

    def infer_conflict_action(self, source_info: typing.Union[str, None], dest_path: SystemPath) -> typing.Union[SystemPath, None]:
        new_dest_name = None
        if (source_info is not None):
            new_dest_name = os.path.basename(source_info)

        return self._infer_conflict_action_place_inside_dir(dest_path, new_dest_name)

    # Note that the source passed here is the full source system path.
    def _create(self,
            base_dir: SystemPath,
            source_info: typing.Union[str, None],
            dest_dir: SystemPath,
            dest_path: SystemPath,
            containment_dir: typing.Union[str, None],
            ) -> None:
        if (source_info is None):
            raise edq.filelib.errors.FileLibImplementationError(f"Source of path FileSpec (post glob) is null: '{self.source}'.")

        if (not edq.util.dirent.exists(source_info)):
            raise edq.filelib.errors.FileLibNotFoundError(f"Source of path FileSpec (post glob) does not exist: '{self.source}' ('{source_info}').")

        edq.util.dirent.copy(source_info, dest_path)

        # Check for a containment breach after the destination has been created.
        # Not all types of dirents can be checked before creation (unless we explicitly iterate each one before).
        _existing_containment_check(dest_path, containment_dir)

    def create(self,
            base_dir: SystemPath,
            dest_dir: SystemPath,
            containment_dir: typing.Union[SystemPath, None] = None,
            clobber: typing.Union[bool, None] = None,
            **kwargs: typing.Any) -> None:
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
            raise edq.filelib.errors.FileLibNotFoundError(f"Source of path FileSpec does not exist: '{self.source}' ('{base_source_path}').")

        for source_path in sorted(source_paths):
            dest = self.dest

            # If there is no dest set, infer from source.
            # Don't use the same tactic as resolve_dest(), since that uses net paths and we have a system path.
            if (dest is None):
                dest = os.path.basename(source_path)

            dest_path = os.path.join(dest_dir, dest)

            # Skip files that are the same.
            if (edq.util.dirent.same_dirent(source_path, dest_path)):
                _logger.debug("Source and destination of path FileSpec are the same, skipping: '%s'.", source_path)
                continue

            self._create_single(base_dir, source_path, dest_dir, dest_path, containment_dir, clobber)

def _existing_containment_check(path: SystemPath, containment_dir: typing.Union[SystemPath, None], depth: int = 0) -> None:
    """
    Check an existing dirent for a containment breach.
    Raise a edq.filelib.errors.FileLibContainmentError on breach.

    If the path points to a dir, it will be recursivley checked.
    If the path points to a link, the link target will be check.
    """

    if (containment_dir is None):
        return

    if (depth >= edq.util.dirent.DEPTH_LIMIT):
        raise edq.core.errors.IOError("Depth limit reached when checking containment.")

    if (not edq.util.dirent.contains_path_or_self(containment_dir, path, follow_symlinks = True)):
        raise edq.filelib.errors.FileLibContainmentError(f"Path '{path}' breaks containment on '{containment_dir}'.")

    if (edq.util.dirent.is_dir(path)):
        for dirent in os.listdir(path):
            _existing_containment_check(os.path.join(path, dirent), containment_dir, depth + 1)

def parse_and_create_filespecs(raw_specs: typing.List[str], base_dir: str, dest_dir: str, **kwargs: typing.Any) -> None:
    """
    Utility function to parse and create FileSpecs from strings.
    kwargs will be sent to FileSpec.create().
    """

    specs = [FileSpec.parse(raw_spec) for raw_spec in raw_specs]
    create_filespecs(specs, base_dir, dest_dir, **kwargs)

def create_filespecs(specs: typing.List[FileSpec], base_dir: str, dest_dir: str, **kwargs: typing.Any) -> None:
    """
    Utility function to create all the provided FileSpecs.
    kwargs will be sent to FileSpec.create().
    """

    for spec in specs:
        spec.create(base_dir, dest_dir, **kwargs)
