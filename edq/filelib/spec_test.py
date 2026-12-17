import os
import pathlib
import typing

import edq.filelib.errors
import edq.filelib.spec
import edq.filelib.util
import edq.testing.unittest
import edq.util.dirent
import edq.util.json
import edq.util.serial

THIS_DIR = os.path.abspath(os.path.dirname(os.path.realpath(__file__)))
ROOT_DIR = os.path.join(THIS_DIR, '..', '..')
TEST_DATA_DIR = os.path.join(ROOT_DIR, 'testdata', 'filelib', 'spec')

TEST_CASES_CREATE_PATH = os.path.join(TEST_DATA_DIR, 'filespec-tests-create.json')
TEST_CASES_PARSE_PATH = os.path.join(TEST_DATA_DIR, 'filespec-tests-parse.json')

class TestFileSpecParseTestCase(edq.util.serial.DictConverter):
    """
    A single test case for testing the parsing functionality of FileSpecs.
    """

    def __init__(self,
            text: str,
            name: str = '',
            error_code: typing.Union[edq.filelib.errors.FileLibErrorCode, None] = None,
            expected: typing.Union[edq.filelib.spec.FileSpec, None] = None,
            **kwargs: typing.Any) -> None:
        self.name: str = name
        """ The optional name of this test case. """

        self.error_code: typing.Union[edq.filelib.errors.FileLibErrorCode, None] = error_code
        """
        Indicates that an error should be thrown when creating the given FileSpecs.
        If an error occurs (intended or not), then the output will not be checked.
        """

        self.text: str = text
        """ The text to parse. """

        self.expected: typing.Union[edq.filelib.spec.FileSpec, None] = expected
        """
        The expected result of parsing.
        """

class TestFileSpecCreateTestCase(edq.util.serial.DictConverter):
    """
    A single test case for testing the create functionality of FileSpecs.
    """

    def __init__(self,
            name: str = '',
            use_text: bool = True,
            containment_dir: typing.Union[str, None] = '.',
            clobber: typing.Union[bool, None] = None,
            error_code: typing.Union[edq.filelib.errors.FileLibErrorCode, None] = None,
            setup_specs: typing.Union[typing.List[edq.filelib.spec.FileSpec], None] = None,
            specs: typing.Union[typing.List[edq.filelib.spec.FileSpec], None] = None,
            expected_specs: typing.Union[typing.List[edq.filelib.spec.FileSpec], None] = None,
            **kwargs: typing.Any) -> None:
        self.name: str = name
        """ The optional name of this test case. """

        self.use_text: bool = use_text
        """ Whether to read the output files as text or binary. """

        self.containment_dir: typing.Union[str, None] = containment_dir
        """
        The base directory for check containment on (as a POSIX-style path relative to the dest dir).
        If None, don't check for containment.
        """

        self.clobber: typing.Union[bool, None] = clobber
        """ Whether to clobber existing dirents. """

        self.error_code: typing.Union[edq.filelib.errors.FileLibErrorCode, None] = error_code
        """
        Indicates that an error should be thrown when creating the given FileSpecs.
        If an error occurs (intended or not), then the output will not be checked.
        """

        if (setup_specs is None):
            setup_specs = []

        self.setup_specs: typing.List[edq.filelib.spec.FileSpec] = setup_specs
        """
        FileSpecs to create before the testing specs are created.
        """

        if (specs is None):
            specs = []

        self.specs: typing.List[edq.filelib.spec.FileSpec] = specs
        """
        The FileSpecs to be tested.
        """

        if (expected_specs is None):
            expected_specs = []

        self.expected_specs: typing.List[edq.filelib.spec.FileSpec] = expected_specs
        """
        The expected result of creating the specified FileSpecs.
        These results are created using edq.filelib.util.dir_to_filespecs(), and will therefore contain a limited variety of FileSpecs.
        """

