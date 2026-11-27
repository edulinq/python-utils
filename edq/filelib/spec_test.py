import os
import typing

import edq.filelib.spec
import edq.filelib.util
import edq.testing.unittest
import edq.util.dirent
import edq.util.json
import edq.util.serial

THIS_DIR = os.path.abspath(os.path.dirname(os.path.realpath(__file__)))
ROOT_DIR = os.path.join(THIS_DIR, '..', '..')
TEST_DATA_DIR = os.path.join(ROOT_DIR, 'testdata', 'filelib', 'spec')

TEST_CASES_BASE_PATH = os.path.join(TEST_DATA_DIR, 'filespec-tests-base.json')
TEST_CASES_PARSE_PATH = os.path.join(TEST_DATA_DIR, 'filespec-tests-parse.json')

class TestFileSpecBaseTestCase(edq.util.serial.DictConverter):
    """
    A single test case for testing the base functionality of FileSpecs.
    """

    def __init__(self,
            name: str = '',
            use_text: bool = True,
            error_code: typing.Union[edq.filelib.spec.FileSpecErrorCode, None] = None,
            setup_specs: typing.Union[typing.List[edq.filelib.spec.FileSpec], None] = None,
            specs: typing.Union[typing.List[edq.filelib.spec.FileSpec], None] = None,
            expected_specs: typing.Union[typing.List[edq.filelib.spec.FileSpec], None] = None,
            **kwargs: typing.Any) -> None:
        self.name: str = name
        """ The optional name of this test case. """

        self.use_text: bool = use_text
        """ Whether to read the output files as text or binary. """

        self.error_code: typing.Union[edq.filelib.spec.FileSpecErrorCode, None] = error_code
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

    # TEST - Need other test for parsing. TEST_CASES_PARSE_PATH

    # TEST - Do we want some tests that don't check containment?
    def test_base(self) -> None:
        """ Test the base functionality of FileSpecs using the JSON test case definitions. """

        test_cases = edq.util.json.load_path(TEST_CASES_BASE_PATH)

        # TEST - Use error codes?

        for (i, raw_test_case) in enumerate(test_cases):
            temp_dir = edq.util.dirent.get_temp_dir('edq-testing-filespec-')
            name = raw_test_case.get('name', '')

            with self.subTest(msg = f"Case {i} ('{name}'):"):
                test_case = TestFileSpecBaseTestCase.from_dict(raw_test_case)

                try:
                    for spec in test_case.setup_specs:
                        spec.create(TEST_DATA_DIR, temp_dir)

                    for spec in test_case.specs:
                        spec.create(TEST_DATA_DIR, temp_dir)

                    actual_specs = edq.filelib.util.dir_to_filespecs(temp_dir, use_text = test_case.use_text)
                except edq.filelib.spec.FileSpecError as ex:
                    if (test_case.error_code is None):
                        self.fail(f"Unexpected error: '{ex}'.")

                    self.assertEqual(test_case.error_code, ex.error_code, 'Error is not as expected.')

                    continue
                finally:
                    edq.util.dirent.remove(temp_dir)

                if (test_case.error_code is not None):
                    self.fail(f"Did not get expected error: '{test_case.error_code}'.")

                self.assertJSONListEqual(sorted(test_case.expected_specs), sorted(actual_specs))
