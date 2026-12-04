import enum

import edq.core.errors

class FileLibErrorCode(enum.IntEnum):
    """
    Codes for the types of errors that can occur within the file lib.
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
    """ A referenced component does not exist. """

class FileLibError(edq.core.errors.UtilsError):
    """ Errors that occur when working with the file lib, which have a specific error code defined by the specification. """

    def __init__(self, error_code: FileLibErrorCode = FileLibErrorCode.UNKNOWN, message: str = ''):
        super().__init__(f"Error Code {error_code} -- {message}")

        self.error_code: FileLibErrorCode = error_code
        """ The specific error code associated with this error. """

class FileLibImplementationError(FileLibError):
    """ Errors that occur because of the implementation and not the specification. """

    def __init__(self, message: str):
        super().__init__(FileLibErrorCode.IMPLEMENTATION, message)

class FileLibDeserializationError(FileLibError):
    """ Errors that occur when deserializing/parsing. """

    def __init__(self, message: str):
        super().__init__(FileLibErrorCode.DESERIALIZATION, message)

class FileLibUserInputError(FileLibError):
    """ Errors that arise from bad data provided by a user. """

    def __init__(self, message: str):
        super().__init__(FileLibErrorCode.USER_INPUT, message)

class FileLibContainmentError(FileLibError):
    """ Errors that occur when a operation breaks containment. """

    def __init__(self, message: str):
        super().__init__(FileLibErrorCode.CONTAINMENT, message)

class FileLibIOError(FileLibError):
    """ Errors that occur during IO operations. """

    def __init__(self, message: str):
        super().__init__(FileLibErrorCode.IO, message)

class FileLibNotFoundError(FileLibError):
    """ Errors that occur during IO operations. """

    def __init__(self, message: str):
        super().__init__(FileLibErrorCode.NOT_FOUND, message)
