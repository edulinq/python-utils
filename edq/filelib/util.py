import os
import pathlib
import typing

import edq.core.errors
import edq.filelib.spec
import edq.util.dirent
import edq.util.encoding

def dir_to_filespecs(base_dir: str, use_text: bool = False, strip_prefix: typing.Union[str, None] = None) -> typing.List[edq.filelib.spec.FileSpec]:
    """
    Create a list of FileSpecs to represent the contents of the target directory (excluding the directory itself).
    Results will be limited to specific types of file specs, see path_to_filespecs() for details.

    If `strip_prefix` is supplied, then it should be an absolute POSIX path representing a prefix to always remove from the generated FileSpecs' dest.
    If not supplied, then this directory (base_dir) will be used.
    Note that stripping is a lexical operation.

    This function is intended to be used in testing, and not for production work.
    """

    if (strip_prefix is None):
        strip_prefix = pathlib.Path(base_dir).absolute().as_posix() + '/'

    specs = []

    for name in os.listdir(base_dir):
        path = os.path.join(base_dir, name)
        specs.append(path_to_filespecs(path, use_text = use_text, strip_prefix = strip_prefix))

        if (edq.util.dirent.is_dir(path)):
            specs += dir_to_filespecs(path, use_text = use_text, strip_prefix = strip_prefix)

    return specs

def path_to_filespecs(path: str, use_text: bool = False, strip_prefix: typing.Union[str, None] = None) -> edq.filelib.spec.FileSpec:
    """
    Create a single filespec representing the existing target.
    Results will be limited to TextFileSpec/Base64FileSpec, LinkFileSpec, and DirFileSpec.

    If `use_text` is true, then all normal files will be read as text (UTF-8) files,
    otherwise they will all be read as binary files.

    If supplied, `strip_prefix` will always be removed from the beginning of dest.

    This function is intended to be used in testing, and not for production work.
    """

    if (not edq.util.dirent.exists(path)):
        raise edq.core.errors.PathNotFoundError(f"Dirent for FileSpec conversion does not exist: '{path}'.")

    dest = pathlib.Path(path).absolute().as_posix()
    if (strip_prefix is not None):
        dest = dest.removeprefix(strip_prefix)

    if (os.path.islink(path)):
        # TEST
        # return edq.filelib.spec.LinkFileSpec(dest = dest, target = os.readlink(path))
        return None  # type: ignore
    elif (os.path.isdir(path)):
        return edq.filelib.spec.DirFileSpec(dest = dest)
    elif (os.path.isfile(path)):
        if (use_text):
            return edq.filelib.spec.TextFileSpec(dest = dest, contents = edq.util.dirent.read_file(path, strip = False))
        else:
            # TEST
            # contents = edq.util.encoding.to_base64(edq.util.dirent.read_file_bytes(path, strip = False))
            # return edq.filelib.spec.Base64FileSpec(dest = dest, contents = contents)
            return None  # type: ignore
    else:
        raise edq.core.errors.UtilsError(f"Cannot create FileSpec for '{path}'.")
