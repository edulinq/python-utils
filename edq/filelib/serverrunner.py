import typing

import edq.net.util
import edq.testing.serverrunner

IMAGE_NAME: str = 'ghcr.io/edulinq/filelib-docker-testdata:0.1.0'

class FileLibTestDataDockerRunner(edq.testing.serverrunner.DockerServerRunner):
    """ A server runner specifically for the Docker image that contains FileLib test data. """

    def __init__(self,
            http_port: typing.Union[int, None] = None,
            ssh_port: typing.Union[int, None] = None,
            **kwargs: typing.Any) -> None:
        if (http_port is None):
            http_port = edq.net.util.find_open_port()

        self.http_port: int = http_port
        """ The open HTTP port for this server. """

        if (ssh_port is None):
            ssh_port = edq.net.util.find_open_port(start_port = self.http_port + 1)

        self.ssh_port: int = ssh_port
        """ The open SSH port for this server. """

        port_mapping = {
            self.http_port: 80,
            self.ssh_port: 22,
        }

        super().__init__(IMAGE_NAME, port_mapping = port_mapping, **kwargs)