class TestFileSpec(edq.testing.unittest.BaseTest):
    """ Test FileSpecs. """

    def test_parse_base(self) -> None:
        """ Test the base functionality of FileSpecs using the JSON test case definitions. """

        test_cases = edq.util.json.load_path(TEST_CASES_PARSE_PATH)

        for (i, raw_test_case) in enumerate(test_cases):
            name = raw_test_case.get('name', '')

            with self.subTest(msg = f"Case {i} ('{name}'):"):
                test_case = TestFileSpecParseTestCase.from_dict(raw_test_case)

                try:
                    actual = edq.filelib.spec.FileSpec.parse(test_case.text)
                except edq.filelib.errors.FileLibError as ex:
                    if (test_case.error_code is None):
                        self.fail(f"Unexpected error: '{ex}'.")

                    self.assertEqual(test_case.error_code, ex.error_code, 'Error is not as expected.')

                    continue

                if (test_case.error_code is not None):
                    self.fail(f"Did not get expected error: '{test_case.error_code}'.")

                self.assertJSONEqual(test_case.expected, actual)

    def test_create_base(self) -> None:
        """ Test the base functionality of creating FileSpecs using the JSON test case definitions. """

        common_test_create_base(self, TEST_CASES_CREATE_PATH)

    def test_get_alias_base(self) -> None:
        """ Test getting the alias for a FileSpec. """

        test_cases = [
            # Base64
            (
                edq.filelib.spec.Base64FileSpec(dest = 'test.txt', contents = 'QUJDREVGRwo='),
                'Base64[QUJDREVGRwo=]',
            ),
            (
                edq.filelib.spec.Base64FileSpec(dest = 'test.txt', contents = 'QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVoK'),
                'Base64[QUJDREVGR0hJSktM]',
            ),

            # Dir
            (
                edq.filelib.spec.DirFileSpec(dest = 'test'),
                'test',
            ),

            # Git
            (
                edq.filelib.spec.GitFileSpec(source = 'https://test.edulinq.org/abc.git'),
                'https://test.edulinq.org/abc.git',
            ),

            # SymLink
            (
                edq.filelib.spec.SymlinkFileSpec(target = "target.txt", dest = "abc.txt"),
                'abc.txt -> target.txt',
            ),

            # Text
            (
                edq.filelib.spec.TextFileSpec(dest = 'test.txt', contents = 'abc'),
                'Text[abc]',
            ),
            (
                edq.filelib.spec.TextFileSpec(dest = 'test.txt', contents = 'abcdefghijklmnopqrstuvwxyz'),
                'Text[abcdefghijklmnop]',
            ),

            # URL
            (
                edq.filelib.spec.URLFileSpec(source = 'http://test.edulinq.org/abc.html'),
                'http://test.edulinq.org/abc.html',
            ),

            # Path
            (
                edq.filelib.spec.PathFileSpec(source = 'abc.txt'),
                'abc.txt',
            ),
            (
                edq.filelib.spec.PathFileSpec(source = '*.txt'),
                '*.txt',
            ),
        ]

        for (i, test_case) in enumerate(test_cases):
            (spec, expected) = test_case

            with self.subTest(msg = f"Case {i} ('{expected}'):"):
                actual = spec.get_alias()
                self.assertEqual(expected, actual)

def common_test_create_base(
        test: edq.testing.unittest.BaseTest,
        test_cases_path: str,
        base_data_dir: str = TEST_DATA_DIR,
        modify_spec_function: typing.Union[typing.Callable, None] = None,
        ) -> None:
    """ Test the base functionality of creating FileSpecs using the JSON test case definitions. """

    raw_test_cases = edq.util.json.load_path(test_cases_path)

    for (i, raw_test_case) in enumerate(raw_test_cases):
        temp_dir = edq.util.dirent.get_temp_dir('edq-testing-filespec-')
        name = raw_test_case.get('name', '')

        with test.subTest(msg = f"Case {i} ('{name}'):"):
            try:
                test_case = TestFileSpecCreateTestCase.from_dict(raw_test_case)

                containment_dir = None
                if (test_case.containment_dir is not None):
                    containment_dir = os.path.abspath(str(pathlib.PurePath(temp_dir).joinpath(pathlib.PurePosixPath(test_case.containment_dir))))

                for spec in test_case.setup_specs:
                    spec.create(base_data_dir, temp_dir)

                for spec in test_case.specs:
                    if (modify_spec_function is not None):
                        spec = modify_spec_function(spec)

                    spec.create(base_data_dir, temp_dir, clobber = test_case.clobber, containment_dir = containment_dir)

                actual_specs = edq.filelib.util.dir_to_filespecs(temp_dir, use_text = test_case.use_text)
            except Exception as ex:
                # Since our core exception may be chained, search for any errors that occured.
                error_codes = []
                exs = []

                filespec_exception: typing.Union[BaseException, None] = ex
                while (filespec_exception is not None):
                    exs.append(filespec_exception)

                    if (isinstance(filespec_exception, edq.filelib.errors.FileLibError)):
                        error_codes.append(filespec_exception.error_code)

                    filespec_exception = filespec_exception.__cause__

                # If we did not find any FileSpec exceptions, re-raise.
                if (len(error_codes) == 0):
                    raise ex

                # Get the error code from the raw data since the de-serialization may have failed.
                expected_error_code = raw_test_case.get('error_code', None)

                if (expected_error_code is None):
                    test.fail(f"Unexpected error: '{exs}'.")

                test.assertIn(expected_error_code, error_codes, 'Error is not as expected.')  # pylint: disable=no-member

                continue
            finally:
                edq.util.dirent.remove(temp_dir)

            if (test_case.error_code is not None):
                test.fail(f"Did not get expected error: '{test_case.error_code}'.")

            test.assertJSONListEqual(sorted(test_case.expected_specs), sorted(actual_specs))
