import shutil
import subprocess
import typing

import edq.util.parse

def is_available() -> bool:
    """ Check if Docker is available on this system. """

    if (shutil.which('docker') is None):
        return False

    result = subprocess.run(['docker', 'info'], stdout = subprocess.DEVNULL, stderr = subprocess.DEVNULL, check = False)
    return (result.returncode == 0)

def build_run_command(
        image: str,
        container_name: typing.Union[str, None] = None,
        port_mapping: typing.Union[typing.Dict[int, int], None] = None,
        extra_args: typing.Union[typing.List[str], None] = None,
        ) -> str:
    """ Build a `docker run` command string. """

    container_name = edq.util.parse.empty_string_or_null(container_name)

    if (port_mapping is None):
        port_mapping = {}

    if (extra_args is None):
        extra_args = []

    command = [
        'docker', 'run',
        '--rm',
    ]

    if (container_name is not None):
        command += [
            '--name', container_name,
        ]

    for (host_port, container_port) in port_mapping.items():
        command += [
            '-p', f"{host_port}:{container_port}",
        ]

    command.append(image)
    command += extra_args

    return ' '.join(command)

def container_exists(container_name: str) -> bool:
    """ Return true if the given container exists. """

    result = subprocess.run(['docker', 'container', 'inspect', container_name],
            stdout = subprocess.DEVNULL, stderr = subprocess.DEVNULL, check = False)
    return (result.returncode == 0)

def ensure_image(image_name: str) -> bool:
    """
    Ensure the named image exists, and try to pull it if does not exist locally.
    Return true if the image is currently ready,
    and false if it is not (e.g., it does not exist or could not be pulled.
    """

    if (image_exists(image_name)):
        return True

    return pull_image(image_name)

def image_exists(image_name: str) -> bool:
    """ Return true of the given image exists. """

    result = subprocess.run(['docker', 'image', 'inspect', image_name],
            stdout = subprocess.DEVNULL, stderr = subprocess.DEVNULL, check = False)
    return (result.returncode == 0)

def pull_image(image_name: str) -> bool:
    """ Attemp to pull the given image. """

    result = subprocess.run(['docker', 'image', 'pull', image_name],
            stdout = subprocess.DEVNULL, stderr = subprocess.DEVNULL, check = False)
    return (result.returncode == 0)
