# pylint: disable=invalid-name

"""
Format JSON.

Input will be take from the provided JSON file, or stdin if no file is provided.
If a file is provided, it may be gzipped, but must have the `.gz` extension.

Output will be printed to stdout.
"""

import argparse
import sys
import typing

import edq.config.constants
import edq.core.argparser
import edq.util.json

DEFAULT_INDENT = 4

def run_cli(args: argparse.Namespace) -> int:
    """ Run the CLI. """

    result = None
    if (args.path is not None):
        result = edq.util.json.load_path(args.path, strict = args.strict)
    else:
        result = edq.util.json.loads(sys.stdin.read(), strict = args.strict)

    indent: typing.Union[int, None] = DEFAULT_INDENT
    if (args.compact):
        indent = None

    print(edq.util.json.dumps(result, indent = indent))

    return 0

def main() -> int:
    """ Get a parser, parse the args, and call run. """
    return run_cli(_get_parser().parse_args())

def _get_parser() -> argparse.ArgumentParser:
    """ Get the parser. """

    parser = edq.core.argparser.get_default_parser(__doc__.strip())

    parser.add_argument('path', metavar = 'JSON_FILE',
        action = 'store', type = str, default = None, nargs = '?',
        help = 'A JSON file to format.')

    parser.add_argument('--compact', dest = 'compact',
        action = 'store_true', default = False,
        help = 'If provided, output a compact JSON representation instead of a formatted (pretty) one.')

    parser.add_argument('--strict', dest = 'strict',
        action = 'store_true', default = False,
        help = 'If provided, use only the standard JSON specification and raise an exception on improperly formatted JSON.')

    return parser

if (__name__ == '__main__'):
    sys.exit(main())
