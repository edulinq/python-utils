import os
import sys
import unittest

import edq.filelib.serverrunner
import edq.filelib.spec
import edq.filelib.spec_test
import edq.testing.unittest
import edq.util.docker

TEST_CASES_CREATE_DOCKER_PATH = os.path.join(edq.filelib.spec_test.TEST_DATA_DIR, 'filespec-tests-create-docker.json')

HTTP_SERVER_SLUG = '<HTTP_SERVER>'
SERVER_ADDRESS_SLUG = '<SERVER_ADDRESS>'

class TestFileSpecDocker(edq.testing.unittest.BaseTest):
    """ Test FileSpecs using the docker test data image. """

    server_runner: edq.filelib.serverrunner.FileLibTestDataDockerRunner = edq.filelib.serverrunner.FileLibTestDataDockerRunner()

    @classmethod
    def setUpClass(cls):
        # Don't run on Windows.
        if (sys.platform == 'win32'):
            raise unittest.SkipTest('Docker test is not available on Windows, skipping test.')

        # Check for Docker before running tests.
        if (not edq.util.docker.is_available()):
            raise unittest.SkipTest('Docker is not available, skipping test.')

        cls.server_runner.start()

    @classmethod
    def tearDownClass(cls):
        cls.server_runner.stop()

    def test_create_docker(self) -> None:
        """ Create tests that require our Docker testdata container to be running. """

        # Update slugs with real servers.
        def update_slugs(spec: edq.filelib.spec.FileSpec) -> edq.filelib.spec.FileSpec:
            if (not isinstance(spec, (edq.filelib.spec.GitFileSpec, edq.filelib.spec.URLFileSpec))):
                return spec

            spec.source = spec.source.replace(HTTP_SERVER_SLUG, f"http://127.0.0.1:{TestFileSpecDocker.server_runner.http_port}")
            spec.source = spec.source.replace(SERVER_ADDRESS_SLUG, f"127.0.0.1:{TestFileSpecDocker.server_runner.http_port}")

            return spec

        edq.filelib.spec_test.common_test_create_base(self, TEST_CASES_CREATE_DOCKER_PATH, modify_spec_function = update_slugs)
